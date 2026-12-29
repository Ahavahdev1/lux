from pathlib import Path

pkg = Path("scripts_gerados/vault_cbs_pkg")
base = Path("bankPoC/cobol-banking-system")

# 1) CALLs e WsNextStmtDate em mod_eomproc0.go
eom = (pkg / "mod_eomproc0.go").read_text(encoding="utf-8").splitlines()
print("=== mod_eomproc0.go (CALL / WsNextStmtDate / WsAcctsErrors) ===")
for i, l in enumerate(eom):
    if any(k in l for k in ("cobolCall(", "WsNextStmtDate", "WsAcctsErrors", "WsStmt")):
        print(f"  {i+1:4d}: {l.strip()}")

# 2) CALLs em mod_eodproc0.go
eod = (pkg / "mod_eodproc0.go").read_text(encoding="utf-8").splitlines()
print("\n=== mod_eodproc0.go (CALL / WsAcctsErrors) ===")
for i, l in enumerate(eod):
    if any(k in l for k in ("cobolCall(", "WsAcctsErrors")):
        print(f"  {i+1:4d}: {l.strip()}")

# 3) para_doRead e para_doWrite (ACCT) em mod_fileio0.go
fio = (pkg / "mod_fileio0.go").read_text(encoding="utf-8").splitlines()
print("\n=== mod_fileio0.go (doWrite/doRead ACCT) ===")
for i, l in enumerate(fio):
    if "cobolIsamOp" in l and '"ACCT"' in l:
        for j in range(max(0, i-2), min(len(fio), i+3)):
            print(f"  {j+1:4d}: {fio[j]}")
        print("  ---")

# 4) DR-016, IE-F04 e LP-027 no COBOL original
for fn, nd in [("tests/TEST-DORMANT.cob", "DR-016"), ("tests/TEST-INTEG-FULL.cob", "IE-F04"), ("src/LOANPMT0.cob", "WS-LATE-FEE-AMT")]:
    ls = (base / fn).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== {fn} ({nd}) ===")
    for i, l in enumerate(ls):
        if nd in l:
            for j in range(i, min(len(ls), i+10)):
                print(f"  {j+1:4d}: {ls[j]}")
            break
