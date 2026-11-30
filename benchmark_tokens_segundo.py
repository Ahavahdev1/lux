# -*- coding: utf-8 -*-
"""
==============================================================================
BENCHMARK DE TOKENS AST POR SEGUNDO — MEA SOBERANA
Mede a velocidade de síntese, parsing, unparsing e geração de tokens AST.
==============================================================================
"""

import ast
import io
import time
import tokenize
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc
from chat_SupreMEA import CofreEpisodico, MotorFusaoAST


def medir_tokens_por_segundo():
    print("=" * 95)
    print("⚡ BENCHMARK DE SÍNTESE E TOKENS AST / SEG — MEA SOBERANA")
    print("=" * 95)

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    cofre = CofreEpisodico(Path("scripts_gerados"))
    fusor = MotorFusaoAST(ia, cofre)

    pedido = "tokens aleatorios seguros para senhas e codificar em base64"
    modulos = fusor.descobrir_modulos(pedido)

    n_ciclos = 500
    print(f"🔄 Executando {n_ciclos} ciclos de Fusão Simbólica e Geração AST na CPU...\n")

    # Aquecimento (Warm-up)
    fusor.fundir_ast_livre(pedido, modulos, autor="benchmark", silencioso=True)

    # --- MEDIÇÃO OFICIAL DE TOKENS ---
    total_tokens_reais = 0
    t0 = time.perf_counter()

    for _ in range(n_ciclos):
        codigo, ok, _ = fusor.fundir_ast_livre(pedido, modulos, autor="benchmark", silencioso=True)
        tokens = list(tokenize.generate_tokens(io.StringIO(codigo).readline))
        total_tokens_reais += len(tokens)

    t_total = time.perf_counter() - t0
    tps_tokens = total_tokens_reais / t_total
    ms_por_script = (t_total / n_ciclos) * 1000

    print("=" * 95)
    print("📊 RESULTADOS DE PERFORMANCE AST / TOKENS (MEA SOBERANA)")
    print("=" * 95)
    print(f"⏱️  Tempo Total Decorrido : {t_total:.4f} segundos")
    print(f"🔄 Scripts Sintetizados : {n_ciclos} programas completos")
    print(f"📦 Total de Tokens Léxicos : {total_tokens_reais:,} tokens AST")
    print(f"🔥 **VELOCIDADE DE SÍNTESE**  : **{tps_tokens:,.2f} Tokens AST por Segundo**")
    print(f"⚡ Latência Média p/ Script: {ms_por_script:.2f} milissegundos")
    print("=" * 95)


if __name__ == "__main__":
    medir_tokens_por_segundo()