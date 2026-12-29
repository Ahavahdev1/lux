from pathlib import Path
f = Path("scripts_gerados/vault_cbs_go/loanpmt0.go")
if f.exists():
    lines = f.read_text(encoding="utf-8").splitlines()
    print(f"=== loanpmt0.go (v1): {len(lines)} linhas | Ultimas 20 linhas ===")
    print("\n".join(lines[-20:]))
