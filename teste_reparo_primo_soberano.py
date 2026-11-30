# -*- coding: utf-8 -*-
import sys
import time
from pathlib import Path

import mea
from Chat_MEA_v6 import AssistenteMEASoberanoV6
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from mea import QuantumFractalMemory1M

def testar_reparo_com_memoria():
    print(f"\n{'='*80}")
    print("TESTE DE AUTO-REPARO SOBERANO (COM CONHECIMENTO CERTIFICADO)")
    print(f"{'='*80}")
    
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    tradutor = mea.AgenteTradutorMEA()

    # Função com bug lógico proposital:
    # Retorna True para números pares (o erro clássico n % 2 == 0)
    codigo_bugado = """
def eh_primo(n):
    if n < 2:
        return False
    return n % 2 == 0  # BUG: Deveria verificar se não é divisível por 2

assert eh_primo(2) == True
assert eh_primo(3) == True
assert eh_primo(4) == False
assert eh_primo(7) == True
assert eh_primo(9) == False
"""
    print("[1] CÓDIGO SUBMETIDO COM BUG:")
    print(codigo_bugado.strip())

    # Tradução de intenção via Kernel MEA
    assinatura = tradutor.traduzir(codigo_bugado)
    print(f"\n[2] ASSINATURA DETECTADA PELO KERNEL:")
    print(f"    {assinatura[:70]}...")

    print("\n[3] EXECUTANDO AUTO-REPARO AST v3...")
    t0 = time.perf_counter()
    resultado = chat.processar_reparo(codigo_bugado)
    duracao_ms = (time.perf_counter() - t0) * 1000

    print(f"\n[4] RESULTADO ({duracao_ms:.2f} ms):")
    if resultado.get("tipo") == "reparo":
        print(f"Status: SUCESSO (Score: {resultado.get('score')}%)")
        print("\n--- DIFF APLICADO ---")
        print(resultado.get("diff"))
        print("\n--- CÓDIGO CORRIGIDO ---")
        print(resultado.get("codigo"))
    else:
        print(f"Status: {resultado.get('tipo')}")
        print(resultado.get("texto"))

    print(f"{'='*80}\n")

if __name__ == "__main__":
    testar_reparo_com_memoria()