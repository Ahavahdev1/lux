from pathlib import Path
from collections import Counter

base = Path("bankPoC/carddemo/app")
cbls = sorted(list(base.rglob("*.cbl")) + list(base.rglob("*.CBL")))
cpys = sorted(list(base.rglob("*.cpy")) + list(base.rglob("*.CPY")))
jcls = sorted(list(base.rglob("*.jcl")) + list(base.rglob("*.JCL")))

cats = Counter()
pure_batch = []
ims_progs = []
total_loc = 0

for f in cbls:
    txt = f.read_text(encoding="utf-8", errors="ignore")
    up = txt.upper()
    total_loc += len(txt.splitlines())
    has_cics = "EXEC CICS" in up
    has_sql = "EXEC SQL" in up
    has_dli = "CBLTDLI" in up
    has_mq = "MQOPEN" in up or "MQPUT" in up or "MQGET" in up
    has_comp3 = "COMP-3" in up
    has_odo = "DEPENDING ON" in up
    if has_cics: cats["CICS"] += 1
    if has_sql: cats["DB2/SQL"] += 1
    if has_dli: cats["IMS/DL-I"] += 1; ims_progs.append(f.name)
    if has_mq: cats["MQ"] += 1
    if has_comp3: cats["COMP-3"] += 1
    if has_odo: cats["OCCURS DEPENDING ON"] += 1
    if not (has_cics or has_sql or has_dli or has_mq):
        pure_batch.append((f.name, len(txt.splitlines())))

print(f"CardDemo Inventory: {len(cbls)} CBL | {len(cpys)} CPY | {len(jcls)} JCL | {total_loc:,} CBL LOC")
print("\nTecnologias presentes (qtd de programas):")
for k, v in cats.most_common():
    print(f"  {k:<22}: {v}")

print(f"\nProgramas Batch PUROS (Fase 1 imediata — {len(pure_batch)}):")
for name, loc in sorted(pure_batch):
    print(f"  {name:<18}: {loc:4d} LOC")

print(f"\nProgramas IMS/DL-I ({len(ims_progs)}): {sorted(ims_progs)}")
