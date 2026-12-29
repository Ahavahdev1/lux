from pathlib import Path
from collections import Counter

base = Path("bankPoC/cobol-banking-system")
cobs = sorted((base / "src").glob("*.cob"))
copies = sorted((base / "copybooks").glob("*"))

print(f"Modules: {len(cobs)} | Copybooks: {len(copies)}")
print("Copybooks:", [c.name for c in copies])

verbs = Counter()
keywords = ["COPY ", "CALL ", "EVALUATE ", "PERFORM ", "COMPUTE ", "MOVE ", "ADD ", "SUBTRACT ",
            "MULTIPLY ", "DIVIDE ", "IF ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ",
            "OPEN ", "CLOSE ", "REDEFINES ", "OCCURS ", "ON SIZE ERROR", "FUNCTION ", "STRING ", "UNSTRING "]

for c in cobs:
    txt = c.read_text(encoding="utf-8", errors="ignore").upper()
    for kw in keywords:
        n = txt.count(kw)
        if n:
            verbs[kw.strip()] += n

print("\nConstruct frequency across all 25 .cob:")
for k, v in verbs.most_common():
    print(f"  {k:<15}: {v}")

regd = base / "src" / "REGDCHK0.cob"
if regd.exists():
    print("\n--- SAMPLE MODULE: REGDCHK0.cob ---")
    print(regd.read_text(encoding="utf-8", errors="ignore"))

if copies:
    print(f"\n--- SAMPLE COPYBOOK: {copies[0].name} ---")
    print(copies[0].read_text(encoding="utf-8", errors="ignore"))
