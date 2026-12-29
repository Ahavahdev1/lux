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

runner = pkg / "runner_test_main.go"
last7 = [
    "TEST-BATCH-EOD.cob", "TEST-BATCH-EOM.cob", "TEST-DORMANT.cob",
    "TEST-FILEIO.cob", "TEST-INTEG-EOM.cob", "TEST-INTEG-FULL.cob",
    "TEST-LOANPMT.cob",
]
for sname in last7:
    info = motor._build_module_ast(base / "tests" / sname, shared_struct_names=shared, mod_prefix="Tst_")
    src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
    runner.write_text(src, encoding="utf-8")
    proc = subprocess.Popen(["go", "run", "."], cwd=str(pkg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore")
    out, _ = proc.communicate(timeout=8)
    print(f"=== {sname} ===")
    for l in out.splitlines():
        if "FAIL:" in l:
            print("  " + l.strip())
runner.unlink(missing_ok=True)
