from pathlib import Path
src = Path("bankPoC/cobol-banking-system/src")
for f in sorted(src.glob("*.cob")):
    t = f.read_text(encoding="utf-8", errors="ignore")
    cnt = sum(t.upper().count(k) for k in ("READ ", "WRITE ", "REWRITE ", "OPEN "))
    if cnt:
        print(f"{f.name:<15}: {cnt} ops de arquivo")

fio = (src / "FILEIO0.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n--- FILEIO0.cob (linhas 1-90) ---")
print("\n".join(fio[:90]))
