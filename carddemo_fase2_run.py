import os
import subprocess
import time
from pathlib import Path

ascii_dir = Path("bankPoC/carddemo/app/data/ASCII").resolve()
go_dir = Path("scripts_gerados/carddemo_fase1").resolve()
out_dir = Path("scripts_gerados/carddemo_fase2_out").resolve()
out_dir.mkdir(parents=True, exist_ok=True)

env = os.environ.copy()
env["COBOL_DD_ACCTFILE"] = str(ascii_dir / "acctdata.txt")
env["COBOL_DD_DALYTRAN"] = str(ascii_dir / "dailytran.txt")
env["COBOL_DD_XREFFILE"] = str(ascii_dir / "cardxref.txt")
env["COBOL_DD_TCATBALF"] = str(ascii_dir / "tcatbal.txt")
env["COBOL_DD_DISCGRP"]  = str(ascii_dir / "discgrp.txt")

env["COBOL_OUT_ACCTFILE"] = str(out_dir / "acctdata_updated.txt")
env["COBOL_OUT_TCATBALF"] = str(out_dir / "tcatbal_updated.txt")
env["COBOL_OUT_TRANFILE"] = str(out_dir / "transact_posted.txt")
env["COBOL_OUT_TRANSACT"] = str(out_dir / "transact_interest.txt")
env["COBOL_OUT_DALYREJS"] = str(out_dir / "dalyrejs.txt")
env["COBOL_OUT_OUTFILE"]  = str(out_dir / "cbact01c_outfile.txt")
env["COBOL_OUT_ARRYFILE"] = str(out_dir / "cbact01c_arryfile.txt")
env["COBOL_OUT_VBRCFILE"] = str(out_dir / "cbact01c_vbrcfile.txt")

print("\n" + "=" * 92)
print("CARDDEMO FASE 2 — EXECUCAO REAL EM GO SOBRE OS DADOS ASCII OFICIAIS DA AWS")
print("=" * 92)

for prog in ["cbact01c.go", "cbtrn02c.go", "cbact04c.go"]:
    fpath = go_dir / prog
    if not fpath.exists():
        print(f"[-] {prog} nao encontrado")
        continue
    t0 = time.perf_counter()
    proc = subprocess.Popen(["go", "run", str(fpath)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore", env=env)
    try:
        out, _ = proc.communicate(timeout=12)
        dt = time.perf_counter() - t0
        lines = [l for l in out.splitlines() if l.strip()]
        print(f"\n>>> {prog.upper()} (rc={proc.returncode} em {dt:.2f}s | {len(lines)} linhas de log):")
        for l in lines[:12]:
            print("   ", l)
        if len(lines) > 12:
            print("    ...")
            for l in lines[-6:]:
                print("   ", l)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        print(f"\n>>> {prog.upper()} TIMEOUT (>12s)")

print("\n=== ARQUIVOS GERADOS EM scripts_gerados/carddemo_fase2_out/ ===")
for f in sorted(out_dir.glob("*.txt")):
    n_l = len(f.read_text(encoding="utf-8", errors="ignore").splitlines())
    print(f"  {f.name:<26}: {n_l:4d} registros ({f.stat().st_size} bytes)")
