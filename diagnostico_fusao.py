# -*- coding: utf-8 -*-
"""
==============================================================================
DIAGNÓSTICO CIRÚRGICO DE FUSÃO AST — INSPECIONANDO O MOTOR DA MEA
==============================================================================
"""
import ast
import traceback
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc
from chat_SupreMEA import CofreEpisodico, MotorFusaoAST

def main():
    print("=" * 90)
    print("🔍 INICIANDO DIAGNÓSTICO DE FUSÃO PARA: struct + zlib")
    print("=" * 90)

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    cofre = CofreEpisodico(Path("scripts_gerados"))
    fusor = MotorFusaoAST(ia, cofre)

    pedido = "empacotar estruturas de bytes com struct e comprimir com zlib"

    print(f"\n1️⃣ Descobrindo módulos para o prompt: \"{pedido}\"")
    modulos = fusor.descobrir_modulos(pedido)
    print(f"   Módulos brutos detectados: {modulos}")

    print("\n2️⃣ Inspecionando a obtenção de nós e snippets de cada módulo:")
    for mod, score, chave in modulos:
        print(f"\n   --- Módulo: {mod} (Score: {score:.1f}%, Chave: {chave}) ---")
        imports, corpo = fusor._obter_nos_modulo(mod, chave)
        print(f"   Imports gerados: {imports}")
        print(f"   Quantidade de nós no corpo: {len(corpo)}")
        for i, no in enumerate(corpo):
            try:
                codigo_no = ast.unparse(no)
                print(f"      [{i}] AST Node Type: {type(no).__name__} -> Código: {codigo_no}")
            except Exception as e:
                print(f"      [{i}] AST Node Type: {type(no).__name__} -> Erro ao desparsar: {e}")

    print("\n3️⃣ Tentando fusão com rastreamento detalhado de exceção:")
    try:
        codigo, ok, err = fusor.fundir_ast_livre(pedido, modulos, autor="investigacao", silencioso=False)
        print(f"   Resultado da Fusão -> Ok: {ok} | Erro: {err}")
        if not ok:
            print("\n❌ Código gerado que falhou no Sandbox:")
            print(codigo)
    except Exception as e:
        print(f"❌ Exceção não tratada capturada no diagnóstico:")
        traceback.print_exc()

    print("\n" + "=" * 90)

if __name__ == "__main__":
    main()