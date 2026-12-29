from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1. Aceitar decimais sem zero à esquerda (.1, .00001, .000000001)
old_re = r"^[+-]?\d+(?:\.\d+)?$"
new_re = r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$"
n_re = txt.count(old_re)
txt = txt.replace(old_re, new_re)
print(f"[+] Regex decimal atualizada em {n_re} lugares")

# Também na regex de alternância de _atomic_cond_to_go
old_re2 = r"[+-]?\d+(?:\.\d+)?"
if old_re2 in txt:
    # só substitui a que não foi substituída acima (dentro de grupos | )
    parts = txt.split(new_re)
    parts = [s.replace(old_re2, r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)") for s in parts]
    txt = new_re.join(parts)

# 2. Não quebrar sentença em ponto seguido de dígito (.1, .00001)
old_dot = "if prv.isdigit() and nxt.isdigit():"
n_dot = txt.count(old_dot)
txt = txt.replace(old_dot, "if nxt.isdigit():")
print(f"[+] Regra de ponto decimal atualizada em {n_dot} lugares")

p.write_text(txt, encoding="utf-8")
print(">>> PATCH APLICADO! <<<")
