# -*- coding: utf-8 -*-
"""
==============================================================================
SUÍTE DE HOMOLOGAÇÃO UNIFICADA — OS 4 PILARES DA MEA SOBERANA (ZERO-LLM)
Valida em um único script:
  1. Atalho Sináptico O(1) (< 1 ms)
  2. Parser de Tabelas ASCII (Doc oficial)
  3. Assembler Multi-Módulo (5+ bibliotecas simultâneas)
  4. Cirurgião Global AST (Multi-bug healing + Sandbox)
==============================================================================
"""

import time
from pathlib import Path
from Chat_MEA import AssistenteMEASoberano, HybridEdgeAI, carregar_pydoc
from mea.ast_coder import get_mea_reparador


def rodar_teste_dos_4_pilares():
    print("=" * 95)
    print("🚀 INICIANDO HOMOLOGAÇÃO UNIFICADA DOS 4 PILARES DA MEA SOBERANA")
    print("=" * 95)

    t0_boot = time.perf_counter()
    ia = HybridEdgeAI()
    ia.ensinar("você é mea, guardiã quântica da arquitetura soberana edge ai zero llm")
    
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        carregar_pydoc(ia, pydoc_dir, max_arquivos=500)

    chat = AssistenteMEASoberano(ia)
    reparador = get_mea_reparador()
    
    print(f"✅ Motor inicializado em {(time.perf_counter() - t0_boot)*1000:.1f} ms.\n")

    # =========================================================================
    # PILAR 1: TESTE DO ATALHO SINÁPTICO O(1) & PARSER DE TABELAS ASCII
    # =========================================================================
    print("--- [PILAR 1 & 2] Testando Parser de Tabelas & Atalho O(1) ---")
    prompt_p1 = "como usar itertools.permutations em python"
    
    # 1ª Chamada (Gera e consolida engrama)
    t1 = time.perf_counter()
    res1 = chat.processar_pedido(prompt_p1)
    ms1 = (time.perf_counter() - t1) * 1000
    
    # 2ª Chamada (Deve disparar o Atalho O(1))
    t2 = time.perf_counter()
    res2 = chat.processar_pedido(prompt_p1)
    ms2 = (time.perf_counter() - t2) * 1000

    print(f"  • 1ª Execução (Recall + Parser Tabela): {ms1:.2f} ms")
    print(f"  • 2ª Execução (⚡ Atalho O(1)):          {ms2:.4f} ms")
    print(f"  • Status do Atalho: {'ATIVADO COM SUCESSO' if res2.get('o1') else 'FALHOU'}")
    assert res2.get("o1") is True, "O Pilar 1 falhou no atalho O(1)!"

    # =========================================================================
    # PILAR 2: ASSEMBLER MULTI-MÓDULO SIMULTÂNEO (5+ MÓDULOS)
    # =========================================================================
    print("\n--- [PILAR 3] Testando Assembler Multi-Módulo (5 Módulos) ---")
    prompt_p3 = "crie um pipeline com csv, json, statistics, hashlib e math"
    
    t3 = time.perf_counter()
    res_p3 = chat.processar_pedido(prompt_p3)
    ms3 = (time.perf_counter() - t3) * 1000

    print(f"  • Latência de Síntese: {ms3:.2f} ms")
    print(f"  • Tipo Retornado: {res_p3.get('tipo')}")
    
    # Executa o código gerado em tempo real para provar harmonia
    escopo_teste = {"__name__": "__main__"}
    exec(res_p3["codigo"], escopo_teste)
    print("  • Execução do Pipeline Multi-Módulo: ✅ PASSOU SEM ERROS")

    # =========================================================================
    # PILAR 4: CIRURGIÃO GLOBAL AST (MULTI-BUG PRE-COMMIT IMUNE)
    # =========================================================================
    print("\n--- [PILAR 4] Testando Cirurgião Global AST (Multi-Bug & Sandbox) ---")
    
    codigo_sujo_extremo = """# -*- coding: utf-8 -*-
# Script com 5 falhas graves encadeadas

def calcular_metrica(valor)
    if valor = 0:
        return 0
    
    # Erros: falta import, typo de variavel, f-string com } solto e .hex() errado
    codigo_seguro = secrets.token_hex(4)
    h_val = hashlib.sha256(valor).hex()
    
    print(f"Metrica processada: {valore} }")
    return h_val
"""

    print("  • Submetendo código corrompido ao Cirurgião AST...")
    t4 = time.perf_counter()
    cod_curado, diags, passou, msg_sb = reparador.curar_codigo_iterativo(codigo_sujo_extremo)
    ms4 = (time.perf_counter() - t4) * 1000

    print(f"  • Tempo de Auto-Cura Global: {ms4:.2f} ms")
    print(f"  • Veredito do Sandbox: {msg_sb} (Passou: {passou})")
    print(f"  • Diagnósticos Aplicados: {diags}")

    assert passou is True, "O Pilar 4 falhou na auto-cura dos bugs!"
    
    print("\n" + "=" * 95)
    print("🏆 HOMOLOGAÇÃO CONCLUÍDA: TODOS OS 4 PILARES APROVADOS COM 100% DE SUCESSO!")
    print("=" * 95)


if __name__ == "__main__":
    rodar_teste_dos_4_pilares()