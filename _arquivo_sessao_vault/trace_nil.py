import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
motor = CobolToGoMotorMEA(base / "copybooks")
pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

info = motor._build_module_ast(base / "tests/TEST-CIFMGMT.cob", shared_struct_names=shared, mod_prefix="Tst_")
src_test = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
(pkg_dir / "runner_test_main.go").write_text(src_test, encoding="utf-8")
r = subprocess.run(["go", "run", "-gcflags=all=-N -l", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=20)
print((r.stdout + r.stderr)[:1500])
(pkg_dir / "runner_test_main.go").unlink(missing_ok=True)
