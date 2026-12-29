from pathlib import Path
src = Path("bankPoC/cobol-banking-system/src")
for fname, needle in [("EODPROC0.cob", "ACCT-INT-PAY-FREQ"), ("LOANPMT0.cob", "400")]:
    lines = (src / fname).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"=== {fname} ===")
    for i, l in enumerate(lines):
        if needle in l:
            print(f"  {i+1:4d}: {l}")
