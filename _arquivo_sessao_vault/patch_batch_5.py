from pathlib import Path
import re

# 1) Atualiza RUNTIME_GO com registro de reset de WorkingStorage
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# Adiciona pic_digits em FieldDef e parse_pic_max_abs
txt = txt.replace(
    "        self.max_abs = parse_pic_max_abs(pic)",
    "        self.max_abs = parse_pic_max_abs(pic)\n"
    "        self.pic_digits = len(str(self.max_abs)) if self.max_abs > 0 else 0",
    1,
)

# Adiciona cobolResetCallbacks no RUNTIME_GO
txt = txt.replace(
    "func cobolIsamReset() { cobolIsamDB = map[string]*cobolIsamTable{} }",
    "var cobolWsResets []func()\n"
    "func cobolRegisterReset(fn func()) { cobolWsResets = append(cobolWsResets, fn) }\n"
    "func cobolIsamReset() { cobolIsamDB = map[string]*cobolIsamTable{}; for _, fn := range cobolWsResets { fn() } }",
    1,
)

# Registra chaves qualificadas PARENT->CHILD em emit_structs (8o elemento: pic_digits -> ajustado via dict paralelo)
txt = txt.replace(
    "        self._filler_seq = 0",
    "        self._filler_seq = 0\n        self._digits_map: dict[str, int] = {}",
    1,
)

old_emit_leaf = '''                    sym_map[ch.cobol_name] = (full, ch.go_type, ch.scale, "", ch.occurs > 1 or ("[_OCC_]" in full), full, ch.max_abs)'''
new_emit_leaf = '''                    entry = (full, ch.go_type, ch.scale, "", ch.occurs > 1 or ("[_OCC_]" in full), full, ch.max_abs)
                    sym_map[ch.cobol_name] = entry
                    sym_map[f"{node.cobol_name}->{ch.cobol_name}"] = entry
                    if root_cobol_name:
                        sym_map[f"{root_cobol_name}->{ch.cobol_name}"] = entry
                    self._digits_map[full] = ch.pic_digits'''
assert old_emit_leaf in txt, "emit_leaf nao encontrado"
txt = txt.replace(
    "def _build_struct(node: FieldDef, struct_name: str, access_prefix: str):",
    "def _build_struct(node: FieldDef, struct_name: str, access_prefix: str, root_cobol_name: str = ''):",
    1,
)
txt = txt.replace(
    "_build_struct(ch, sub_type, sub_prefix)",
    "_build_struct(ch, sub_type, sub_prefix, root_cobol_name)",
    1,
)
txt = txt.replace(
    "_build_struct(r, sname, var_name)",
    "_build_struct(r, sname, var_name, r.cobol_name)",
    1,
)
txt = txt.replace(old_emit_leaf, new_emit_leaf, 1)

# Normalizador de FIELD OF/IN STRUCT -> STRUCT->FIELD
qual_helper = '''    def _normalize_qualified(self, text: str) -> str:
        return re.sub(r"\\b([A-Za-z0-9_-]+)\\s+(?:OF|IN)\\s+([A-Za-z0-9_-]+)\\b", r"\\2->\\1", text, flags=re.I)

'''
txt = txt.replace("    def _resolve_ref(", qual_helper + "    def _resolve_ref(", 1)

txt = txt.replace(
    "        up_raw = ref.strip().upper()",
    "        ref = self._normalize_qualified(ref)\n        up_raw = ref.strip().upper()",
    1,
)
txt = txt.replace(
    '        m_sub = re.match(r"^([A-Za-z0-9_-]+)\\((.+)\\)$", ref.strip())',
    '        m_sub = re.match(r"^([A-Za-z0-9_>-]+)\\((.+)\\)$", ref.strip())',
    1,
)
txt = txt.replace(
    '            m = re.match(r"[A-Za-z][A-Za-z0-9_-]*(?:\\([^)]*\\))?", s[i:])',
    '            m = re.match(r"[A-Za-z][A-Za-z0-9_>-]*(?:\\([^)]*\\))?", s[i:])',
    1,
)
txt = txt.replace(
    "        s = self._expand_functions(expr_str.strip(), sym_map)",
    "        s = self._expand_functions(self._normalize_qualified(expr_str.strip()), sym_map)",
    1,
)
txt = txt.replace(
    "        expanded = self._expand_functions(cond_str.strip(), sym_map)",
    "        expanded = self._expand_functions(self._normalize_qualified(cond_str.strip()), sym_map)",
    1,
)
txt = txt.replace(
    '        toks = re.findall(r\'"[^"]*"|\\\'[^\\\']*\\\'|[A-Za-z0-9_()-]+\', rest)',
    '        rest = self._normalize_qualified(rest)\n        toks = re.findall(r\'"[^"]*"|\\\'[^\\\']*\\\'|[A-Za-z0-9_()>\\-]+\', rest)',
    1,
)

# _emit_proc_go: reconhece SECTION. e coloca entry DEPOIS de atribuir todos os para_*!
old_para_split = '''        for ln in lines:
            up_base = ln[:-1].strip().upper() if ln.endswith(".") else ""
            if re.match(r"^[A-Za-z0-9_-]+\\.$", ln) and up_base not in SCOPE_TERMINATORS:
                paras.append((cur_para, cur_lines))
                cur_para = to_go_ident(ln[:-1], export=False)
                cur_lines = []
            else:
                cur_lines.append(ln)'''
new_para_split = '''        for ln in lines:
            m_sec = re.match(r"^([A-Za-z0-9_-]+)(?:\\s+SECTION)?\\.$", ln, re.I)
            up_base = m_sec.group(1).upper() if m_sec else ""
            if m_sec and up_base not in SCOPE_TERMINATORS:
                paras.append((cur_para, cur_lines))
                cur_para = to_go_ident(m_sec.group(1), export=False)
                cur_lines = []
            else:
                cur_lines.append(ln)'''
assert old_para_split in txt, "para_split nao encontrado"
txt = txt.replace(old_para_split, new_para_split, 1)

# Reordena paras para emitir entry DEPOIS de todos os para_* = func()
old_para_loop = '''        for pname, plines in paras:
            base_indent = 2 if pname != "entry" else 1'''
new_para_loop = '''        ordered_paras = [p for p in paras if p[0] != "entry"] + [p for p in paras if p[0] == "entry" and p[1]]
        for pname, plines in ordered_paras:
            base_indent = 2 if pname != "entry" else 1'''
assert old_para_loop in txt, "para_loop nao encontrado"
txt = txt.replace(old_para_loop, new_para_loop, 1)

# Corrige chamada final quando entry existe vs nao existe
old_call_first = '''        if para_names:
            out.append(f"    para_{para_names[0]}()")'''
new_call_first = '''        has_entry = any(p[0] == "entry" and p[1] for p in paras)
        if not has_entry and para_names:
            out.append(f"    para_{para_names[0]}()")'''
assert old_call_first in txt, "call_first nao encontrado"
txt = txt.replace(old_call_first, new_call_first, 1)

# EXIT PARAGRAPH / EXIT SECTION -> return!
old_exit = '''                elif up in ("CONTINUE", "EXIT", "EXIT PARAGRAPH", "EXIT SECTION", "NEXT SENTENCE"):
                    continue'''
new_exit = '''                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    continue
                elif up in ("EXIT PARAGRAPH", "EXIT SECTION"):
                    out.append(f"{pad}return")'''
assert old_exit in txt, "old_exit nao encontrado"
txt = txt.replace(old_exit, new_exit, 1)

# MOVE com qualificado (MOVE X OF Y TO Z OF W)
old_move_block = '''                elif up.startswith("MOVE "):
                    m = re.match(r"MOVE\\s+(?:CORRESPONDING\\s+)?(.+?)\\s+TO\\s+(.+)$", ln, re.I)'''
new_move_block = '''                elif up.startswith("MOVE "):
                    m = re.match(r"MOVE\\s+(?:CORRESPONDING\\s+)?(.+?)\\s+TO\\s+(.+)$", self._normalize_qualified(ln), re.I)'''
assert old_move_block in txt, "old_move_block nao encontrado"
txt = txt.replace(old_move_block, new_move_block, 1)

# STRING ... DELIMITED BY ... INTO <tgt> real com concatenacao e zero-padding
old_string = '''                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\\s+(.+?)\\s+INTO\\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_st:
                        tgt, tgt_type = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt:
                            if tgt_type == "int64":
                                out.append(f'{pad}{tgt} = cobolNumval(fmt.Sprint({tgt}))')
                            else:
                                out.append(f'{pad}{tgt} = strings.TrimSpace({tgt})')'''
new_string = '''                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\\s+(.+?)\\s+INTO\\s+([A-Za-z0-9_>-]+)", self._normalize_qualified(ln), re.I)
                    if m_st:
                        raw_srcs = re.split(r"\\bDELIMITED\\s+BY\\s+(?:SIZE|SPACES?|\"[^\"]*\"|'[^']*'|\\S+)", m_st.group(1), flags=re.I)
                        src_exprs = []
                        for chunk in raw_srcs:
                            for tok in re.findall(r'"[^"]*"|\\\'[^\\\']*\\\'|[A-Za-z0-9_>-]+', chunk):
                                if tok.upper() in ("DELIMITED", "BY", "SIZE", "WITH", "POINTER"):
                                    continue
                                if tok.startswith(('"', "'")):
                                    src_exprs.append('"' + tok[1:-1] + '"')
                                else:
                                    r_s, t_s = self._resolve_ref(tok, sym_map)
                                    if r_s:
                                        if t_s == "int64":
                                            dig = self._digits_map.get(r_s, 0)
                                            src_exprs.append(f'fmt.Sprintf("%0{dig}d", {r_s})' if dig > 0 else f'fmt.Sprint({r_s})')
                                        else:
                                            src_exprs.append(r_s)
                        tgt, tgt_type = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt and src_exprs:
                            joined = " + ".join(src_exprs)
                            if tgt_type == "int64":
                                out.append(f'{pad}{tgt} = cobolNumval({joined})')
                            else:
                                out.append(f'{pad}{tgt} = {joined}')'''
assert old_string in txt, "old_string nao encontrado"
txt = txt.replace(old_string, new_string, 1)

# WorkingStorage persistente no pacote (com init uma vez + reset no cobolIsamReset)
old_func_src = '''        func_src = "\\n".join([
            f"func {fn_name}({', '.join(params_go)}) {{",
            f"    var ws {ws_struct_name}",
            "\\n".join(ws_inits) if ws_inits else "",
            "    _ = ws",
            "    var returnCode int64; _ = returnCode",'''
new_func_src = '''        ws_var_decl = (
            f"var ws_{mod_name} {ws_struct_name}\\n"
            f"var wsInit_{mod_name} bool\\n"
            f"func init() {{ cobolRegisterReset(func() {{ ws_{mod_name} = {ws_struct_name}{{}}; wsInit_{mod_name} = false }}) }}"
        ) if mod_prefix else ""
        ws_local_or_static = (
            f"    if !wsInit_{mod_name} {{\\n        wsInit_{mod_name} = true\\n        ws := &ws_{mod_name}\\n"
            + ("\\n".join("    " + l for l in ws_inits) + "\\n" if ws_inits else "")
            + "        _ = ws\\n    }\\n    ws := &ws_" + mod_name
        ) if mod_prefix else (
            f"    var ws {ws_struct_name}\\n" + ("\\n".join(ws_inits) if ws_inits else "")
        )
        func_src = "\\n".join([
            ws_var_decl,
            f"func {fn_name}({', '.join(params_go)}) {{",
            ws_local_or_static,
            "    _ = ws",
            "    var returnCode int64; _ = returnCode",'''
assert old_func_src in txt, "old_func_src nao encontrado"
txt = txt.replace(old_func_src, new_func_src, 1)

p.write_text(txt, encoding="utf-8")
print("[+] 5 upgrades estruturais aplicados em mea_vault_cobol.py!")
