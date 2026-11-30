# -*- coding: utf-8 -*-
from pathlib import Path
from mea import QuantumFractalMemory1M
from mea_repair_engine import EpisodicQRAG

def auditor_avancado():
    eqrag = EpisodicQRAG(base_qrag=QuantumFractalMemory1M(), db_path=Path("_mea_qrag_episodic_v3.json"))
    
    print(f"\n--- Analisando o tipo de dado da Memória ---")
    # Vamos inspecionar uma entrada para entender a estrutura
    if hasattr(eqrag, 'entries') and eqrag.entries:
        # Pega a primeira entrada de exemplo
        exemplo = next(iter(eqrag.entries))
        print(f"Estrutura de uma entrada: {type(exemplo)} | Conteúdo: {exemplo}")
    
    print(f"\n--- Varredura de Sincronicidade ---")
    # Busca por termos que certamente estão nos seus arquivos de primos
    termos = ["primo", "fatorial", "math", "def"]
    for t in termos:
        hits = eqrag.recall(t, sintoma="diagnostico")
        print(f"Termo '{t}': Encontrados {len(hits)} elementos (Tipo: {type(hits)})")

if __name__ == "__main__":
    auditor_avancado()