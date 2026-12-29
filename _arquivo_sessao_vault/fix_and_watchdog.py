from pathlib import Path
import re, subprocess, time

pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
base = Path("bankPoC/cobol-banking-system")

# 1) Cura direta no mod_dateutil.go (elimina o loop infinito de fim de semana/feriado)
d_path = pkg_dir / "mod_dateutil.go"
if d_path.exists():
    d_txt = d_path.read_text(encoding="utf-8")
    # if !(true) && !(true) -> condicao real: se nao for domingo(0) nem sabado(6)
    d_txt = d_txt.replace("if !(true) && !(true) {", "if !(ws.WsDow == 0 || ws.WsDow == 6) {")
    d_path.write_text(d_txt, encoding="utf-8")
    print("[+] mod_dateutil.go: Loop corrigido (fim de semana mapeado)!")

# 2) Atualiza mea_batch_suite.py com TIMEOUT SEGURO DE 4s por suite (NUNCA MAIS TRAVA)
p_suite = Path("mea_batch_suite.py")
s_txt = p_suite.read_text(encoding="utf-8")

old_run_block = '''        r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=20)
        dt = time.perf_counter() - t0
        out = r.stdout + r.stderr'''

new_run_block = '''        try:
            r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=4)
            dt = time.perf_counter() - t0
            out = r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            print(f"⏱️ [{s.stem:<16}] TIMEOUT (>4s)")
            runner_go.unlink(missing_ok=True)
            continue'''

if old_run_block in s_txt:
    s_txt = s_txt.replace(old_run_block, new_run_block, 1)
    p_suite.write_text(s_txt, encoding="utf-8")
    print("[+] mea_batch_suite.py: Watchdog de 4s ativado!")

# 3) Diagnostico rápido do ACHRECV: ver o que retorna no primeiro teste
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

info = motor._build_module_ast(base / "tests/TEST-ACHRECV.cob", shared_struct_names=shared, mod_prefix="Tst_")
src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
runner = pkg_dir / "runner_test_main.go"
runner.write_text(src, encoding="utf-8")
r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=4)
runner.unlink(missing_ok=True)

print("\n--- TEST-ACHRECV primeiras 8 linhas da execucao ---")
for l in (r.stdout + r.stderr).splitlines()[:8]:
    print(l)
