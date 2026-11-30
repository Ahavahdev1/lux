# -*- coding: utf-8 -*-
import os
import glob
import tempfile
from mea import QuantumFractalMemory

print("=" * 90)
print("MEA CODE & DOC SEARCH — BUSCA DETERMINÍSTICA EM CÓDIGOS E ARQUIVOS (ZERO LLM)")
print("=" * 90)

# Inicializa o cofre em memória RAM estritamente local (Zero Retention)
memoria = QuantumFractalMemory(memory_file=None, n_qubits=64)

print("[Índice] Lendo e indexando os arquivos do projeto...")

# Varre os arquivos python da pasta mea/ e da raiz
arquivos_indexados = 0
for caminho in glob.glob("**/*.py", recursive=True):
    if "venv" in caminho or "__pycache__" in caminho or caminho.startswith("test_"):
        continue
    try:
        with open(caminho, "r", encoding="utf-8", errors="ignore") as f:
            conteudo = f.read()
            # Indexa o arquivo inteiro ou fragmentado por blocos/funções
            memoria.remember(key=caminho, content=conteudo, category="codigo_fonte")
            arquivos_indexados += 1
    except Exception:
        pass

print(f"[Sucesso] {arquivos_indexados} arquivos de código-fonte indexados no cofre quântico.")
print("-" * 90)
print("Digite o que você procura no código (ex: 'QuantumFractalMemory', 'auditar_resposta', 'recall', 'lock')")
print("Digite 'sair' para encerrar.\n")

while True:
    try:
        pergunta = input("\n[Buscar Código] > ").strip()
        if not pergunta:
            continue
        if pergunta.lower() in ("sair", "exit", "quit"):
            print("\nEncerrando a busca de código. Até logo!")
            break

        # Executa o recall quântico focado no código-fonte (Top 2 trechos mais relevantes)
        evidencias = memoria.recall(pergunta, top_k=2)

        if not evidencias or evidencias[0]["quantum_resonance"] < 10.0:
            print("🛑 [Nenhum trecho de código encontrado com essa ressonância].")
            continue

        for i, ev in enumerate(evidencias, 1):
            print(f"\n--- [Resultado {i}] Arquivo: {ev['key']} (Ressonância: {ev['quantum_resonance']}%) ---")
            # Mostra uma prévia limpa do código encontrado
            linhas = ev['content'].splitlines()
            # Exibe as primeiras 15 linhas do arquivo ou trecho relevante encontrado
            previa = "\n".join(linhas[:25])
            print(previa)
            if len(linhas) > 25:
                print(f"\n... [+ {len(linhas) - 25} linhas neste arquivo] ...")

    except KeyboardInterrupt:
        print("\nEncerrando...")
        break