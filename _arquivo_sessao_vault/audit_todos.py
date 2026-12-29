from pathlib import Path
from collections import Counter
import subprocess

go_dir = Path("scripts_gerados/vault_cbs_go")

# 1) Erro completo do DATEUTIL
draft = go_dir / "dateutil.draft.go"
if draft.exists():
    r = subprocess.run(["go", "run", str(draft)], capture_output=True, text=True)
    print("=== ERRO DATEUTIL ===")
    print((r.stdout + r.stderr).strip()[:1500])

# 2) Contagem de TODOs restantes em todos os modulos
todos = Counter()
total_todos = 0
for f in sorted(go_dir.glob("*.go")):
    for ln in f.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("// TODO"):
            total_todos += 1
            verbo = s.replace("// TODO PERFORM:", "PERFORM_COMPLEX:").replace("// TODO:", "").strip().split()[0].upper()
            todos[verbo] += 1

print(f"\n=== TODOs RESTANTES NOS 25 MODULOS (Total: {total_todos}) ===")
for k, v in todos.most_common():
    print(f"  {k:<18}: {v}")
