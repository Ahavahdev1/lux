import json
from pathlib import Path

d_lines = Path("bankPoC/cobol-banking-system/src/DATEUTIL.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("=== Niveis 88 em DATEUTIL.cob ===")
for i, l in enumerate(d_lines):
    if l.strip().startswith("88 "):
        print(f"  L{i+1:3d}: {d_lines[i-1].strip() if i>0 else ''}  ||  {l.strip()}")

print("\n=== Schema _mea_qrag_episodic_v3.json (1a entrada) ===")
q = json.loads(Path("_mea_qrag_episodic_v3.json").read_text(encoding="utf-8"))
if isinstance(q, list):
    print("type=list, len=", len(q), "sample=", json.dumps(q[0], ensure_ascii=False)[:400])
elif isinstance(q, dict):
    print("type=dict, keys=", list(q.keys()))
    ents = q.get("entries", [])
    if ents:
        print("sample=", json.dumps(ents[0], ensure_ascii=False)[:400])
