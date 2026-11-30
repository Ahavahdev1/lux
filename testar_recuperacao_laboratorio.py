# -*- coding: utf-8 -*-
from pathlib import Path
from mea import QuantumFractalMemory1M
from mea_repair_engine import EpisodicQRAG

def inspecionar():
    eqrag = EpisodicQRAG(base_qrag=QuantumFractalMemory1M(), db_path=Path("_mea_qrag_episodic_v3.json"))
    
    print("=" * 80)
    print(f"Total de regras registradas: {len(eqrag.entries)}")
    
    # Busca por casos de teoria dos numeros
    hits = [e for e in eqrag.entries if any("primo" in str(r).lower() or "qubo" in str(r).lower() for r in e.get("rule_ids", []))]
    print(f"Regras relacionadas a Primos/QUBO: {len(hits)}")
    for h in hits:
        print(f" -> Regra ID: {h.get('rule_ids')} | Reward: {h.get('reward')} | Usos: {h.get('uses')}")
    print("=" * 80)

if __name__ == "__main__":
    inspecionar()