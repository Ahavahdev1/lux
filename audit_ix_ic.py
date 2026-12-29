import os
import re
import subprocess
from pathlib import Path

for label in ("ix101a", "ic101a"):
    print("\n" + "=" * 65)
    print(f"[*] EXECUTANDO & AUDITANDO: {label.upper()}")
    sdir = Path(f"nist_{label}_sandbox")
    go_file = sdir / f"{label}.go"
    txt = go_file.read_text(encoding="utf-8")

    # Descobre DDs de arquivos e CALLs externos
    opens = re.findall(r'cobolGenOpen\("([^"]+)",\s*"([^"]+)",\s*"([^"]+)"', txt)
    calls = sorted(set(re.findall(r'cobolCall\("([^"]+)"', txt)))
    unhandled = [ln.strip() for ln in txt.splitlines() if "// UNHANDLED:" in ln]
    print("  OPENs:", opens)
    print("  CALLs externos:", calls)
    print(f"  Linhas UNHANDLED: {len(unhandled)}")
    for u in unhandled[:8]:
        print("   ", u)

    env = os.environ.copy()
    rep_files = []
    for fname, dd, mode in opens:
        p = sdir / f"dd_{dd.lower()}.txt"
        if p.exists():
            p.unlink()
        env[f"COBOL_DD_{dd.upper()}"] = str(p.resolve())
        if mode == "OUTPUT":
            rep_files.append(p)

    exe = sdir / f"nist_{label}.exe"
    proc = subprocess.run([str(exe.resolve())], cwd=sdir, env=env, capture_output=True, text=True, timeout=15)
    print(f"  Exit code: {proc.returncode}")
    if proc.stdout.strip():
        print("  STDOUT:", proc.stdout.strip())
    if proc.stderr.strip():
        print("  STDERR:", proc.stderr.strip())

    for rp in rep_files:
        if rp.exists():
            print(f"\n  --- RELATORIO NIST ({rp.name}) ---")
            lines = rp.read_text(encoding="utf-8", errors="ignore").splitlines()
            for i, ln in enumerate(lines):
                if re.search(r"END OF TEST|TEST\(S\)|OF\s+\d+|FAIL|PASS|ERROR|DELETED|INSPECTION", ln):
                    print("   ", ln.strip())
        else:
            print(f"  [!] Relatorio {rp.name} nao foi criado.")
