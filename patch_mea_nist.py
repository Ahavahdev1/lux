import shutil
import re
from pathlib import Path

src = Path("mea_vault_cobol.py")
bak = Path("mea_vault_cobol.py.bak")
if not bak.exists():
    shutil.copy2(src, bak)
    print(f"Backup criado em {bak}")

code = src.read_text(encoding="utf-8")

# ------------------------------------------------------------------
# 1. Adicionar cAssignRat ao RUNTIME_GO (Buffer Freeze exato)
# ------------------------------------------------------------------
target_runtime = """func cAssignInt(dst *int64, newVal int64, maxAbs int64, sizeErr *bool) {"""
addition_runtime = """func cAssignRat(dst *int64, r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) {
    var err bool
    v := cToInt(r, targetScale, rounded, maxAbs, &err)
    if err {
        *sizeErr = true
        return
    }
    *dst = v
}
func cAssignInt(dst *int64, newVal int64, maxAbs int64, sizeErr *bool) {"""
assert target_runtime in code, "cAssignInt não encontrado"
if "func cAssignRat(" not in code:
    code = code.replace(target_runtime, addition_runtime, 1)

# ------------------------------------------------------------------
# 2. Proteger hifens em _split_bool_clauses e _clean_unquoted (ex: P-OR-F)
# ------------------------------------------------------------------
old_bool = '''                    m_op = re.match(r"\\b(AND|OR)\\b", s[i:], re.I)
                    if m_op and (i == 0 or not s[i-1].isalnum()):'''
new_bool = '''                    m_op = re.match(r"(AND|OR)(?![A-Za-z0-9_-])", s[i:], re.I)
                    if m_op and (i == 0 or (not s[i-1].isalnum() and s[i-1] not in ("-", "_"))):'''
assert old_bool in code, "_split_bool_clauses não encontrado"
code = code.replace(old_bool, new_bool, 1)

old_clean = '''            seg = re.sub(r"\\bNOT\\s*(?:=|\\bEQUAL\\b)", "!=", seg, flags=re.I)
            seg = re.sub(r"\\bNOT\\s*>", "<=", seg, flags=re.I)
            seg = re.sub(r"\\bNOT\\s*<", ">=", seg, flags=re.I)
            seg = re.sub(r"\\bEQUAL\\b", "==", seg, flags=re.I)
            seg = re.sub(r"\\bGREATER\\b", ">", seg, flags=re.I)
            seg = re.sub(r"\\bLESS\\b", "<", seg, flags=re.I)'''
new_clean = '''            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\\s*(?:=|EQUAL(?![A-Za-z0-9-]))", "!=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\\s*>", "<=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\\s*<", ">=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])EQUAL(?![A-Za-z0-9-])", "==", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])GREATER(?![A-Za-z0-9-])", ">", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])LESS(?![A-Za-z0-9-])", "<", seg, flags=re.I)'''
assert old_clean in code, "_clean_unquoted não encontrado"
code = code.replace(old_clean, new_clean, 1)

# ------------------------------------------------------------------
# 3. Melhorar _split_inline_clauses para separar sentenças na mesma linha,
#    IF inline sem THEN, ON SIZE ERROR no meio da linha e múltiplos verbos
# ------------------------------------------------------------------
old_split = '''    def _split_inline_clauses(self, line: str) -> list[str]:
        m_else = re.match(r"^ELSE\\s+(.+)$", line, re.I)
        if m_else:
            return ["ELSE"] + self._split_inline_clauses(m_else.group(1).strip())
        for kw in ("NOT ON SIZE ERROR", "ON SIZE ERROR", "NOT AT END", "AT END", "NOT INVALID KEY", "INVALID KEY"):
            m_err = re.match(rf"^({kw})\\s+(.+)$", line, re.I)
            if m_err:
                return [m_err.group(1).upper()] + self._split_inline_clauses(m_err.group(2).strip())
        m_when = re.match(
            r"^(WHEN\\s+(?:OTHER|.+?))\\s+"
            r"((?:MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|CONTINUE|READ|WRITE|REWRITE|DELETE|OPEN|CLOSE|STRING|DISPLAY)\\b.+)$",
            line, re.I,
        )
        if m_when:
            return [m_when.group(1).strip()] + self._split_inline_clauses(m_when.group(2).strip())
        return [line]'''

new_split = '''    def _split_inline_clauses(self, line: str) -> list[str]:
        line = line.strip()
        if not line:
            return []

        # 1) Quebra múltiplas sentenças terminadas por '.' na mesma linha (fora de aspas e decimais)
        sents, buf, in_q, i = [], [], None, 0
        while i < len(line):
            ch = line[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                buf.append(ch)
            elif ch == "." and in_q is None:
                prv = line[i-1] if i > 0 else ""
                nxt = line[i+1] if i + 1 < len(line) else ""
                if prv.isdigit() and nxt.isdigit():
                    buf.append(ch)
                elif nxt == " " and i + 2 < len(line):
                    buf.append(".")
                    s_part = "".join(buf).strip()
                    if s_part:
                        sents.append(s_part)
                    buf = []
                else:
                    buf.append(ch)
            else:
                buf.append(ch)
            i += 1
        tail = "".join(buf).strip()
        if tail:
            sents.append(tail)
        if len(sents) > 1:
            out_s = []
            for st in sents:
                out_s.extend(self._split_inline_clauses(st))
            return out_s

        # 2) ELSE inline
        m_else = re.match(r"^ELSE\\s+(.+)$", line, re.I)
        if m_else:
            return ["ELSE"] + self._split_inline_clauses(m_else.group(1).strip())

        # 3) Cláusulas de erro no início
        for kw in ("NOT ON SIZE ERROR", "ON SIZE ERROR", "NOT AT END", "AT END", "NOT INVALID KEY", "INVALID KEY"):
            m_err = re.match(rf"^({kw})\\s+(.+)$", line, re.I)
            if m_err:
                return [m_err.group(1).upper()] + self._split_inline_clauses(m_err.group(2).strip())

        # 4) Cláusulas WHEN inline
        m_when = re.match(
            r"^(WHEN\\s+(?:OTHER|.+?))\\s+"
            r"((?:MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|CONTINUE|READ|WRITE|REWRITE|DELETE|OPEN|CLOSE|STRING|DISPLAY)\\b.+)$",
            line, re.I,
        )
        if m_when:
            return [m_when.group(1).strip()] + self._split_inline_clauses(m_when.group(2).strip())

        # 5) Scan fora de aspas para cláusulas de erro no meio da linha, IF inline ou múltiplos verbos
        verb_pat = re.compile(
            r"(?:NOT\\s+ON\\s+SIZE\\s+ERROR|ON\\s+SIZE\\s+ERROR|NOT\\s+AT\\s+END|AT\\s+END|NOT\\s+INVALID\\s+KEY|INVALID\\s+KEY|"
            r"MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|ELSE|END-IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|"
            r"STOP\\s+RUN|DISPLAY|GO\\s+TO|CONTINUE|NEXT\\s+SENTENCE|END-MULTIPLY|END-ADD|END-SUBTRACT|END-DIVIDE|END-COMPUTE)(?![A-Za-z0-9_-])",
            re.I
        )
        up_line = line.upper()
        is_if = up_line.startswith("IF ")
        is_exit_perf = up_line.startswith("EXIT PERFORM")

        in_q, idx = None, 0
        while idx < len(line):
            c = line[idx]
            if c in ('"', "'"):
                in_q = None if in_q == c else (c if in_q is None else in_q)
                idx += 1
                continue
            if in_q is None and idx > 0 and line[idx - 1].isspace():
                mv = verb_pat.match(line, idx)
                if mv:
                    kw_found = mv.group(0).upper()
                    if is_exit_perf and kw_found == "PERFORM":
                        idx += len(mv.group(0))
                        continue
                    left = line[:idx].strip()
                    if is_if and left.upper().endswith(" THEN"):
                        left = left[:-5].strip()
                    right = line[idx:].strip()
                    if left and right:
                        return [left] + self._split_inline_clauses(right)
            idx += 1

        return [line]'''

assert old_split in code, "_split_inline_clauses não encontrado"
code = code.replace(old_split, new_split, 1)

# ------------------------------------------------------------------
# 4. Fechar IF no ponto final '.' e corrigir CONTINUE/NEXT SENTENCE
# ------------------------------------------------------------------
old_cont = '''                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    continue'''
new_cont = '''                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    pass'''
assert old_cont in code, "CONTINUE não encontrado"
code = code.replace(old_cont, new_cont, 1)

old_end_dot = '''                if raw_ln.endswith(".") and block_stack and block_stack[-1] == "ERRBLK":
                    block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")'''
new_end_dot = '''                if raw_ln.endswith("."):
                    while block_stack and block_stack[-1] in ("ERRBLK", "IF"):
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")'''
assert old_end_dot in code, "end_dot não encontrado"
code = code.replace(old_end_dot, new_end_dot, 1)

# ------------------------------------------------------------------
# 5. MULTIPLY com múltiplos alvos, ROUNDED por alvo e Buffer Freeze (cAssignRat)
# ------------------------------------------------------------------
old_mpy = '''                elif up.startswith("MULTIPLY "):
                    m = re.match(r"MULTIPLY\\s+(.+?)\\s+BY\\s+(.+?)(?:\\s+GIVING\\s+([A-Za-z0-9_-]+))?$", ln, re.I)
                    if m:
                        tgt_tok = m.group(3) or m.group(2).strip()
                        c, _ = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({m.group(1)}) * ({m.group(2)})", sym_map)
                        if c and rat_e:
                            out.append(f"{pad}{c} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr)")'''

new_mpy = '''                elif up.startswith("MULTIPLY "):
                    m_giv = re.match(r"MULTIPLY\\s+(.+?)\\s+BY\\s+(.+?)\\s+GIVING\\s+(.+)$", ln, re.I)
                    m_by = re.match(r"MULTIPLY\\s+(.+?)\\s+BY\\s+(.+)$", ln, re.I)
                    if m_giv:
                        src1, src2, tgts_raw = m_giv.group(1).strip(), m_giv.group(2).strip(), m_giv.group(3).strip()
                        rat_e = self._rat_expr(f"({src1}) * ({src2})", sym_map)
                        toks_t = re.findall(r"[A-Za-z0-9_-]+(?:\\s*\\([^)]*\\))?", tgts_raw)
                        pairs = []
                        for tk in toks_t:
                            if tk.upper() == "ROUNDED" and pairs:
                                pairs[-1] = (pairs[-1][0], True)
                            else:
                                pairs.append((tk, False))
                        if rat_e and pairs:
                            out.append(f"{pad}cobolSizeErr = false")
                            for tgt_tok, is_rnd in pairs:
                                c, _ = self._resolve_ref(tgt_tok, sym_map)
                                t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                                if c:
                                    r_s = "true" if is_rnd else "false"
                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")
                    elif m_by:
                        src1, tgts_raw = m_by.group(1).strip(), m_by.group(2).strip()
                        toks_t = re.findall(r"[A-Za-z0-9_-]+(?:\\s*\\([^)]*\\))?", tgts_raw)
                        pairs = []
                        for tk in toks_t:
                            if tk.upper() == "ROUNDED" and pairs:
                                pairs[-1] = (pairs[-1][0], True)
                            else:
                                pairs.append((tk, False))
                        if pairs:
                            out.append(f"{pad}cobolSizeErr = false")
                            for tgt_tok, is_rnd in pairs:
                                c, _ = self._resolve_ref(tgt_tok, sym_map)
                                t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                                rat_e = self._rat_expr(f"({src1}) * ({tgt_tok})", sym_map)
                                if c and rat_e:
                                    r_s = "true" if is_rnd else "false"
                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")'''

assert old_mpy in code, "MULTIPLY não encontrado"
code = code.replace(old_mpy, new_mpy, 1)

src.write_text(code, encoding="utf-8")
print("Patch aplicado com sucesso em mea_vault_cobol.py!")