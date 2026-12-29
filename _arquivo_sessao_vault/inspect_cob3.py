from pathlib import Path
src = Path("bankPoC/cobol-banking-system/src")
checks = [
    ("EODPROC0.cob", '"T"'),
    ("LOANPMT0.cob", "WS-LEAP-YEAR-REM-4"),
    ("SARFIL0.cob", "SAR-NARRATIVE"),
]
for fname, needle in checks:
    lines = (src / fname).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"=== {fname} ({needle}) ===")
    for i, l in enumerate(lines):
        if needle in l:
            for j in range(max(0, i-1), min(len(lines), i+4)):
                print(f"  {j+1:4d}: {lines[j]}")
            break
