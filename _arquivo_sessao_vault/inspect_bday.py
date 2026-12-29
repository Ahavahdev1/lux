from pathlib import Path
d_src = Path("bankPoC/cobol-banking-system/src/DATEUTIL.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("=== DATEUTIL.cob (BDAY loop) ===")
for i, l in enumerate(d_src):
    if "WS-BDAY-REMAINING" in l:
        for j in range(max(0, i-2), min(len(d_src), i+15)):
            print(f"  {j+1:4d}: {d_src[j]}")
        break
