# -*- coding: utf-8 -*-
import os
import tempfile
from mea import QuantumFractalMemory

print("=" * 90)
print("MEA SOVEREIGN CHAT — MODO ESTRITO (Zero LLM / Extração Cirúrgica de Dados)")
print("=" * 90)
print("Instruções:")
print("1. O sistema vai carregar uma base simulada de documentos de missão crítica.")
print("2. Digite sua pergunta e veja a MEA extrair a resposta oficial instantaneamente.")
print("3. Digite 'sair' para encerrar.\n")

# Usamos um diretório temporário para o cofre desta sessão de chat
with tempfile.TemporaryDirectory() as tmpdir:
    vault_path = os.path.join(tmpdir, "vault_chat_estrito.json")
    memoria = QuantumFractalMemory(memory_file=vault_path, n_qubits=64)

    # Populando a base de conhecimento oficial da MEA (Simulando contratos, manuais e políticas)
    memoria.remember("prazo_obra", "O prazo limite para conclusão da obra é de 60 dias corridos, improrrogáveis.", "logistica")
    memoria.remember("taxa_adesao", "O valor da taxa de adesão é de R$ 250, pagos à vista no ato da assinatura.", "financeiro")
    memoria.remember("politica_reembolso", "O reembolso de despesas de viagem exige obrigatoriamente a apresentação de nota fiscal original.", "compliance")
    memoria.remember("dosagem_rx9", "A dosagem oficial do antídoto RX-9 é exatamente 5 mg por aplicação.", "medico")
    memoria.remember("sigilo_fenix", "Informações sobre o projeto Fênix são estritamente confidenciais e vedadas a terceiros.", "seguranca")

    print(f"[Sistema Carregado] {len(memoria.vault)} documentos oficiais indexados no cofre quântico.\n")
    print("-" * 90)

    while True:
        try:
            pergunta = input("\n[Usuário] > ").strip()
            if not pergunta:
                continue
            if pergunta.lower() in ("sair", "exit", "quit"):
                print("\nEncerrando o Chat do Modo Estrito. Até logo!")
                break

            # Executa o recall quântico de alta precisão (Modo Estrito: Top 1)
            evidencias = memoria.recall(pergunta, top_k=1)

            # Limiar de corte rigoroso para evitar "chutes" por ressonância baixa
            if not evidencias or evidencias[0]["quantum_resonance"] < 55.0:
                print("[MEA - Modo Estrito] 🛑 [ABSTENÇÃO ACIONADA]: Informação não constante na base auditada. Zero alucinação.")
                continue

            # Extração cirúrgica direta do cofre (Zero LLM / Zero Alucinação)
            melhor_match = evidencias[0]
            resposta_oficial = melhor_match["content"]
            ressonancia = melhor_match["quantum_resonance"]
            categoria = melhor_match["category"].upper()

            print(f"[MEA - Modo Estrito] [{categoria} | Ressonância: {ressonancia}%]:")
            print(f"👉 {resposta_oficial}")

        except KeyboardInterrupt:
            print("\nEncerrando...")
            break