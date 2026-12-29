import os
import subprocess
from pathlib import Path

# Setup de ambiente para o Go parar de reclamar de cache
env = os.environ.copy()
cache_dir = Path("scripts_gerados/go_cache").resolve()
cache_dir.mkdir(parents=True, exist_ok=True)

env["GOCACHE"] = str(cache_dir / "cache")
env["GOMODCACHE"] = str(cache_dir / "mod")

pkg_dir = Path("scripts_gerados/vault_cbs_pkg").resolve()

# Rodando apenas o PAUDBLOD para validar
print("[*] Executando PAUDBLOD com ambiente Go configurado...")
r = subprocess.run(["go", "run", "mod_paudblod.go", "runtime_cobol.go", "registry.go", "types_shared.go"], 
                   cwd=str(pkg_dir), env=env, capture_output=True, text=True)

if r.returncode == 0:
    print("✅ PAUDBLOD COMPILADO E EXECUTADO COM SUCESSO")
    print(r.stdout[:500])
else:
    print("❌ FALHA AO EXECUTAR:")
    print(r.stderr)
    print(r.stdout)
