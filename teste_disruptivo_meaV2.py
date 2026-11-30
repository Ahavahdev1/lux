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

def run_triade_test():
    print("=== TESTE DA TRÍADE DISRUPTIVA MEA v6 ===")
    print("Objetivo: Sintetizar -> Validar Erro -> Auto-Reparar\n")
    
    # Setup do motor
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    
    # 1. O BUG (Função propositalmente errada para disparar o reparo)
    codigo_bugado = """
def calcular_media(lista):
    return sum(lista) * len(lista)  # ERRO: Deveria ser divisao, nao multiplicacao

assert calcular_media([10, 20, 30]) == 20
"""
    print("[1] CÓDIGO INJETADO (COM ERRO LOGICO):")
    print(codigo_bugado)
    
    # 2. Execução da Sonda de Reparo
    # O processar_reparo detecta o 'assert' e dispara o motor de cura
    print("\n[2] DISPARANDO AUTO-REPARO (ENGINE v3)...")
    t0 = time.perf_counter()
    
    resultado = chat.processar_reparo(codigo_bugado)
    
    t1 = time.perf_counter()
    
    # 3. Auditoria de Cura
    if resultado["tipo"] == "reparo":
        print(f"[SUCESSO] Código curado em {(t1-t0)*1000:.2f} ms")
        print("\n--- DIFF DO REPARO ---")
        print(resultado["diff"])
        print("\n--- CÓDIGO FINAL (VALIDADO) ---")
        print(resultado["codigo"])
    else:
        print(f"[FALHA] O sistema não conseguiu curar: {resultado.get('texto')}")

if __name__ == "__main__":
    run_triade_test()