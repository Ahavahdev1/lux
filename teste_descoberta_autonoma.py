# -*- coding: utf-8 -*-
"""
==============================================================================
LABORATÓRIO MEA — TESTE DE DESCOBERTA AUTÔNOMA ZERO-LISTA
Valida se a MEA deduz os módulos corretos e snippets AST sem nenhuma lista humana.
==============================================================================
"""

import ast
import re
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


def extrair_modulo_da_chave(chave: str) -> str:
    """Extrai o nome do módulo a partir do caminho do arquivo oficial indexado."""
    m = re.search(r"library[/\\]([a-zA-Z0-9_\-]+)\.txt", chave)
    if m:
        nome = m.group(1).split(".")[0].replace("-", "_")
        # Filtra arquivos genéricos da documentação
        if nome not in ("index", "intro", "all", "functional", "frameworks"):
            return nome
    return ""


def testar_descoberta_autonoma(ia: HybridEdgeAI, problema: str):
    t0 = time.perf_counter()

    # 1. Busca semântica fractal pura (sem listas de palavras!)
    hits = ia.qrag.recall(problema, top_k=30)

    modulos_descobertos = {}
    snippets_por_modulo = {}

    for h in hits:
        score = h.get("quantum_resonance", 0)
        if score < 25.0:
            continue

        chave = h.get("key", "")
        mod = extrair_modulo_da_chave(chave)
        if not mod:
            continue

        # Registra o módulo com sua maior ressonância
        if mod not in modulos_descobertos:
            modulos_descobertos[mod] = score

            # Tenta recuperar o código oficial que a MEA achou para esse módulo
            c_txt = h.get("content", "")
            snip = ""
            if _REGEX_CODE_LINE.search(c_txt):
                snip = limpar_snippet_copiavel(c_txt)
            else:
                viz = _buscar_codigo_vizinho(ia, chave)
                if viz and _REGEX_CODE_LINE.search(viz):
                    snip = limpar_snippet_copiavel(viz)

            if snip:
                try:
                    ast.parse(snip)
                    snippets_por_modulo[mod] = (snip, chave)
                except SyntaxError:
                    pass

    ms = round((time.perf_counter() - t0) * 1000, 2)
    return modulos_descobertos, snippets_por_modulo, ms


def main():
    print("=" * 100)
    print("🔬 TESTE DE DESCOBERTA AUTÔNOMA MEA (SEM LISTAS HUMANAS | ZERO-LLM)")
    print("=" * 100)
    print("⏳ Inicializando Q-RAG e base de conhecimento...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)

    # 5 Problemas Reais descritos em linguagem natural (SEM citar nomes de módulos!)
    desafios = [
        (
            "Desafio 1: Identificador & Tempo",
            "preciso gerar um identificador unico universal aleatorio e medir o tempo em segundos",
            ["uuid", "time"],
        ),
        (
            "Desafio 2: Arquivos Temporários & Compactação",
            "criar uma pasta temporaria em disco e empacotar arquivos compactados",
            ["tempfile", "shutil", "tarfile", "zipfile"],
        ),
        (
            "Desafio 3: Informações de Hardware & Sistema",
            "obter a versao do sistema operacional, processador e arquitetura da maquina",
            ["platform", "os", "sys"],
        ),
        (
            "Desafio 4: Seguranca Criptográfica & Bytes",
            "sortear tokens aleatorios seguros para senhas e codificar para transmissao de texto",
            ["secrets", "base64", "hashlib"],
        ),
        (
            "Desafio 5: Cálculo de Dispersão e Média",
            "calcular a dispersao de leituras com desvio padrao e media numerica de sensores",
            ["statistics", "math"],
        ),
    ]

    print("\n" + "=" * 100)
    print("INICIANDO PROVA DE FOGO: A MEA DECIDE SOZINHA QUAIS MÓDULOS USAR")
    print("=" * 100)

    for titulo, problema, modulos_esperados in desafios:
        print(f"\n📋 {titulo.upper()}")
        print(f"🗣️  Problema: \"{problema}\"")
        print(f"🎯 Módulos que seriam ideais: {modulos_esperados}")

        modulos, snippets, ms = testar_descoberta_autonoma(ia, problema)

        print(f"⚡ Tempo de Decisão MEA: {ms} ms")
        print(f"🧠 Módulos descobertos autonomamente por ressonância:")

        acertos = 0
        for mod, score in sorted(modulos.items(), key=lambda x: x[1], reverse=True)[:5]:
            pertence = "✨ [ACERTO]" if mod in modulos_esperados else "   "
            tem_codigo = " (Código AST OK)" if mod in snippets else " (Conceitual)"
            if mod in modulos_esperados:
                acertos += 1
            print(f"   {pertence} • {mod:<15} -> Ressonância: {score:5.1f}%{tem_codigo}")

        if snippets:
            # Mostra o primeiro código oficial descoberto
            primeiro_mod = list(snippets.keys())[0]
            snip_txt, fonte = snippets[primeiro_mod]
            primeira_linha = snip_txt.splitlines()[0][:60]
            print(f"   📦 Exemplo de código resgatado para '{primeiro_mod}':")
            print(f"      Fonte: {fonte}")
            print(f"      AST: `{primeira_linha}...`")

        status = "✅ APROVADO" if acertos > 0 else "❌ REPROVADO"
        print(f"Resultado: {status} ({acertos} módulos relevantes identificados organicamente)")
        print("-" * 100)


if __name__ == "__main__":
    main()