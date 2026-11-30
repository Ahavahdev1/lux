# -*- coding: utf-8 -*-
import json
from pathlib import Path

def inspecionar():
    vault = Path("_mea_qrag_episodic_v3.json")
    distilled = Path("_mea_distilled_patterns.json")
    
    if not vault.exists() or not distilled.exists():
        print("Arquivos de engramas não encontrados.")
        return

    episodios = json.loads(vault.read_text(encoding="utf-8"))
    padroes = json.loads(distilled.read_text(encoding="utf-8"))
    
    # Mapeia RID para o template destilado
    mapa_padroes = {p['rid']: p for p in padroes}
    
    print(f"{'RID':<12} | {'Usos':<6} | {'Recompensa':<10} | {'Lógica Extraída'}")
    print("-" * 90)
    
    for ep in episodios:
        rid = ep['rule_ids'][0] # Pega o RID principal
        padrao = mapa_padroes.get(rid)
        if padrao:
            logica = f"{padrao['exemplo_antes']} -> {padrao['exemplo_depois']}"
            print(f"{rid:<12} | {ep.get('uses', 0):<6} | {ep.get('reward', 0):<10} | {logica}")
        else:
            print(f"{rid:<12} | {ep.get('uses', 0):<6} | {ep.get('reward', 0):<10} | (Template não encontrado)")

if __name__ == "__main__":
    inspecionar()