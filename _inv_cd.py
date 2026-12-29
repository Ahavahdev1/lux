from pathlib import Path

base = Path("bankPoC/carddemo/app")
checks = [
    ("CBACT01C.cbl", "ACCTFILE-STATUS"),
    ("CBPAUP0C.cbl", "P-CHKP-FREQ"),
    ("CBSTM03A.CBL", "BUMP-TIOT"),
    ("CSUTLDTC.cbl", "LS-DATE"),
]
for fname, needle in checks:
    hits = [f for f in base.rglob("*") if f.is_file() and f.name.upper() == fname.upper()]
    if not hits:
        continue
    ls = hits[0].read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"=== {hits[0].name} ({needle}) ===")
    cnt = 0
    for i, l in enumerate(ls):
        if needle in l.upper():
            print(f"  L{i+1:4d}: {l[6:72] if len(l)>7 else l}")
            cnt += 1
            if cnt >= 6:
                break
