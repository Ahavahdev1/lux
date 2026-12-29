from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA

base = Path("bankPoC/cobol-banking-system")
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

# 1) Ver o IF exato gerado em Go para AR-011, GL-015, OF-001, WR-001
checks = [
    ("tests/TEST-ACHRECV.cob", "AR-011", "para_testAr011"),
    ("tests/TEST-GLPOST.cob", "GL-015", "para_testGl015"),
    ("tests/TEST-OFAC.cob", "OF-001", "para_testOf001"),
    ("tests/TEST-WIREXFR.cob", "WR-001", "para_testWr001"),
]
for tf, label, pname in checks:
    info = motor._build_module_ast(base / tf, shared_struct_names=shared, mod_prefix="Tst_")
    lines = info["func_src"].splitlines()
    print(f"=== {tf} ({label}) ===")
    for i, l in enumerate(lines):
        if pname in l and "func()" in l:
            for j in range(i, min(len(lines), i+35)):
                if "if " in lines[j] or "FAIL:" in lines[j]:
                    print(f"  {j+1:4d}: {lines[j]}")
            break

# 2) Onde saem E0028 (CIFMGMT), E0003 (EOMPROC0), E0004 (FILEIO0) e EXCEPTION Y (HOLDCALC0)
for sf, nd in [("CIFMGMT.cob", "E0028"), ("EOMPROC0.cob", "E0003"), ("FILEIO0.cob", "E0004"), ("HOLDCALC0.cob", '"Y"')]:
    ls = (base / "src" / sf).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== src/{sf} ({nd}) ===")
    shown = 0
    for i, l in enumerate(ls):
        if nd in l:
            print(f"  {i+1:4d}: {ls[max(0,i-1)]} || {l}")
            shown += 1
            if shown >= 3: break
