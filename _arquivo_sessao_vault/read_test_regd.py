from pathlib import Path

regd = Path("scripts_gerados/vault_cbs_go_v9/regdchk0.go").read_text(encoding="utf-8").splitlines()
print("=== regdchk0.go (223-250: WorkingStorage init) ===")
print("\n".join(f"{i+1:4d}: {regd[i]}" for i in range(222, min(252, len(regd)))))

tfile = [f for f in Path("bankPoC/cobol-banking-system/tests").glob("*.cob") if "REGD" in f.name.upper()][0]
tlines = tfile.read_text(encoding="utf-8", errors="ignore").splitlines()
print(f"\n=== {tfile.name} (linhas 75-{len(tlines)}) ===")
print("\n".join(tlines[74:]))
