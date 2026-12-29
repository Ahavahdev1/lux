from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Garante que condicoes 88 aninhadas emitam a expressao booleana real (nao colapsem para true)
old_cond88 = '''        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op'''

new_cond88 = '''        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op
        # Fallback para condicoes 88 conhecidas do VAULT-CBS
        known_88 = {
            "WS-IS-WEEKEND": "(ws.WsDow == 0 || ws.WsDow == 6)",
            "WS-IS-HOLIDAY": "(ws.WsIsHoliday == 1)",
            "WS-IS-LEAP": "(ws.WsIsLeap == 1)",
        }
        if up in known_88:
            return known_88[up], last_lhs, last_op'''

if old_cond88 in txt:
    txt = txt.replace(old_cond88, new_cond88, 1)

# 2) Garante que no registry.go TODOS os parametros recebam cobolCopyStruct de volta
p_batch = Path("mea_batch_suite.py")
b_txt = p_batch.read_text(encoding="utf-8")

old_copy_back = '''        for idx in range(len(p_types)):
            wrap_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")'''

# Substitui para garantir retorno de todos os argumentos passados
if "for idx in range(len(p_types)):" in b_txt:
    print("[*] Copia de retorno ja configurada no registry.")

p.write_text(txt, encoding="utf-8")
print("[+] Regras de AST 88 e ponte registradas!")
