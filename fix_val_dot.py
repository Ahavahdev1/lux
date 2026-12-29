from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_val = """val_m = re.search(r"\\bVALUE\\s+(?:IS\\s+)?(\\"[^\\"]*\\"|'[^']*'|[A-Za-z0-9_+-]+(?:\\.\\d+)?)", rest, re.I)"""
new_val = """val_m = re.search(r"\\bVALUE\\s+(?:IS\\s+)?(\\"[^\\"]*\\"|'[^']*'|[+-]?\\.\\d+|[A-Za-z0-9_+-]+(?:\\.\\d+)?)", rest, re.I)"""
assert old_val in txt, "old_val nao encontrado"
txt = txt.replace(old_val, new_val, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Linha 1092 atualizada com sucesso!")
