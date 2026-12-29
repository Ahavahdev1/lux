import os, re, subprocess, time
from pathlib import Path
import mea_vault_cobol

# 1. Check de regressao em NC101A
print("=== 1. REGRESSAO NC101A ===")
nc_cbl = Path("nist-ccvs85-modernization-benchmark/01_NUCLEUS_MATH/cobol/NC101A.cbl")
motor_nc = mea_vault_cobol.CobolToGoMotorMEA(copybooks_dir=nc_cbl.parent)
t0 = time.perf_counter()
_, nc_go = motor_nc.transpile_module(nc_cbl)
dt_nc = (time.perf_counter() - t0) * 1000
nc_dir = Path("nist_go_sandbox")
(nc_dir / "nc101a.go").write_text(nc_go, encoding="utf-8")
nc_rep = nc_dir / "nist_report.txt"
if nc_rep.exists(): nc_rep.unlink()
env_nc = os.environ.copy()
env_nc["COBOL_DD_XXXXX055"] = str(nc_rep.resolve())
subprocess.run(["go", "build", "-o", "nist_nc101a.exe", "."], cwd=nc_dir, check=True)
subprocess.run([str((nc_dir / "nist_nc101a.exe").resolve())], cwd=nc_dir, env=env_nc, check=True)
nc_txt = nc_rep.read_text(encoding="utf-8", errors="ignore")
print(f"  Transpilado em {dt_nc:.2f} ms")
for ln in nc_txt.splitlines():
    if re.search(r"END OF TEST|TESTS WERE|TEST\(S\)", ln):
        print(" ", ln.strip())

# 2. Auditoria fisica dos 500 registros de IX101A
print("\n=== 2. AUDITORIA FISICA IX101A (dd_xxxxp024.txt) ===")
p24 = Path("nist_ix101a_sandbox/dd_xxxxp024.txt")
if p24.exists():
    rows = p24.read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"  Total de registros gravados: {len(rows)}")
    print(f"  Registro 1   key[128:157]: {rows[0][128:157]!r}")
    print(f"  Registro 500 key[128:157]: {rows[-1][128:157]!r}")
    keys = {r[128:157] for r in rows}
    print(f"  Chaves unicas: {len(keys)}")

# 3. Cria e transpila IC102A.cbl (callee companheiro ausente no repo da CobolIQ)
print("\n=== 3. TRANSPILANDO IC102A.cbl (COMPANION CALLEE) ===")
ic2_path = Path("nist_ic101a_sandbox/IC102A.cbl")
ic2_src = """000100 IDENTIFICATION DIVISION.                                         IC1024.2
000200 PROGRAM-ID. IC102A.                                              IC1024.2
000300 ENVIRONMENT DIVISION.                                            IC1024.2
000400 DATA DIVISION.                                                   IC1024.2
000500 WORKING-STORAGE SECTION.                                         IC1024.2
000600 01  CALL-COUNT   PIC 99 VALUE 0.                                 IC1024.2
000700 LINKAGE SECTION.                                                 IC1024.2
000800 01  DN-LINK      PIC 9.                                          IC1024.2
000900 PROCEDURE DIVISION USING DN-LINK.                                IC1024.2
001000 MAIN-PARA.                                                       IC1024.2
001100     ADD 1 TO CALL-COUNT.                                         IC1024.2
001200     MOVE CALL-COUNT TO DN-LINK.                                  IC1024.2
001300     EXIT PROGRAM.                                                IC1024.2
"""
ic2_path.write_text(ic2_src, encoding="utf-8")
motor_ic2 = mea_vault_cobol.CobolToGoMotorMEA(copybooks_dir=ic2_path.parent)
_, ic2_go = motor_ic2.transpile_module(ic2_path)
Path("nist_ic101a_sandbox/ic102a_raw.go").write_text(ic2_go, encoding="utf-8")
# Mostra o trecho gerado apos o runtime
idx_exec = ic2_go.find("type Ic102aWorkingStorage")
if idx_exec == -1:
    idx_exec = ic2_go.find("func Executar_Ic102a")
print(ic2_go[max(0, idx_exec-40):])
