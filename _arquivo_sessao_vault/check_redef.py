from pathlib import Path

base = Path("bankPoC/cobol-banking-system")
for folder in ("copybooks", "src"):
    for f in sorted((base / folder).glob("*")):
        lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
        for i, l in enumerate(lines):
            if "REDEFINES" in l.upper():
                print(f"=== {folder}/{f.name}:{i+1} ===")
                for j in range(max(0, i-1), min(len(lines), i+6)):
                    print(f"  {j+1:4d}: {lines[j]}")
