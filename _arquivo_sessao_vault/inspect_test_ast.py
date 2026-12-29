from pathlib import Path
import re

base = Path("bankPoC/cobol-banking-system")
motor_path = Path("mea_vault_cobol.py")

from mea_vault_cobol import CobolToGoMotorMEA
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

# Analisa a AST do TEST-DATEUTIL gerado
info_t = motor._build_module_ast(base / "tests/TEST-DATEUTIL.cob", shared_struct_names=shared, mod_prefix="Tst_")
t_lines = info_t["func_src"].splitlines()

print("=== LAÇOS FOR DENTRO DO PRÓPRIO TEST-DATEUTIL ===")
for i, l in enumerate(t_lines):
    if re.search(r"^\s*for\b", l):
        print(f"Linha {i+1}: {l.strip()}")

print("\n=== PARÁGRAFOS CHAMADOS DENTRO DO TEST-DATEUTIL ===")
calls = [l.strip() for l in t_lines if "para_" in l and "func()" not in l]
print(f"Total de chamadas a parágrafos: {len(calls)}")
for c in calls[:15]:
    print(f"  {c}")
