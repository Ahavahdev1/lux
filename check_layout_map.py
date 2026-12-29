from pathlib import Path

print("=== IX101A.cbl (108..165) ===")
ix = Path("nist-ccvs85-modernization-benchmark/02_INDEXED_VSAM/cobol/IX101A.cbl").read_text(encoding="latin-1", errors="ignore").splitlines()
for i in range(107, min(165, len(ix))):
    print(f"{i+1}: {ix[i]}")

print("\n=== ix101a.go linha 1693 ===")
g = Path("nist_ix101a_sandbox/ix101a.go").read_text(encoding="utf-8").splitlines()
print(f"1693: {g[1692]}")

print("\n=== _layout_map em mea_vault_cobol.py ===")
m = Path("mea_vault_cobol.py").read_text(encoding="utf-8").splitlines()
for i, ln in enumerate(m, 1):
    if "_layout_map[" in ln:
        print(f"--- linha {i} ---")
        for j in range(max(0, i-12), min(len(m), i+8)):
            print(f"{j+1}: {m[j]}")
