import re, subprocess, time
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

# 1) Diagnostico rápido do TEST-ACHRECV: por que 0/38?
print("=== DIAGNOSTICO ACHRECV ===")
info_ach = motor._build_module_ast(base / "tests/TEST-ACHRECV.cob", shared_struct_names=shared, mod_prefix="Tst_")
src_ach = _with_imports("\n\n".join(info_ach["structs"]) + "\n\n" + info_ach["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info_ach['fn_name']}()\n}}")
runner = pkg_dir / "runner_test_main.go"
runner.write_text(src_ach, encoding="utf-8")
r_ach = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=10)
runner.unlink(missing_ok=True)
for l in (r_ach.stdout + r_ach.stderr).splitlines()[:10]:
    print(l)

# 2) Executa testes 10 a 16 com timeout individual de 6s
print("\n=== SUITES 10 A 16 (COM TIMEOUT SEGURO DE 6s) ===")
targets = ["TEST-DATEUTIL.cob", "TEST-DISPMGT.cob", "TEST-DORMANT.cob", "TEST-FEECALC.cob", "TEST-FILEIO.cob", "TEST-GLPOST.cob"]
for sname in targets:
    s = base / "tests" / sname
    t0 = time.perf_counter()
    info = motor._build_module_ast(s, shared_struct_names=shared, mod_prefix="Tst_")
    src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
    runner.write_text(src, encoding="utf-8")
    try:
        r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=6)
        dt = time.perf_counter() - t0
        out = r.stdout + r.stderr
        m = re.search(r"RESULTS:\s*(\d+)\s*/\s*(\d+)\s*PASSED", out)
        if m:
            print(f"[{s.stem:<15}] {m.group(1):>3}/{m.group(2):<3} PASSED ({dt:.2f}s)")
        else:
            print(f"[{s.stem:<15}] EXECUTADO ({dt:.2f}s) | {out.strip().splitlines()[-1] if out.strip() else 'OK'}")
    except subprocess.TimeoutExpired:
        print(f"[{s.stem:<15}] ⏱️ TIMEOUT (>6s - loop infinito)")
    finally:
        runner.unlink(missing_ok=True)
