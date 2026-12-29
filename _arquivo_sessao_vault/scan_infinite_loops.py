from pathlib import Path
import re

pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
print("=== VARREDURA DE LAÇOS 'for' EM scripts_gerados/vault_cbs_pkg ===")

suspects = []
for f in sorted(pkg_dir.glob("*.go")):
    if f.name.startswith("runner_"):
        continue
    lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
    for idx, line in enumerate(lines):
        if re.search(r"^\s*for\b", line):
            # Procura condições suspeitas
            is_suspect = any(k in line for k in ["!(true)", "true", "!true", "!(false)", "len("])
            # Verifica as próximas 8 linhas para ver se há decremento/incremento
            block = lines[idx:min(len(lines), idx + 12)]
            suspects.append((f.name, idx + 1, line.strip(), "\n".join(f"    {l}" for l in block)))

print(f"Total de loops 'for' encontrados: {len(suspects)}\n")
for fname, lnum, head, blk in suspects[:15]:
    print(f"[{fname}:{lnum}] {head}")
    if any(k in head for k in ["!(true)", "true", "!true"]):
        print("  ⚠️ ALERTA DE LOOP SUSPEITO:")
        print(blk)
        print("-" * 50)
