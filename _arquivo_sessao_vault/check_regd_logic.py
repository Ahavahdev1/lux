from pathlib import Path

regd = Path("scripts_gerados/vault_cbs_go_v9/regdchk0.go").read_text(encoding="utf-8").splitlines()
print("=== regdchk0.go (53-78) ===")
print("\n".join(f"{i+1:4d}: {regd[i]}" for i in range(52, min(78, len(regd)))))
print("\n=== regdchk0.go (222-end) ===")
print("\n".join(f"{i+1:4d}: {regd[i]}" for i in range(222, len(regd))))

tdir = Path("bankPoC/cobol-banking-system/tests")
regd_tests = [f for f in tdir.glob("*.cob") if "REGD" in f.name.upper()]
if regd_tests:
    print(f"\n=== {regd_tests[0].name} (primeiras 80 linhas) ===")
    tlines = regd_tests[0].read_text(encoding="utf-8", errors="ignore").splitlines()
    print("\n".join(tlines[:80]))
