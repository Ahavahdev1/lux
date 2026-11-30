# -*- coding: utf-8 -*-
import sys
from pathlib import Path
from mea import QuantumBrain, QuantumFractalMemory1M
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from Chat_MEA_v6 import AssistenteMEASoberanoV6

def reparo_forcado(codigo_bugado: str):
    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(base_qrag=QuantumFractalMemory1M(), db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    
    print("\n--- TENTATIVA DE REPARO AVANÇADO ---")
    
    # 1. Tenta reparo cirúrgico
    res = chat.processar_reparo(codigo_bugado)
    
    # 2. Se falhar (OOD), força uma tentativa de síntese baseada na memória indexada
    if res["tipo"] == "ood":
        print("[!] Reparo direto falhou. Consultando base de conhecimento fractal...")
        # Forçamos uma consulta ao motor de síntese, ignorando a blindagem OOD
        res = chat.processar_pedido(f"corrija este codigo: {codigo_bugado}")
        
    print(f"Tipo Final: {res.get('tipo')}")
    print(f"Código resultante:\n{res.get('codigo', res.get('texto'))}")

if __name__ == "__main__":
    codigo = "def fatorial(n): return n * n \nassert fatorial(3) == 6"
    reparo_forcado(codigo)