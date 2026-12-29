from pathlib import Path
import re

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")

# 1. Condição real no DATEUTIL.cob original
d_src = (base / "src/DATEUTIL.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("=== DATEUTIL.cob (Trecho do DO-BDAY original) ===")
for i, l in enumerate(d_src):
    if "DO-BDAY" in l:
        for j in range(i, min(len(d_src), i + 25)):
            print(f"{j+1:4d}: {d_src[j]}")
        break

# 2. O que o gerador escreveu no mod_dateutil.go em para_doBday
if (pkg / "mod_dateutil.go").exists():
    d_go = (pkg / "mod_dateutil.go").read_text(encoding="utf-8").splitlines()
    print("\n=== mod_dateutil.go (para_doBday gerado) ===")
    for i, l in enumerate(d_go):
        if "para_doBday = func()" in l:
            for j in range(i, min(len(d_go), i + 28)):
                print(f"{j+1:4d}: {d_go[j]}")
            break
