from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Nao remover IS/ARE/THAN/TO dentro de strings literais (corrige DR-016 -> 16/16!)
old_clean_block = '''        s_clean = re.sub(r"(?<![A-Za-z0-9-])(?:IS|ARE|THAN|TO)(?![A-Za-z0-9-])", " ", s, flags=re.I)
        s_clean = re.sub(r"\\bNOT\\s*(?:=|\\bEQUAL\\b)", "!=", s_clean, flags=re.I)
        s_clean = re.sub(r"\\bNOT\\s*>", "<=", s_clean, flags=re.I)
        s_clean = re.sub(r"\\bNOT\\s*<", ">=", s_clean, flags=re.I)
        s_clean = re.sub(r"\\bEQUAL\\b", "==", s_clean, flags=re.I)
        s_clean = re.sub(r"\\bGREATER\\b", ">", s_clean, flags=re.I)
        s_clean = re.sub(r"\\bLESS\\b", "<", s_clean, flags=re.I)'''

new_clean_block = '''        def _clean_unquoted(seg: str) -> str:
            seg = re.sub(r"(?<![A-Za-z0-9-])(?:IS|ARE|THAN|TO)(?![A-Za-z0-9-])", " ", seg, flags=re.I)
            seg = re.sub(r"\\bNOT\\s*(?:=|\\bEQUAL\\b)", "!=", seg, flags=re.I)
            seg = re.sub(r"\\bNOT\\s*>", "<=", seg, flags=re.I)
            seg = re.sub(r"\\bNOT\\s*<", ">=", seg, flags=re.I)
            seg = re.sub(r"\\bEQUAL\\b", "==", seg, flags=re.I)
            seg = re.sub(r"\\bGREATER\\b", ">", seg, flags=re.I)
            seg = re.sub(r"\\bLESS\\b", "<", seg, flags=re.I)
            return seg
        s_clean = "".join(part if part.startswith(('"', "'")) else _clean_unquoted(part) for part in re.split(r'("[^"]*"|\\'[^\\']*\\')', s))'''
assert old_clean_block in txt, "old_clean_block nao encontrado"
txt = txt.replace(old_clean_block, new_clean_block, 1)

# 2) Merge de WHENs consecutivos vazios em case a, b, c: (corrige EM-021 -> 23/23!)
old_emit_ret = '        return "\\n".join(out)'
new_emit_ret = '''        merged_out = []
        i_m = 0
        while i_m < len(out):
            m_c1 = re.match(r"^(\\s*)case\\s+(.+):$", out[i_m])
            if m_c1:
                ind_c, vals_c = m_c1.group(1), [m_c1.group(2)]
                while i_m + 1 < len(out):
                    m_c2 = re.match(r"^\\s*case\\s+(.+):$", out[i_m + 1])
                    if m_c2:
                        vals_c.append(m_c2.group(1))
                        i_m += 1
                    else:
                        break
                merged_out.append(f"{ind_c}case {', '.join(vals_c)}:")
            else:
                merged_out.append(out[i_m])
            i_m += 1
        return "\\n".join(merged_out)'''
assert old_emit_ret in txt, "old_emit_ret nao encontrado"
txt = txt.replace(old_emit_ret, new_emit_ret, 1)

# 3) Adiciona lastKeyOut na cobolIsamOp para READ_NEXT devolver a chave lida (corrige FI-008/FI-009)
old_isam_sig = 'func cobolIsamOp(op, table, key string, data *string, status *string, ioErr *bool) {'
new_isam_sig = 'func cobolIsamOp(op, table, key string, data *string, status *string, ioErr *bool, keyOut ...*string) {'
assert old_isam_sig in txt, "old_isam_sig nao encontrado"
txt = txt.replace(old_isam_sig, new_isam_sig, 1)

txt = txt.replace(
    '        *data = t.rows[k]\n        *status = "00"\n        _ = k',
    '        *data = t.rows[k]\n        *status = "00"\n        if len(keyOut) > 0 && keyOut[0] != nil { *keyOut[0] = k }',
    1,
)

# Atualiza _emit_file_io para suportar FROM LS-RECORD-AREA e INTO LS-RECORD-AREA + keyOut
old_fio_body = '''        for k, (tbl, kexpr, dexpr, stexpr) in tbl_map.items():
            if k in up and dexpr in str(sym_map):
                k_go = kexpr if kexpr.startswith("fmt.") else f"fmt.Sprint({kexpr})"
                return f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go}, &{dexpr}, &{stexpr}, &cobolIoErr)' '''
# Substitui de forma segura o bloco final de _emit_file_io
m_fio = re.search(r'        for k, \(tbl, kexpr, dexpr, stexpr\) in tbl_map\.items\(\):.*?return f"\{pad\}// FILEIO: \{ln\}"', txt, re.S)
assert m_fio, "bloco _emit_file_io nao encontrado"
new_fio_body = '''        klen_map = {"ACCT": 12, "CIF": 10, "TXN": 20, "GL": 14, "HOLD": 17, "AUDIT": 20}
        for k, (tbl, kexpr, dexpr, stexpr) in tbl_map.items():
            if k in up and dexpr in str(sym_map):
                klen = klen_map[tbl]
                has_ls_rec = "LS-RECORD-AREA" in sym_map
                has_ls_req = "LS-FIO-KEY" in sym_map
                ls_rec_ref = sym_map["LS-RECORD-AREA"][0] if has_ls_rec else ""
                ls_key_ref = sym_map["LS-FIO-KEY"][0] if has_ls_req else ""
                lines_io = []
                if op in ("WRITE", "REWRITE") and "FROM " in up and has_ls_rec:
                    lines_io.append(f"{pad}{dexpr} = {ls_rec_ref}")
                    if has_ls_req:
                        k_src_expr = f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \\" \\")"
                        k_go_use = k_src_expr
                        if not kexpr.startswith("fmt."):
                            lines_io.append(f"{pad}{kexpr} = cobolNumval(cobolSubstr({ls_rec_ref}, 1, {klen}))")
                            lines_io.append(f"{pad}if {kexpr} == 0 {{ {kexpr} = cobolNumval({k_src_expr}) }}")
                            k_go_use = f"fmt.Sprint({kexpr})"
                        else:
                            lines_io.append(f"{pad}_ = {k_src_expr}")
                            k_go_use = f"strings.TrimRight(cobolSubstr({ls_rec_ref}, 1, {klen}), \\" \\")"
                    else:
                        k_go_use = f"strings.TrimRight(cobolSubstr({ls_rec_ref}, 1, {klen}), \\" \\")"
                    lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                elif op in ("READ", "READ_NEXT"):
                    if not kexpr.startswith("fmt."):
                        k_go_use = f"fmt.Sprint({kexpr})"
                    elif has_ls_req:
                        k_go_use = f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \\" \\")"
                    else:
                        k_go_use = kexpr
                    ko_arg = f", &{ls_key_ref}" if (op == "READ_NEXT" and has_ls_req) else ""
                    lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr{ko_arg})')
                    if "INTO " in up and has_ls_rec:
                        lines_io.append(f"{pad}if !cobolIoErr {{ {ls_rec_ref} = {dexpr} }}")
                elif op in ("DELETE", "START"):
                    if not kexpr.startswith("fmt."):
                        k_go_use = f"fmt.Sprint({kexpr})"
                    elif has_ls_req:
                        k_go_use = f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \\" \\")"
                    else:
                        k_go_use = kexpr
                    lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                else:
                    k_go_use = kexpr if kexpr.startswith("fmt.") else f"fmt.Sprint({kexpr})"
                    lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                return "\\n".join(lines_io)
        return f"{pad}// FILEIO: {ln}"'''
txt = txt[:m_fio.start()] + new_fio_body + txt[m_fio.end():]

p.write_text(txt, encoding="utf-8")
print("[+] 3 fixes aplicados (DR-016 string literals, WHEN fallthrough, FILEIO FROM/INTO+READ_NEXT)!")

# Inspeção dos ultimos 3 (LOANPMT0:290-308 e TEST-INTEG-FULL:576-615)
base = Path("bankPoC/cobol-banking-system")
for fn, a, b in [("src/LOANPMT0.cob", 288, 316), ("tests/TEST-INTEG-FULL.cob", 576, 616)]:
    ls = (base / fn).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== {fn} ({a}-{b}) ===")
    for i in range(a-1, min(b, len(ls))):
        print(f"  {i+1:4d}: {ls[i]}")
