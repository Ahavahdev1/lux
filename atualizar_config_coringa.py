# -*- coding: utf-8 -*-
import os
import json
from pathlib import Path
from mea.code_intel import load_vault_config, save_vault_config

BASE_DIR = Path(__file__).parent.resolve()
VAULT_DIR = Path(os.getenv("MEA_VAULT_DIR", "./meu_cofre_mea")).resolve()

last_vault = BASE_DIR / ".mea_last_vault"
if last_vault.exists():
    txt_v = last_vault.read_text(encoding="utf-8-sig").strip()
    if txt_v and Path(txt_v).exists():
        VAULT_DIR = Path(txt_v)

print(f"🔧 Atualizando padrões de exclusão no cofre: {VAULT_DIR}")

cfg = load_vault_config(VAULT_DIR)
patterns = cfg.get("ignore_patterns", [])

novos_coringas = [
    "upgrade_*.py",
    "*patch*.py",
    "*bateria*.py",
    "*estado*.py",
    "checar_*.py"
]

adicionados = 0
for c in novos_coringas:
    if c not in patterns:
        patterns.append(c)
        adicionados += 1

cfg["ignore_patterns"] = patterns
save_vault_config(VAULT_DIR, cfg)

unign = cfg.get("unignored_files", [])
cfg["unignored_files"] = [u for u in unign if "checar_estado_vivo" not in u]
save_vault_config(VAULT_DIR, cfg)

print(f"✔ {adicionados} novos padrões coringa adicionados com sucesso!")
print(f"Total de padrões ignorados agora: {len(patterns)}")