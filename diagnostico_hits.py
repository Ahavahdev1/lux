# -*- coding: utf-8 -*-
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc

print("⏳ Carregando Q-RAG e base de conhecimento...")
ia = HybridEdgeAI()
carregar_pydoc(ia, Path("meu_cofre_mea/pythonDoc"), max_arquivos=600)

perguntas = [
    "preciso gerar um identificador unico universal aleatorio e medir o tempo em segundos",
    "calcular a dispersao de leituras com desvio padrao e media numerica de sensores",
]

print("\n" + "=" * 90)
print("INSPEÇÃO DOS HITS BRUTOS (SEM FILTRO DE CORTE)")
print("=" * 90)

for p in perguntas:
    print(f"\n❓ Pergunta: \"{p}\"")
    hits = ia.qrag.recall(p, top_k=5)
    if not hits:
        print("   [!] Nenhum hit retornado.")
        continue
    for i, h in enumerate(hits, 1):
        score = h.get("quantum_resonance", 0.0)
        chave = h.get("key", "")
        print(f"   #{i} [Score: {score:5.1f}%] -> {chave}")

print("\n" + "=" * 90)