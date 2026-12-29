import json
from pathlib import Path

print("=== 1. ENGRAMAS (solucoes_episodicas/) ===")
ep_dir = Path("scripts_gerados/solucoes_episodicas")
engramas = list(ep_dir.glob("engrama_*.json")) if ep_dir.exists() else []
langs = {}
origs = {}
for e in engramas:
    try:
        d = json.loads(e.read_text(encoding="utf-8"))
        lg = d.get("linguagem", "python")
        langs[lg] = langs.get(lg, 0) + 1
        og = d.get("origem", "?")[:35]
        origs[og] = origs.get(og, 0) + 1
    except Exception:
        pass
print(f"Total: {len(engramas)} | Por linguagem: {langs}")
for k, v in sorted(origs.items(), key=lambda x: -x[1])[:8]:
    print(f"  {v:3d}x {k}")

print("\n=== 2. EPISODIC QRAG (_mea_qrag_episodic_v3.json) ===")
qpath = Path("_mea_qrag_episodic_v3.json")
if qpath.exists():
    qdata = json.loads(qpath.read_text(encoding="utf-8"))
    entries = qdata if isinstance(qdata, list) else qdata.get("entries", [])
    go_cob = sum(1 for x in entries if any(k in str(x).lower() for k in ("cobol", "golang", "vault_cbs", "octal")))
    print(f"Total regras: {len(entries)} | Relacionadas a Go/COBOL: {go_cob}")
else:
    print("Arquivo nao encontrado.")

print("\n=== 3. WEBDOC (meu_cofre_mea/webDoc/) ===")
wdir = Path("meu_cofre_mea/webDoc")
wfiles = sorted(wdir.glob("*.txt")) if wdir.exists() else []
print(f"Total arquivos WebDoc: {len(wfiles)}")
for wf in wfiles:
    print(f"  - {wf.name} ({wf.stat().st_size} bytes)")

print("\n=== 4. ATALHOS ESPECIFICOS EM mea_vault_cobol.py ===")
mv = Path("mea_vault_cobol.py").read_text(encoding="utf-8").splitlines()
for i, ln in enumerate(mv, 1):
    if any(k in ln for k in ('"DATEUTIL"', '"EOMPROC0"', "canon_88", "known_88", "WsNextStmtDate", "DO-BDAY")):
        print(f"  L{i:4d}: {ln.strip()[:100]}")

print("\n=== 5. SCRIPTS TEMPORARIOS NA RAIZ ===")
temps = sorted(p.name for p in Path(".").glob("*.py") if p.name.startswith(("patch_", "fix_", "diag_", "inspect_", "check_", "trace_", "probe_", "run_one", "run_clean", "apply_", "read_test_", "scan_")))
print(f"Total temporarios: {len(temps)}")
print(" ", ", ".join(temps))
