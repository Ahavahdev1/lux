# -*- coding: utf-8 -*-
import sys
import time
from pathlib import Path

# Adiciona o diretório ao path
sys.path.append(str(Path.cwd()))

from mea import QuantumBrain, QuantumFractalMemory1M
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from Chat_MEA_v6 import AssistenteMEASoberanoV6

def run_disruptive_test():
    print("=== TESTE DISRUPTIVO MEA V6 (INTEGRADO) ===")
    
    # 1. Setup do Ambiente (Iguais ao seu main() no Chat_MEA_v6.py)
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64) # Mock ou carga real
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    
    # 2. Instanciando o Assistente Oficial
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    
    pedido = "Crie uma função que leia um arquivo CSV, calcule a média da coluna 'valor' e retorne um JSON"
    
    print(f"\n[PEDIDO]: {pedido}")
    t0 = time.perf_counter()
    
    # 3. Processamento via motor v6 oficial
    # O método 'processar_pedido' é o gateway principal da v6
    resultado = chat.processar_pedido(pedido)
    
    t1 = time.perf_counter()
    
    print(f"\n[TIPO]: {resultado.get('tipo')}")
    print(f"[LATÊNCIA]: {(t1-t0)*1000:.4f} ms")
    
    if resultado.get("tipo") == "codigo":
        print("\n--- CÓDIGO GERADO (VALIDADO POR SANDBOX) ---")
        print(resultado['codigo'])
    else:
        print(f"\n[SAÍDA]: {resultado.get('texto')}")

if __name__ == "__main__":
    run_disruptive_test()