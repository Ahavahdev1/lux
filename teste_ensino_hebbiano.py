# -*- coding: utf-8 -*-
"""
==============================================================================
PROVA DE PLASTICIDADE: ENSINANDO CONCEITOS EM PORTUGUÊS À MEA
Mostra o salto de ressonância do Desafio 4 após o ensino via ia.ensinar()
==============================================================================
"""

import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc
from teste_descoberta_autonoma import extrair_modulo_da_chave


def buscar_modulos(ia: HybridEdgeAI, prompt: str):
    hits = ia.qrag.recall(prompt, top_k=25)
    modulos = {}
    for h in hits:
        score = h.get("quantum_resonance", 0)
        chave = h.get("key", "")
        mod = extrair_modulo_da_chave(chave)
        if mod and mod not in modulos:
            modulos[mod] = score
    return modulos


def main():
    print("=" * 90)
    print("🧠 TESTE DE ENSINO HEBBIANO — PREENCHENDO O GAP SEMÂNTICO (PORTUGUÊS ➔ PYTHON)")
    print("=" * 90)
    print("⏳ Carregando motor cognitivo e documentação oficial...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    pergunta = "sortear tokens aleatorios seguros para senhas e codificar para transmissao de texto"

    print("\n" + "-" * 90)
    print(f"🗣️  Pergunta do Desafio 4: \"{pergunta}\"")
    print("-" * 90)

    # 1. TESTE ANTES DE ENSINAR
    print("\n[FASE 1] BUSCA ANTES DO ENSINO (Mente virgem para essa expressão):")
    t0 = time.perf_counter()
    modulos_antes = buscar_modulos(ia, pergunta)
    ms_antes = (time.perf_counter() - t0) * 1000

    if not modulos_antes or max(modulos_antes.values(), default=0) < 25.0:
        print(f"❌ Nenhum módulo atingiu o limiar de 25% ({ms_antes:.2f} ms).")
        for m, sc in list(modulos_antes.items())[:3]:
            print(f"   -> {m}: {sc:.1f}%")
    else:
        for m, sc in list(modulos_antes.items())[:3]:
            print(f"   -> {m}: {sc:.1f}%")

    # 2. ATO DE ENSINAR (Injeção de Sinapse Conceitual)
    print("\n" + "=" * 90)
    print("⚡ [ENSINANDO A MEA]: Criando pontes sinápticas entre Português e Python...")
    print("=" * 90)

    sinapses = [
        "sortear tokens aleatorios seguros e senhas criptograficas utiliza o modulo secrets",
        "codificar dados binarios para transmissao segura em texto ascii utiliza o modulo base64",
    ]

    for s in sinapses:
        ia.ensinar(s)
        print(f"   📖 Ensinado: \"{s}\"")

    # 3. TESTE DEPOIS DE ENSINAR
    print("\n[FASE 2] BUSCA APÓS O ENSINO (Com as novas sinapses ativas):")
    t0 = time.perf_counter()
    modulos_depois = buscar_modulos(ia, pergunta)
    ms_depois = (time.perf_counter() - t0) * 1000

    print(f"⚡ Tempo de resposta: {ms_depois:.2f} ms")
    print("🧠 Módulos reconhecidos por ressonância fractal:")

    acertou = False
    for mod, score in sorted(modulos_depois.items(), key=lambda x: x[1], reverse=True)[:5]:
        destaque = ""
        if mod in ("secrets", "base64"):
            destaque = "✨ [APRENDEU!]"
            acertou = True
        print(f"   {destaque:<14} • {mod:<15} -> Ressonância: {score:5.1f}%")

    print("\n" + "-" * 90)
    if acertou:
        print("🏆 RESULTADO: A MEA aprendeu o conceito e conectou o Português à biblioteca oficial!")
    else:
        print("❌ Não alcançou o limiar esperado.")
    print("-" * 90)


if __name__ == "__main__":
    main()