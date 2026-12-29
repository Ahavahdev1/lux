from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Protege IS/ARE/THAN/TO para nao mutilar WS-IS-CREDIT, WS-IS-CASH, etc.
old_sc = 's_clean = re.sub(r"\\b(?:IS|ARE|THAN|TO)\\b", " ", s, flags=re.I)'
new_sc = 's_clean = re.sub(r"(?<![A-Za-z0-9-])(?:IS|ARE|THAN|TO)(?![A-Za-z0-9-])", " ", s, flags=re.I)'
assert old_sc in txt, "Fix 1 nao encontrado"
txt = txt.replace(old_sc, new_sc, 1)

# 2) LOW-VALUES / HIGH-VALUES em _val_expr e _literal_to_go + nao confundir hifen de identificador com subtracao
old_val_sp = '''        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"'''
new_val_sp = '''        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"
        if up in ("LOW-VALUE", "LOW-VALUES", "HIGH-VALUE", "HIGH-VALUES", "QUOTE", "QUOTES"):
            return "0" if target_type == "int64" else '""' '''
assert old_val_sp in txt, "Fix 2a nao encontrado"
txt = txt.replace(old_val_sp, new_val_sp, 1)

old_arith_chk = '''            lhs_go = self._arith_expr(lhs_raw, sym_map) if any(x in lhs_raw for x in ("+", "-", "*", "/", "cobol")) else self._val_expr(lhs_raw, sym_map)
            lhs_type = ""
            for v in sym_map.values():
                if v[0] == lhs_go:
                    lhs_type = v[1]; break
            rhs_go = self._arith_expr(rhs_raw, sym_map) if any(x in rhs_raw for x in ("+", "-", "*", "/", "cobol")) else self._val_expr(rhs_raw, sym_map, lhs_type)'''
new_arith_chk = '''            _is_arith = lambda ex: bool(re.search(r"(\\s[+\\-*/]\\s|[+*/]|cobol[A-Za-z]+\\()", ex))
            lhs_go = self._arith_expr(lhs_raw, sym_map) if _is_arith(lhs_raw) else self._val_expr(lhs_raw, sym_map)
            lhs_type = ""
            for v in sym_map.values():
                if v[0] == lhs_go:
                    lhs_type = v[1]; break
            rhs_go = self._arith_expr(rhs_raw, sym_map) if _is_arith(rhs_raw) else self._val_expr(rhs_raw, sym_map, lhs_type)'''
assert old_arith_chk in txt, "Fix 2b nao encontrado"
txt = txt.replace(old_arith_chk, new_arith_chk, 1)

# 3) Propaga OCCURS do grupo pai para filhos (OFACCHK0: WS-WATCH-NAME(WS-IDX))
old_build = '''                if ch.children and any(x.level != 88 for x in ch.children):
                    sub_type = _unique_sname(f"{struct_name}_{fname}")
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{sub_type}")
                    sub_prefix = f"{access_prefix}.{fname}" if access_prefix else fname
                    _build_struct(ch, sub_type, sub_prefix)
                    sym_map[ch.cobol_name] = (sub_prefix, "struct", 0, sub_type, ch.occurs > 1, sub_prefix)
                else:
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{ch.go_type}")
                    full = f"{access_prefix}.{fname}" if access_prefix else fname
                    sym_map[ch.cobol_name] = (full, ch.go_type, ch.scale, "", ch.occurs > 1, full)'''
new_build = '''                if ch.children and any(x.level != 88 for x in ch.children):
                    sub_type = _unique_sname(f"{struct_name}_{fname}")
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{sub_type}")
                    sub_prefix = f"{access_prefix}.{fname}" if access_prefix else fname
                    if ch.occurs > 1:
                        sub_prefix += "[_OCC_]"
                    _build_struct(ch, sub_type, sub_prefix)
                    sym_map[ch.cobol_name] = (sub_prefix, "struct", 0, sub_type, ch.occurs > 1, sub_prefix)
                else:
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{ch.go_type}")
                    full = f"{access_prefix}.{fname}" if access_prefix else fname
                    if ch.occurs > 1:
                        full += "[_OCC_]"
                    sym_map[ch.cobol_name] = (full, ch.go_type, ch.scale, "", ch.occurs > 1 or ("[_OCC_]" in full), full)'''
assert old_build in txt, "Fix 3a nao encontrado"
txt = txt.replace(old_build, new_build, 1)

old_res_arr = '''                if is_arr:
                    gi = self._arith_expr(inner, sym_map)
                    return f"{vpath}[cobolIdx({gi}, len({vpath}))]", gtype'''
new_res_arr = '''                if is_arr or "[_OCC_]" in vpath:
                    gi = self._arith_expr(inner, sym_map)
                    if "[_OCC_]" in vpath:
                        arr_base = vpath.split("[_OCC_]", 1)[0]
                        return vpath.replace("[_OCC_]", f"[cobolIdx({gi}, len({arr_base}))]", 1), gtype
                    return f"{vpath}[cobolIdx({gi}, len({vpath}))]", gtype'''
assert old_res_arr in txt, "Fix 3b nao encontrado"
txt = txt.replace(old_res_arr, new_res_arr, 1)

# 4) FUNCTION MOD(A B) sem virgula + blindagem de identificadores Go com ponto no _arith_expr
old_fn_args = '''            if cur:
                args.append("".join(cur).strip())
            gargs = [self._arith_expr(a, sym_map) for a in args]'''
new_fn_args = '''            if cur:
                args.append("".join(cur).strip())
            if len(args) == 1 and fn in ("MOD", "REM", "MAX", "MIN"):
                parts_sp = [x for x in args[0].split() if x]
                if len(parts_sp) == 2:
                    args = parts_sp
            gargs = [self._arith_expr(a, sym_map) for a in args]'''
assert old_fn_args in txt, "Fix 4a nao encontrado"
txt = txt.replace(old_fn_args, new_fn_args, 1)

old_arith_id = '''            m = re.match(r"[A-Za-z][A-Za-z0-9_-]*(?:\\([^)]*\\))?", s[i:])
            if m and not (i > 0 and s[i-1] == "."):
                tok = m.group(0)
                if tok.startswith(("cobol", "strings.", "int64")):'''
new_arith_id = '''            m_go = re.match(r"(?:ws|[a-z][A-Za-z0-9_]*)(?:\\.[A-Z][A-Za-z0-9_]*(?:\\[[^\\]]+\\])?)+", s[i:])
            if m_go:
                out.append(m_go.group(0))
                i += len(m_go.group(0))
                continue
            m = re.match(r"[A-Za-z][A-Za-z0-9_-]*(?:\\([^)]*\\))?", s[i:])
            if m and not (i > 0 and s[i-1] == "."):
                tok = m.group(0)
                if tok.startswith(("cobol", "strings.", "int64", "fmt.")):'''
assert old_arith_id in txt, "Fix 4b nao encontrado"
txt = txt.replace(old_arith_id, new_arith_id, 1)

# 5) GO TO / NEXT SENTENCE / EXIT PERFORM nos starters e _emit_proc_go
old_starters = '            "STRING ", "END-STRING", "UNSTRING ", "SET ", "DISPLAY ", "CONTINUE",'
new_starters = '            "STRING ", "END-STRING", "UNSTRING ", "SET ", "DISPLAY ", "CONTINUE", "GO TO ", "NEXT SENTENCE", "EXIT PERFORM", "INSPECT ",'
assert old_starters in txt, "Fix 5a nao encontrado"
txt = txt.replace(old_starters, new_starters, 1)

old_cont = '                elif up in ("CONTINUE", "EXIT", "EXIT PARAGRAPH", "EXIT SECTION"):'
new_cont = (
    '                elif up in ("CONTINUE", "EXIT", "EXIT PARAGRAPH", "EXIT SECTION", "NEXT SENTENCE"):\n'
    '                    continue\n'
    '                elif up == "EXIT PERFORM":\n'
    '                    out.append(f"{pad}break")\n'
    '                elif up.startswith("GO TO "):\n'
    '                    tgt_p = to_go_ident(ln[6:].strip().split()[0], export=False)\n'
    '                    if tgt_p in para_names:\n'
    '                        out.append(f"{pad}para_{tgt_p}(); return")\n'
    '                elif False:'
)
assert old_cont in txt, "Fix 5b nao encontrado"
txt = txt.replace(old_cont, new_cont, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Todos os 5 fixes aplicados em mea_vault_cobol.py!")
