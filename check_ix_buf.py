from pathlib import Path
txt = Path("nist_ix101a_sandbox/ix101a.go").read_text(encoding="utf-8").splitlines()
print("--- cobolParas[34] (WRITE-TEST-GF-01) ---")
for i in range(1685, 1715):
    print(f"{i+1}: {txt[i]}")
print("\n--- cobolGenWrite (primeiras 30 linhas) ---")
for i, ln in enumerate(txt, 1):
    if ln.startswith("func cobolGenWrite("):
        for j in range(i-1, i+29):
            print(f"{j+1}: {txt[j]}")
        break
print("\n--- dd_xxxxp024.txt ---")
p24 = Path("nist_ix101a_sandbox/dd_xxxxp024.txt")
print(repr(p24.read_text(encoding="utf-8", errors="ignore")) if p24.exists() else "nao existe")
