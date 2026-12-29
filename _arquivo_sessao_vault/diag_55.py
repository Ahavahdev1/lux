import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")
motor = CobolToGoMotorMEA(base / "copybooks")

# 1) Onde WS-CURRENT-DATE e WS-DAYS-DIFF sao preenchidos
for fn, nd in [("CIFMGMT.cob", "WS-CURRENT-DATE"), ("DORMANT0.cob", "DATEUTIL"), ("HOLDCALC0.cob", "DATEUTIL"), ("EOMPROC0.cob", "CALL "), ("LOANPMT0.cob", "LATE")]:
    ls = (base / "src" / fn).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"=== src/{fn} ({nd}) ===")
    cnt = 0
    for i, l in enumerate(ls):
        if nd in l.upper():
            print(f"  {i+1:4d}: {l.strip()}")
            cnt += 1
            if cnt >= 5: break

# 2) FAILs exatos do FILEIO, LOANPMT, INTEG-FULL e INTEG-EOM
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

runner = pkg / "runner_test_main.go"
for sname in ["TEST-FILEIO.cob", "TEST-LOANPMT.cob", "TEST-INTEG-FULL.cob", "TEST-INTEG-EOM.cob"]:
    info = motor._build_module_ast(base / "tests" / sname, shared_struct_names=shared, mod_prefix="Tst_")
    src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
    runner.write_text(src, encoding="utf-8")
    proc = subprocess.Popen(["go", "run", "."], cwd=str(pkg), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore")
    out, _ = proc.communicate(timeout=8)
    print(f"\n=== {sname} FAILs ===")
    for l in out.splitlines():
        if "FAIL:" in l:
            print("  " + l.strip())
runner.unlink(missing_ok=True)
