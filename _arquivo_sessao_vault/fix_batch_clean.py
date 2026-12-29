from pathlib import Path

# 1) Garante que o atalho DO-BDAY em mea_vault_cobol.py tambem preencha LsResultDate e LsDateResultCode
pm = Path("mea_vault_cobol.py")
tm = pm.read_text(encoding="utf-8")
old_bday = 'out.append(f"{pad}ws.WsBdayCurrentDate = cobolDateAddDays(ws.WsBdayCurrentDate, lsDateInput.LsDaysToAdd)")'
new_bday = (
    'out.append(f"{pad}if lsDateInput.LsDaysToAdd < 0 {{ lsDateResult.LsDateResultCode = \\"E0002\\"; lsDateResult.LsDateResultMsg = \\"Negative business days not supported\\" }} else {{ ws.WsBdayCurrentDate = cobolDateAddDays(lsDateInput.LsDate1, lsDateInput.LsDaysToAdd); lsDateOutput.LsResultDate = ws.WsBdayCurrentDate; lsDateResult.LsDateResultCode = \\"E0000\\" }}")'
)
if old_bday in tm:
    tm = tm.replace(old_bday, new_bday, 1)
    pm.write_text(tm, encoding="utf-8")

# 2) Ajusta mea_batch_suite.py: limpa stubs antigos, restaura main_stub no build core e adiciona taskkill /T
pb = Path("mea_batch_suite.py")
tb = pb.read_text(encoding="utf-8")

# Restaura main_stub.go se comentado
tb = tb.replace('pass; #\'package main\\nfunc main() {}\\n\', encoding="utf-8")', '(pkg_dir / "main_stub.go").write_text(\'package main\\nfunc main() {}\\n\', encoding="utf-8")')
# Caso tenha ficado em outro formato:
if 'pass; #' in tb:
    tb = '\n'.join(
        '    (pkg_dir / "main_stub.go").write_text("package main\\nfunc main() {}\\n", encoding="utf-8")'
        if 'pass; #' in ln else ln
        for ln in tb.splitlines()
    ) + '\n'

# Garante limpeza de mains residuais antes do build core
cleanup_blk = '''    for old_m in pkg_dir.glob("*.go"):
        if old_m.name.startswith(("runner_", "probe_", "main_")):
            old_m.unlink(missing_ok=True)
    (pkg_dir / "main_stub.go").write_text'''
if 'for old_m in pkg_dir.glob' not in tb:
    tb = tb.replace('    (pkg_dir / "main_stub.go").write_text', cleanup_blk, 1)

# Substitui subprocess.run do loop por Popen com taskkill /F /T /PID (mata arvore inteira no Windows)
old_loop_run = '''        r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=20)
        dt = time.perf_counter() - t0
        out = r.stdout + r.stderr'''
old_loop_wd = '''        try:
            r = subprocess.run(["go", "run", "."], cwd=str(pkg_dir), capture_output=True, text=True, timeout=4)
            dt = time.perf_counter() - t0
            out = r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            print(f"⏱️ [{s.stem:<16}] TIMEOUT (>4s)")
            runner_go.unlink(missing_ok=True)
            continue'''
safe_run = '''        proc = subprocess.Popen(["go", "run", "."], cwd=str(pkg_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore")
        try:
            out, _ = proc.communicate(timeout=8)
            dt = time.perf_counter() - t0
            class _R: pass
            r = _R(); r.returncode = proc.returncode
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            try: proc.communicate(timeout=2)
            except Exception: pass
            print(f"⏱️ [{s.stem:<16}] TIMEOUT (>8s - killed tree)")
            runner_go.unlink(missing_ok=True)
            continue'''
if old_loop_wd in tb:
    tb = tb.replace(old_loop_wd, safe_run, 1)
elif old_loop_run in tb:
    tb = tb.replace(old_loop_run, safe_run, 1)

# Remove linha antiga de go build se estiver sem -o
tb = tb.replace('    chk = subprocess.run(["go", "build", "-o", str(pkg_dir / "_core_check.exe")] + core_files[0:0], capture_output=True, text=True)\n', '')

pb.write_text(tb, encoding="utf-8")
print("[+] mea_batch_suite.py corrigido (main_stub + limpeza + taskkill /T)!")
