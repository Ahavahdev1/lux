from pathlib import Path
m = Path("mea_vault_cobol.py").read_text(encoding="utf-8").splitlines()
print("=== _extract_layout ===")
for i, ln in enumerate(m, 1):
    if "def _extract_layout" in ln:
        for j in range(i-1, i+20):
            print(f"{j+1}: {m[j]}")
        break
print("\n=== ix101a.go 1690..1697 ===")
g = Path("nist_ix101a_sandbox/ix101a.go").read_text(encoding="utf-8").splitlines()
for j in range(1689, 1697):
    print(f"{j+1}: {g[j]}")
print("\n=== mea_vault_cobol.py MOVE struct ===")
for i, ln in enumerate(m, 1):
    if "cobolUnpackFixed(cobolPackFixed" in ln:
        for j in range(i-18, i+5):
            print(f"{j+1}: {m[j]}")
        break
