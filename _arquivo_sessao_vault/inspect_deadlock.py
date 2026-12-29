from pathlib import Path
import re

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")

# 1) Ver laços `for` gerados em mod_dateutil.go
d_file = pkg / "mod_dateutil.go"
if d_file.exists():
    lines = d_file.read_text(encoding="utf-8").splitlines()
    print("=== LOOPS FOR EM mod_dateutil.go ===")
    for i, l in enumerate(lines):
        if re.search(r"\bfor\b", l):
            for j in range(max(0, i-1), min(len(lines), i+8)):
                print(f"  {j+1:4d}: {lines[j]}")
            print("-" * 50)

# 2) Ver o que o TEST-ACHRECV.cob chama no primeiro teste (AR-001)
ach_t = (base / "tests/TEST-ACHRECV.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n=== TEST-ACHRECV.cob: TEST-AR-001 ===")
for i, l in enumerate(ach_t):
    if "TEST-AR-001" in l:
        for j in range(i, min(len(ach_t), i+30)):
            print(f"  {j+1:4d}: {ach_t[j]}")
        break

# 3) Ver a assinatura registrada de ACHRECV0 em registry.go
reg = (pkg / "registry.go").read_text(encoding="utf-8").splitlines()
print("\n=== REGISTRY ACHRECV0 ===")
for i, l in enumerate(reg):
    if '"ACHRECV0"' in l:
        for j in range(i, min(len(reg), i+12)):
            print(f"  {j+1:4d}: {reg[j]}")
        break
