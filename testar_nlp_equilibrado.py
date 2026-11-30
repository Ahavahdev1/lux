# -*- coding: utf-8 -*-
"""
TESTE DE LINGUAGEM NATURAL EQUILIBRADO - KERNEL MEA
Separa corretamente a via conceitual da via de engenharia de código.
"""
import sys
from pathlib import Path

import mea
from Chat_MEA_v6 import AssistenteMEASoberanoV6
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from mea import QuantumFractalMemory1M

def testar_nlp_equilibrado():
    print("=" * 80)
    print("⚖️ TESTE DE LINGUAGEM NATURAL (COM ALINHAMENTO DE VIAS)")
    print("=" * 80)
    
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    tradutor = mea.AgenteTradutorMEA()

    # Ensinamos a IA do chat sobre o contexto para zerar o OOD (Out of Distribution)
    ia.ensinar("crivo de eratostenes e um algoritmo para encontrar numeros primos")
    ia.ensinar("pathlib e o modulo do python para gerenciar caminhos e arquivos de forma orientada a objetos")

    testes = [
        ("conceitual", "Explique o crivo de eratostenes"),
        ("codigo_natural", "Crie um script usando pathlib para criar uma pasta e salvar um arquivo"),
        ("reparo", "def somar(a, b): return a * b\nassert somar(2, 2) == 4")
    ]

    for tipo, input_usuario in testes:
        print(f"\n[TESTE - {tipo.upper()}] Entrada: \"{input_usuario}\"")
        print("-" * 60)
        
        if tipo == "reparo":
            # Via de Reparo Cirúrgico
            print("⚙️ [Modo Reparo Ativado via AST v3]")
            res = chat.processar_reparo(input_usuario)
            print(f"Resultado: {res.get('tipo')} | Mensagem/Código:\n{res.get('codigo', res.get('texto'))}")
            
        elif tipo == "codigo_natural":
            # Via de Geração por Pipeline / Q-RAG
            print("⚙️ [Modo Síntese de Código via Linguagem Natural]")
            res = chat.processar_pedido(input_usuario)
            print(f"Resultado (Score: {res.get('score', 0):.1f}%):")
            print(res.get('codigo', res.get('texto')))
            
        else:
            # Via de Consulta Conceitual Pura
            print("⚙️ [Modo Consulta Conceitual Q-RAG]")
            res = chat.processar_pedido(input_usuario)
            print(f"Resultado (Score: {res.get('score', 0):.1f}%):")
            print(res.get('texto', res.get('codigo')))
            
        print("=" * 80)

if __name__ == "__main__":
    testar_nlp_equilibrado()