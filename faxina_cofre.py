# -*- coding: utf-8 -*-
import json
import shutil
from pathlib import Path

pasta = Path("scripts_gerados/solucoes_episodicas")
arq_indice = pasta / "indice_episodico.json"

shutil.copy2(arq_indice, pasta / "indice_episodico.json.bak")
indice = json.loads(arq_indice.read_text(encoding="utf-8"))

prompts_retestar = {
    "gerar identificador unico e medir tempo",
    "calcular desvio padrao de uma lista de numeros",
    "usar struct e re e datetime",
}

novo_indice = {}
removidos = 0

for k, meta in indice.items():
    arq_py = pasta / meta.get("arquivo", "")
    txt = arq_py.read_text(encoding="utf-8", errors="ignore") if arq_py.exists() else ""
    p_low = meta.get("prompt", "").strip().lower()

    if "[*] MEA ativou:" in txt or k in ("sol_0621", "sol_0634", "sol_0635") or p_low in prompts_retestar:
        removidos += 1
        continue
    novo_indice[k] = meta

arq_indice.write_text(json.dumps(novo_indice, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"✅ Faxina concluída! Removidos: {removidos} | Restantes no cofre: {len(novo_indice)}")