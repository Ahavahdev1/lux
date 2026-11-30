# -*- coding: utf-8 -*-
"""
TESTE DE LINGUAGEM NATURAL MEA v14.5.1
Simula o processamento de texto livre (Via Conceitual + Via de Intenção)
"""
import sys
from pathlib import Path

import mea
from Chat_MEA_v6 import AssistenteMEASoberanoV6
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from mea import QuantumFractalMemory1M

def testar_nlp_mea():
    print("=" * 80)
    print("🧪 BATERIA DE TESTES DE LINGUAGEM NATURAL - KERNEL MEA")
    print("=" * 80)
    
    # Inicializa os motores
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    tradutor = mea.AgenteTradutorMEA()

    # Casos de teste em linguagem natural coloquial
    frases_teste = [
        "Como funciona o crivo de eratostenes para achar primos?", # Pergunta conceitual / busca no cofre
        "Quero corrigir meu fatorial que está multiplicando errado", # Intenção de código / tradutor
        "Me dê um exemplo de script usando pathlib para gerenciar arquivos" # Pedido de pipeline
    ]

    for i, frase in enumerate(frases_teste, 1):
        print(f"\n[CASO {i}] Usuário digitou: \"{frase}\"")
        print("-" * 60)
        
        # 1. Testa a Tradução de Intenção (Agente Tradutor)
        assinatura = tradutor.traduzir(frase)
        if assinatura != frase:
            print(f"🧠 [Kernel Tradutor]: Detectou intenção estrutural -> `{assinatura}`")
        else:
            print("🧠 [Kernel Tradutor]: Classificado como consulta conceitual/livre.")

        # 2. Processa pelo Assistente v6 (Motor de Resposta)
        resposta = chat.processar_pedido(frase)
        
        print(f"🤖 [Resposta MEA - Tipo: {resposta.get('tipo')} | Score: {resposta.get('score', 0):.1f}%]:")
        
        if resposta.get("tipo") == "codigo":
            print(resposta.get("codigo")[:300] + "\n... [código truncado para exibição] ...")
        else:
            print(resposta.get("texto", "Sem texto de resposta."))
        print("=" * 80)

if __name__ == "__main__":
    testar_nlp_mea()