from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")

# 1) TEST-INTEG-FULL.cob linhas 542-575
inf = (base / "tests/TEST-INTEG-FULL.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("=== TEST-INTEG-FULL.cob (542-575) ===")
for i in range(541, min(575, len(inf))):
    print(f"  {i+1:4d}: {inf[i]}")

# 2) FILEIO0.cob DO-WRITE / DO-READ (ACCT)
fio = (base / "src/FILEIO0.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n=== FILEIO0.cob (READ/WRITE ACCT) ===")
for i, l in enumerate(fio):
    if "MOVE LS-FIO-DATA" in l or "READ ACCT-FILE" in l or "WRITE AF-ACCT-REC" in l:
        for j in range(max(0, i-3), min(len(fio), i+4)):
            print(f"  {j+1:4d}: {fio[j]}")
        print("  ---")

# 3) LOANPMT0.cob onde WS-LATE-FEE-AMT e calculado
lp = (base / "src/LOANPMT0.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n=== LOANPMT0.cob (LATE-FEE / PAST-DUE) ===")
for i, l in enumerate(lp):
    if "WS-LATE-FEE-AMT" in l or "LS-LOAN-INT-PORTION" in l:
        if any(k in l for k in ("COMPUTE", "MOVE", "ADD", "MULTIPLY")):
            print(f"  {i+1:4d}: {l}")

# 4) IF de DR-016 no Go gerado
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)
info_d = motor._build_module_ast(base / "tests/TEST-DORMANT.cob", shared_struct_names=shared, mod_prefix="Tst_")
print("\n=== TEST-DORMANT DR-016 Go ===")
dlines = info_d["func_src"].splitlines()
for i, l in enumerate(dlines):
    if "para_testDr016 = func()" in l:
        for j in range(i, min(len(dlines), i+20)):
            print(f"  {j+1:4d}: {dlines[j]}")
        break
