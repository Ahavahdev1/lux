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
imperfect = [
    "TEST-ACHRECV.cob", "TEST-BATCH-EOD.cob", "TEST-BATCH-EOM.cob",
    "TEST-CIFMGMT.cob", "TEST-DATEUTIL.cob", "TEST-DORMANT.cob",
    "TEST-FILEIO.cob", "TEST-GLPOST.cob", "TEST-HOLDCALC.cob",
    "TEST-HOLDDATE.cob", "TEST-INTEG-EOD.cob", "TEST-INTEG-EOM.cob",
    "TEST-INTEG-FULL.cob", "TEST-LOANPMT.cob", "TEST-OFAC.cob",
    "TEST-WIREXFR.cob",
]
for sname in imperfect:
    info = motor._build_module_ast(base / "tests" / sname, shared_struct_names=shared, mod_prefix="Tst_")
    src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
    runner.write_text(src, encoding="utf-8")
    proc = subprocess.Popen(["go", "run", "."], cwd=str(pkg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore")
    try:
        out, _ = proc.communicate(timeout=6)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        out = "TIMEOUT"
    fails = [l.strip() for l in out.splitlines() if "FAIL:" in l]
    print(f"=== {sname} ({len(fails)} fails) ===")
    for fl in fails[:4]:
        print("  " + fl)
runner.unlink(missing_ok=True)
