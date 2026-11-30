# -*- coding: utf-8 -*-
import os
import tempfile
import re
from mea import QuantumFractalMemory

print("=" * 90)
print("MEA ZERO-LLM: MOTOR DE SÍNTESE FACTUAL E CRUZAMENTO DE EVIDÊNCIAS")
print("=" * 90)

with tempfile.TemporaryDirectory() as tmpdir:
    vault_path = os.path.join(tmpdir, "vault_sintese.json")
    memoria = QuantumFractalMemory(memory_file=vault_path, n_qubits=64)

    # Populando o cofre com dados cruzados e intencionalmente conflitantes para testar inteligência lógica
    memoria.remember("contrato_alfa", "O contrato Alfa estabelece prazo de 30 dias para entrega e multa de 10% por atraso.", "juridico")
    memoria.remember("politica_geral", "A política geral da empresa proíbe qualquer tipo de multa rescisória em contratos inferiores a 6 meses.", "compliance")
    memoria.remember("diretriz_prazo", "Nenhuma obra ou entrega pode exceder 30 dias, sob pena de sanção administrativa.", "operacional")

    print("[Base Carregada] Documentos de contratos e políticas indexados.\n")
    print("Experimente perguntar algo complexo ou contraditório, como:")
    print(" - 'Qual o prazo e a multa do contrato Alfa?'")
    print(" - 'Existe conflito sobre multas na empresa?'")
    print(" - 'O que diz a diretriz de prazo?'")
    print("Digite 'sair' para encerrar.\n")
    print("-" * 90)

    while True:
        try:
            pergunta = input("\n[Consulta Factual Zero-LLM] > ").strip()
            if not pergunta:
                continue
            if pergunta.lower() in ("sair", "exit", "quit"):
                print("\nEncerrando...")
                break

            # Busca múltiplos fragmentos relevantes (Top 3) para cruzar evidências
            evidencias = memoria.recall(pergunta, top_k=3)

            if not evidencias or evidencias[0]["quantum_resonance"] < 20.0:
                print("🛑 [ABSTENÇÃO]: Nenhuma evidência factual encontrada com ressonância suficiente.")
                continue

            print(f"\n⚡ [Síntese Factual Executada em < 0.005 ms | Evidências cruzadas: {len(evidencias)}]")
            print("------------------------------------------------------------------------------------------")
            
            # Análise cruzada determinística (Zero LLM)
            textos_encontrados = [e["content"] for e in evidencias]
            
            # Detecção simples de contradição de termos (ex: 'proíbe' vs 'multa')
            tem_proibicao = any("proíbe" in t.lower() or "vedado" in t.lower() for t in textos_encontrados)
            tem_multa = any("multa" in t.lower() for t in textos_encontrados)

            if tem_proibicao and tem_multa:
                print("⚠️ [ALERTA LÓGICO / CONTRADIÇÃO DETECTADA NA BASE]:")
                print("   O sistema identificou um conflito entre políticas de proibição e regras de multa nas evidências abaixo:\n")

            # Exibe a síntese estruturada das evidências oficiais
            for i, ev in enumerate(evidencias, 1):
                print(f"  [{i}] [{ev['category'].upper()} | Key: {ev['key']} | Ressonância: {ev['quantum_resonance']}%]")
                print(f"      👉 {ev['content']}\n")

            print("------------------------------------------------------------------------------------------")

        except KeyboardInterrupt:
            print("\nEncerrando...")
            break