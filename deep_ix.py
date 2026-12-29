import os, re, subprocess
from pathlib import Path

p = Path("nist_ix101a_sandbox/ix101a.go")
txt = p.read_text(encoding="utf-8")

# 1. Injeta debug e roda
old = 'if strings.TrimRight(ws.TestResults.POrF, " ") == strings.TrimRight("FAIL*", " ") {'
if old in txt and "DEBUG IX FAIL" not in txt:
    new = old + '\n            fmt.Println("DEBUG IX FAIL ->", ws.TestResults.ParName, "REMARK:", ws.TestResults.ReMark, "COMP:", ws.TestComputed, "CORR:", ws.TestCorrect)'
    txt_dbg = txt.replace(old, new, 1)
    p.write_text(txt_dbg, encoding="utf-8")

env = os.environ.copy()
env["COBOL_DD_XXXXX055"] = str(Path("nist_ix101a_sandbox/dd_xxxxx055.txt").resolve())
env["COBOL_DD_XXXXP024"] = str(Path("nist_ix101a_sandbox/dd_xxxxp024.txt").resolve())
env["COBOL_DD_XXXXX062"] = str(Path("nist_ix101a_sandbox/dd_xxxxx062.txt").resolve())
proc = subprocess.run(["go", "run", "."], cwd="nist_ix101a_sandbox", env=env, capture_output=True, text=True)
print("=== 1. DEBUG RUN ===")
print(proc.stdout)
if proc.stderr: print("STDERR:", proc.stderr)

# 2. Mostra as linhas de cobolUnpackFixed/cobolPackFixed no ix101a.go
print("=== 2. COPY PLANA GERADA ===")
for i, ln in enumerate(txt.splitlines(), 1):
    if "cobolUnpackFixed(cobolPackFixed" in ln or "cobolGenWrite(\"IX-FS1\"" in ln or "cobolGenRead(\"IX-FS1\"" in ln:
        print(f"  {i}: {ln[:260]}{'...' if len(ln)>260 else ''} (len={len(ln)})")

# 3. Inspeciona dd_xxxxp024.txt
p24 = Path("nist_ix101a_sandbox/dd_xxxxp024.txt")
print("\n=== 3. dd_xxxxp024.txt ===")
if p24.exists():
    rows = p24.read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"  Total de linhas: {len(rows)}")
    for idx, r in enumerate(rows[:3]):
        print(f"  Linha {idx+1} (len={len(r)}): {r!r}")
        print(f"    key[128:157] = {r[128:157]!r}")
else:
    print("  Nao existe.")

# 4. Inspeciona soma dos layouts de FILE-RECORD-INFO e IX-FS1R1-F-G-240
print("\n=== 4. SOMA DOS LAYOUTS ===")
for m in re.finditer(r"cobolUnpackFixed\(cobolPackFixed\(&[^,]+,\s*\[\]int\{([^}]+)\},\s*\[\]bool\{[^}]+\}\),\s*&[^,]+,\s*\[\]int\{([^}]+)\}", txt):
    w1 = [int(x) for x in m.group(1).split(",") if x.strip()]
    w2 = [int(x) for x in m.group(2).split(",") if x.strip()]
    print(f"  SRC: {len(w1)} campos, soma={sum(w1)} bytes | primeiros 6={w1[:6]}")
    print(f"  DST: {len(w2)} campos, soma={sum(w2)} bytes | primeiros 6={w2[:6]}")
