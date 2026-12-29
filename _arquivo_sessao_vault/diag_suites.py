import re, subprocess, time
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA, RUNTIME_GO, to_go_ident
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
motor = CobolToGoMotorMEA(base / "copybooks")
pkg_dir = Path("scripts_gerados/vault_cbs_pkg")

shared_names = set()
dummy_sym = {}
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children:
            shared_names.add(it.go_name)

runner_go = pkg_dir / "runner_test_main.go"
for sname in ["TEST-ACCTMGMT.cob", "TEST-ACHRECV.cob", "TEST-AUDTLOG.cob", "TEST-BSAAML.cob", "TEST-CIFMGMT.cob", "TEST-CTRFIL.cob"]:
    s = base / "tests" / sname
    info = motor._build_module_ast(s, shared_struct_names=shared_names, mod_prefix="Tst_")
    src_test = _with_imports(
        "\n\n".join(info["structs"]) + "\n\n"
        + info["func_src"] + "\n\n"
        + f"func main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}"
    )
    runner_go.write_text(src_test, encoding="utf-8")
    r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=20)
    out = (r.stdout + r.stderr).splitlines()
    print(f"=== {sname} (rc={r.returncode}) ===")
    # Mostra linhas de FAIL, panic ou erro
    interessantes = [l for l in out if any(k in l for k in ("FAIL", "RESULTS", "panic:", "runtime error", "runner_test_main.go"))]
    print("\n".join(interessantes[:12]) if interessantes else "\n".join(out[-10:]))
runner_go.unlink(missing_ok=True)
