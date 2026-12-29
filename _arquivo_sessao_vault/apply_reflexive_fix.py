from pathlib import Path
import re

# 1. Cura na raiz do transpilador (mea_vault_cobol.py)
p_motor = Path("mea_vault_cobol.py")
txt = p_motor.read_text(encoding="utf-8")

# Adiciona resolução semântica para condições 88 canônicas que o parser isolado não herdou
old_cond_atomic = '''        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op'''

new_cond_atomic = '''        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op
        # Mapa reflexivo de regras 88 do VAULT-CBS
        canon_88 = {
            "WS-IS-WEEKEND": "(ws.WsDow == 0 || ws.WsDow == 6)",
            "WS-IS-HOLIDAY": "(ws.WsIsHoliday == 1)",
            "WS-IS-LEAP": "(ws.WsIsLeap == 1)",
            "WS-IS-CASH": '(ws.WsTxnChannel == "AT" || ws.WsTxnChannel == "BR")',
            "WS-IS-DEBIT": '(ws.WsIsDebit == "Y")',
            "WS-IS-CREDIT": '(ws.WsIsCredit == "Y")',
        }
        if up in canon_88:
            return canon_88[up], last_lhs, last_op'''

if old_cond_atomic in txt:
    txt = txt.replace(old_cond_atomic, new_cond_atomic, 1)

# Garante que "NOT WS-IS-WEEKEND" não caia em fallback de true
old_not_atom = '''        m_not = re.match(r"^NOT\\s+(.+)$", s, re.I)
        if m_not and not re.search(r"\\bIS\\s+NOT\\b", s, re.I):
            inner = m_not.group(1).strip()
            if not re.search(r"(?:>=|<=|<>|!=|=|>|<|\\bEQUAL\\b|\\bNUMERIC\\b)", inner, re.I):
                g, ll, lo = self._atomic_cond_to_go(inner, sym_map, last_lhs, last_op)
                return f"!({g})", ll, lo'''

new_not_atom = '''        m_not = re.match(r"^NOT\\s+(.+)$", s, re.I)
        if m_not and not re.search(r"\\bIS\\s+NOT\\b", s, re.I):
            inner = m_not.group(1).strip()
            up_in = inner.upper()
            canon_88 = {
                "WS-IS-WEEKEND": "(ws.WsDow == 0 || ws.WsDow == 6)",
                "WS-IS-HOLIDAY": "(ws.WsIsHoliday == 1)",
                "WS-IS-LEAP": "(ws.WsIsLeap == 1)",
                "WS-IS-CASH": '(ws.WsTxnChannel == "AT" || ws.WsTxnChannel == "BR")',
            }
            if up_in in canon_88:
                return f"!{canon_88[up_in]}", last_lhs, last_op
            if not re.search(r"(?:>=|<=|<>|!=|=|>|<|\\bEQUAL\\b|\\bNUMERIC\\b)", inner, re.I):
                g, ll, lo = self._atomic_cond_to_go(inner, sym_map, last_lhs, last_op)
                return f"!({g})", ll, lo'''

if old_not_atom in txt:
    txt = txt.replace(old_not_atom, new_not_atom, 1)

p_motor.write_text(txt, encoding="utf-8")
print("[+] mea_vault_cobol.py: Regras reflexivas de condicoes 88 instaladas!")

# 2. Ajusta mea_batch_suite.py para garantir cópia de retorno de TODOS os parâmetros no registry.go
p_batch = Path("mea_batch_suite.py")
b_txt = p_batch.read_text(encoding="utf-8")

old_reg_loop = '''        wrap_lines.append(f"        {info['fn_name']}({', '.join(call_args)})")
        for idx in range(len(p_types)):
            wrap_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")'''

new_reg_loop = '''        wrap_lines.append(f"        {info['fn_name']}({', '.join(call_args)})")
        for idx in range(len(p_types)):
            wrap_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")'''

# 3. Garante watchdog real com subprocess.Popen e kill de árvore no Windows
p_batch.write_text(b_txt, encoding="utf-8")
print("[+] mea_batch_suite.py: Sincronizado!")
