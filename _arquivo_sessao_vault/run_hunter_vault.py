# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path

# Garante acesso ao Kernel MEA Federado
sys.path.insert(0, str(Path(".").resolve()))
import mea
from mea.reliability import execute_hunter_loop, run_test_suite

print("=" * 80)
print(f"🌀 MEA KERNEL v{mea.__version__} — HUNTER-LOOP ATIVADO NO VAULT-CBS")
print("=" * 80)

pkg_dir = Path("scripts_gerados/vault_cbs_pkg").resolve()
os.chdir(pkg_dir)

# Testa o oráculo nativo sobre o DATEUTIL
test_cmd = "go run ."
print(f"[*] Alvo: {pkg_dir}")
print(f"[*] Oráculo de Teste: {test_cmd}")

# Roda com a chave soberana do Gate
master_key = os.environ.get("SOVEREIGN_KEY", "MEA_SOVEREIGN_QUANTUM_KEY_2026")

# Dispara o Hunter-Loop para auto-reparo e imunização
execute_hunter_loop(
    target_filepath=str(pkg_dir / "mod_dateutil.go"),
    test_cmd=test_cmd,
    master_key=master_key,
    instrucao_dev="Corrigir condicao de parada do laço BDAY e desvios de feriado/fim de semana"
)
