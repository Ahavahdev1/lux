from pathlib import Path
import os, subprocess

# 1. Injeta debug no ix101a.go e executa
p = Path("nist_ix101a_sandbox/ix101a.go")
txt = p.read_text(encoding="utf-8")
old = 'if strings.TrimRight(ws.TestResults.POrF, " ") == strings.TrimRight("FAIL*", " ") {'
if old in txt and "DEBUG IX FAIL" not in txt:
    new = old + '\n            fmt.Println("DEBUG IX FAIL ->", ws.AnsiReference, ws.TestResults.ParName, "REMARK:", ws.TestResults.ReMark, "COMP:", ws.TestComputed, "CORR:", ws.TestCorrect)'
    p.write_text(txt.replace(old, new, 1), encoding="utf-8")

env = os.environ.copy()
env["COBOL_DD_XXXXX055"] = str(Path("nist_ix101a_sandbox/dd_xxxxx055.txt").resolve())
env["COBOL_DD_XXXXP024"] = str(Path("nist_ix101a_sandbox/dd_xxxxp024.txt").resolve())
env["COBOL_DD_XXXXX062"] = str(Path("nist_ix101a_sandbox/dd_xxxxx062.txt").resolve())
proc = subprocess.run(["go", "run", "."], cwd="nist_ix101a_sandbox", env=env, capture_output=True, text=True)
print("--- IX101A DEBUG OUTPUT ---")
print(proc.stdout)
if proc.stderr: print("STDERR:", proc.stderr)

# 2. Mostra as secoes principais de IX101A.cbl (linhas 430..535)
print("--- IX101A.cbl (430..535) ---")
ix_lines = Path("nist-ccvs85-modernization-benchmark/02_INDEXED_VSAM/cobol/IX101A.cbl").read_text(encoding="latin-1", errors="ignore").splitlines()
for i in range(429, min(535, len(ix_lines))):
    print(f"{i+1}: {ix_lines[i]}")

# 3. Mostra os 5 testes de IC101A.cbl (linhas 305..375)
print("\n--- IC101A.cbl (305..375) ---")
ic_lines = Path("nist-ccvs85-modernization-benchmark/03_INTER_PROGRAM/cobol/IC101A.cbl").read_text(encoding="latin-1", errors="ignore").splitlines()
for i in range(304, min(375, len(ic_lines))):
    print(f"{i+1}: {ic_lines[i]}")
