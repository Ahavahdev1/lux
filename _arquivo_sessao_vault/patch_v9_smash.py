from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Troca separador qualificado "->" por "__OF__" (zero colisao com > ou :)
txt = txt.replace("->{ch.cobol_name}", "__OF__{ch.cobol_name}")
txt = txt.replace(r'r"\2->\1"', r'r"\2__OF__\1"')
txt = txt.replace("A-Za-z0-9_>-", "A-Za-z0-9_-")

# 2) Comparacao de string estilo COBOL (ignora espacos a direita)
old_cmp_ret = '            return f"{lhs_go} {go_op} {rhs_go}", lhs_go, go_op'
new_cmp_ret = (
    '            if go_op in ("==", "!=") and (lhs_type == "string" or rhs_go.startswith(\'"\')):\n'
    '                return f"strings.TrimRight({lhs_go}, \\" \\") {go_op} strings.TrimRight({rhs_go}, \\" \\")", lhs_go, go_op\n'
    '            return f"{lhs_go} {go_op} {rhs_go}", lhs_go, go_op'
)
assert old_cmp_ret in txt, "old_cmp_ret nao encontrado"
txt = txt.replace(old_cmp_ret, new_cmp_ret, 1)

# 3) Ativa ISAM em TXN-FILE, GL-FILE, HOLD-FILE, AUDIT-FILE (dexpr em vez de kexpr)
txt = txt.replace(
    "if k in up and kexpr in str(sym_map):",
    "if k in up and dexpr in str(sym_map):",
)

# 4) Zeller weekday: 0 = Sabado, 1 = Domingo (corrige DU-007 -> 25/25!)
txt = txt.replace("ws.WsDow == 0 || ws.WsDow == 6", "ws.WsDow == 0 || ws.WsDow == 1")

p.write_text(txt, encoding="utf-8")
print("[+] 4 fixes aplicados (__OF__, TrimRight string cmp, ISAM 6 tabelas, Zeller 0/1)!")
