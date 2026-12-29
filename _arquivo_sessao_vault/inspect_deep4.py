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

# 1) Linha 131 do TEST-CIFMGMT
info = motor._build_module_ast(base / "tests/TEST-CIFMGMT.cob", shared_struct_names=shared, mod_prefix="Tst_")
src_cif = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{ {info['fn_name']}() }}")
lines_cif = src_cif.splitlines()
print("=== TEST-CIFMGMT Go (linhas 120-140) ===")
for i in range(119, min(140, len(lines_cif))):
    print(f"  {i+1:4d}: {lines_cif[i]}")

# 2) TEST-ACHRECV around WS-EXPECTED-AVAIL-BAL
ach_t = (base / "tests/TEST-ACHRECV.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n=== TEST-ACHRECV.cob (WS-EXPECTED-AVAIL-BAL) ===")
for i, l in enumerate(ach_t):
    if "WS-EXPECTED-AVAIL-BAL" in l:
        print(f"  {i+1:4d}: {l}")

# 3) CTRFIL0.cob E0002 + AUDTLOG0.cob TIMESTAMP
for fn, nd in [("CTRFIL0.cob", "E0002"), ("CTRFIL0.cob", "ACCEPT"), ("AUDTLOG0.cob", "TIMESTAMP"), ("AUDTLOG0.cob", "STRING")]:
    ls = (base / "src" / fn).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== {fn} ({nd}) ===")
    for i, l in enumerate(ls):
        if nd in l.upper():
            for j in range(max(0, i-1), min(len(ls), i+4)):
                print(f"  {j+1:4d}: {ls[j]}")
            break
