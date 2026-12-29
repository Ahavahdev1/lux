import shutil
from pathlib import Path

print("cobc no PATH:", shutil.which("cobc"))
tests_dir = Path("bankPoC/cobol-banking-system/tests")
if tests_dir.exists():
    tfiles = sorted(p.name for p in tests_dir.glob("*"))
    print(f"Suites em tests/ ({len(tfiles)}):", tfiles[:15])

regd_go = Path("scripts_gerados/vault_cbs_go_v9/regdchk0.go").read_text(encoding="utf-8")
lines = regd_go.splitlines()
print("\n--- regdchk0.go (structs + Executar_Regdchk0) ---")
for i, l in enumerate(lines):
    if l.startswith(("type ", "func Executar_")):
        print(f"{i+1:4d}: {l}")
