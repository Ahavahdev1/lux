from pathlib import Path
import re
from collections import Counter

tdir = Path("bankPoC/cobol-banking-system/tests")
suites = sorted(tdir.glob("TEST-*.cob"))
calls = Counter()
has_pass_cnt = 0
for s in suites:
    txt = s.read_text(encoding="utf-8", errors="ignore")
    if "WS-PASS-COUNT" in txt:
        has_pass_cnt += 1
    for m in re.findall(r'CALL\s+["\']([A-Za-z0-9_-]+)["\']', txt, re.I):
        calls[m.upper()] += 1

print(f"Total suites: {len(suites)} | Com WS-PASS-COUNT: {has_pass_cnt}")
print("Modulos chamados via CALL nas suites:")
for k, v in calls.most_common():
    print(f"  {k:<12}: {v} chamadas")
