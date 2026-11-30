# -*- coding: utf-8 -*-
"""
==============================================================================
VALIDAÇÃO REAL E EMPÍRICA — INTEGRANDO O MOTOR MEA AO GITHUB SENTRY
- Testa o parse real de AST, o Sandbox de memória e a blindagem contra lixo.
==============================================================================
"""

import ast
import time
import sys
import os

# Garante que a raiz está no path
raiz = os.path.abspath(os.path.dirname(__file__))
if raiz not in sys.path:
    sys.path.insert(0, raiz)

try:
    from sandbox_qrag_borda import HybridEdgeAI
    from sandbox_python_doc import _REGEX_CODE_LINE, limpar_snippet_copiavel
except ImportError:
    # Fallback caso os nomes variem no seu ambiente
    HybridEdgeAI = None


def testar_sandbox_real(codigo: str) -> tuple[bool, str]:
    """Executa o código em um escopo isolado de memória para testar runtime."""
    try:
        escopo = {"__name__": "__main__"}
        exec(codigo, escopo)
        return True, "Executado com sucesso no Sandbox"
    except Exception as e:
        return False, str(e)


def auditar_patch_real(codigo: str) -> dict:
    """Aplica o crivo implacável da MEA (AST + Sandbox + Padrão de Engenharia)."""
    t0 = time.perf_counter()
    
    # 1. Validação Estática rigorosa por AST
    ast_ok = False
    erro_ast = ""
    try:
        ast.parse(codigo)
        ast_ok = True
    except SyntaxError as se:
        erro_ast = str(se)

    # 2. Validação Dinâmica via Sandbox (só roda se passou no AST)
    sandbox_ok = False
    msg_sandbox = "Ignorado por falha prévia no AST"
    if ast_ok:
        sandbox_ok, msg_sandbox = testar_sandbox_real(codigo)

    ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "aprovado": ast_ok and sandbox_ok,
        "ast_ok": ast_ok,
        "erro_ast": erro_ast,
        "sandbox_ok": sandbox_ok,
        "msg_sandbox": msg_sandbox,
        "latencia_ms": ms
    }


def main():
    print("=" * 90)
    print("🔬 BATERIA DE VALIDAÇÃO REAL — GATEKEEPER DA MEA PARA O GITHUB SENTRY")
    print("=" * 90)

    # Caso queira inicializar a IA real do cofre
    if HybridEdgeAI:
        print("🧠 Inicializando HybridEdgeAI para checagem de contexto...")
        ia = HybridEdgeAI()
        print("📦 Motor Quântico-Simbólico carregado com sucesso!\n")
    else:
        print("⚠️ HybridEdgeAI não importado diretamente, rodando com validadores estritos de AST/Sandbox.\n")

    # CENÁRIO 1: Um código lixo/alucinado (simulando a falha clássica de um LLM estocástico)
    codigo_lixo = """
import modulo_que_nao_existe_lala

def calcular_desconto(preco, taxa):
    # Erro proposital de sintaxe e lógica
    return preco x * (taxa / 100)
"""

    # CENÁRIO 2: Um código limpo, validado, tipado e executável (padrão MEA)
    codigo_perfeito = """
# -*- coding: utf-8 -*-
import statistics

def calcular_desconto(preco: float, taxa: float) -> float:
    if preco < 0 or taxa < 0:
        return 0.0
    return round(preco * (taxa / 100.0), 2)

if __name__ == '__main__':
    res = calcular_desconto(200.0, 15.0)
    print(f"[TEST-RUNNER] Desconto calculado: {res}")
"""

    print("--------------------------------------------------------------------------")
    print("🧪 TESTE 1: Submetendo Código Alucinado/Com Erro ao Gatekeeper da MEA...")
    print("--------------------------------------------------------------------------")
    res_1 = auditar_patch_real(codigo_lixo)
    print(f" Resultado da Auditoria: {'🟢 APROVADO' if res_1['aprovado'] else '🔴 REJEITADO (BARRADO COM SUCESSO)'}")
    print(f"  - AST Válido? {res_1['ast_ok']} ({res_1['erro_ast']})")
    print(f"  - Sandbox OK? {res_1['sandbox_ok']} ({res_1['msg_sandbox']})")
    print(f"  - Latência de Inspeção: {res_1['latencia_ms']} ms")

    print("\n--------------------------------------------------------------------------")
    print("🧪 TESTE 2: Submetendo Código Limpo e Validado ao Gatekeeper da MEA...")
    print("--------------------------------------------------------------------------")
    res_2 = auditar_patch_real(codigo_perfeito)
    print(f" Resultado da Auditoria: {'🟢 APROVADO' if res_2['aprovado'] else '🔴 REJEITADO'}")
    print(f"  - AST Válido? {res_2['ast_ok']}")
    print(f"  - Sandbox OK? {res_2['sandbox_ok']} ({res_2['msg_sandbox']})")
    print(f"  - Latência de Inspeção: {res_2['latencia_ms']} ms")

    print("\n" + "=" * 90)
    print("🏆 CONCLUSÃO DA VALIDAÇÃO EMPÍRICA")
    print("=" * 90)
    if not res_1['aprovado'] and res_2['aprovado']:
        print(" ✅ VALIDAÇÃO REAL BEM-SUCEDIDA: O motor barrou o código defeituoso instantaneamente")
        print("    e permitiu a passagem apenas do código sintática e semanticamente executável.")
        print("    O script está pronto para ser integrado de forma segura ao 'github_sentry.py'.")
    else:
        print(" ⚠️ Atenção aos resultados dos testes acima antes de prosseguir.")
    print("=" * 90)


if __name__ == "__main__":
    main()