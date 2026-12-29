import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

info = motor._build_module_ast(base / "tests/TEST-ACCTMGMT.cob", shared_struct_names=shared, mod_prefix="Tst_")
src_test = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"])
lines = src_test.splitlines()
print("=== runner lines 15-35 ===")
for i in range(14, min(35, len(lines))):
    print(f"{i+1:4d}: {lines[i]}")
