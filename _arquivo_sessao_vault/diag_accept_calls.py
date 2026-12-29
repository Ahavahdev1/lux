from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA

base = Path("bankPoC/cobol-banking-system")
motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

# 1) Todos os ACCEPT em src/*.cob
print("=== ACCEPT em src/*.cob ===")
for f in sorted((base / "src").glob("*.cob")):
    for i, l in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines()):
        if l.strip().upper().startswith("ACCEPT "):
            print(f"  {f.name}:{i+1}: {l.strip()}")

# 2) EOMPROC0.cob linhas 98-112
eom = (base / "src/EOMPROC0.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("\n=== EOMPROC0.cob (98-112) ===")
for i in range(97, min(113, len(eom))):
    print(f"  {i+1:4d}: {eom[i]}")

# 3) IFs reais (= func()) em AR-011, GL-015, OF-001, WR-001
for tf, pname in [("tests/TEST-ACHRECV.cob", "para_testAr011 = func()"), ("tests/TEST-GLPOST.cob", "para_testGl015 = func()"), ("tests/TEST-OFAC.cob", "para_testOf001 = func()"), ("tests/TEST-WIREXFR.cob", "para_testWr001 = func()")]:
    info = motor._build_module_ast(base / tf, shared_struct_names=shared, mod_prefix="Tst_")
    lines = info["func_src"].splitlines()
    print(f"\n=== {tf} ({pname}) ===")
    for i, l in enumerate(lines):
        if pname in l:
            for j in range(i, min(len(lines), i+40)):
                if any(k in lines[j] for k in ("if ", "FAIL:", "cobolCall")) and "goback" not in lines[j]:
                    print(f"  {j+1:4d}: {lines[j].strip()}")
            break

# 4) Primeiras 10 chamadas ISAM em mod_fileio0.go
fio = Path("scripts_gerados/vault_cbs_pkg/mod_fileio0.go").read_text(encoding="utf-8").splitlines()
print("\n=== mod_fileio0.go (cobolIsamOp / FILEIO) ===")
cnt = 0
for i, l in enumerate(fio):
    if "cobolIsamOp" in l or "// FILEIO:" in l:
        print(f"  {i+1:4d}: {l.strip()}")
        cnt += 1
        if cnt >= 12: break
