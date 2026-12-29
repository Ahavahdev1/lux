import subprocess
from pathlib import Path

go_dir = Path("scripts_gerados/vault_cbs_go")
for draft in sorted(go_dir.glob("*.draft.go")):
    r = subprocess.run(["go", "run", str(draft)], capture_output=True, text=True)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith("#")]
    print(f"{draft.stem:<15} | " + " // ".join(lines[:2]))

print("\n--- DATEUTIL lines 305-360 ---")
d = (go_dir / "dateutil.draft.go").read_text(encoding="utf-8").splitlines()
for idx in range(304, min(360, len(d))):
    print(f"{idx+1:4d}: {d[idx]}")
