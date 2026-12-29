import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

# 1) FAIL do BATCH-EOM (o unico!)
runner = pkg / "runner_test_main.go"
info = motor._build_module_ast(base / "tests/TEST-BATCH-EOM.cob", shared_struct_names=shared, mod_prefix="Tst_")
src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
runner.write_text(src, encoding="utf-8")
out, _ = subprocess.Popen(["go", "run", "."], cwd=str(pkg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore").communicate(timeout=8)
runner.unlink(missing_ok=True)
print("=== TEST-BATCH-EOM FAIL ===")
for l in out.splitlines():
    if "FAIL:" in l: print("  " + l.strip())

# 2) Trechos COBOL de FI-002/FI-003 (FILEIO0), DR-016 (DORMANT), IE-F04 (INTEG-FULL) e DO-LATE (LOANPMT0)
for fn, nd in [
    ("src/FILEIO0.cob", "DO-WRITE"),
    ("src/FILEIO0.cob", "DO-READ"),
    ("tests/TEST-DORMANT.cob", "TEST-DR-016."),
    ("tests/TEST-INTEG-FULL.cob", "TEST-IE-F04."),
    ("src/LOANPMT0.cob", "DO-LATE."),
]:
    ls = (base / fn).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== {fn} ({nd}) ===")
    for i, l in enumerate(ls):
        if nd in l:
            for j in range(i, min(len(ls), i + 30)):
                print(f"  {j+1:4d}: {ls[j]}")
            break
