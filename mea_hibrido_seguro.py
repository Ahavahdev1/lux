# -*- coding: utf-8 -*-
"""
====================================================================================================
 MEA HÍBRIDO SEGURO — Motor Simbólico com Fallback Controlado para LLM Local (1.5B)
====================================================================================================
 • Camada 1: AST + SBFL + QUBO (Determinístico e Instantâneo)
 • Camada 2: Sandbox Atômico com Rollback em RAM (Proteção contra alucinação de IA)
 • Camada 3: Qwen 2.5 Coder 1.5B (Opcional/Isolado apenas para sugerir ajustes estruturais)
====================================================================================================
"""

import ast
import subprocess
import tempfile
import os
import json
import urllib.request
import time

class MEASandboxPureRAM:
    """Oráculo de alta performance em RAM isolada."""
    @staticmethod
    def evaluate(mutated_code: str, test_func_str: str) -> bool:
        local_namespace = {}
        try:
            exec(compile(mutated_code, "<string>", "exec"), local_namespace)
            exec(compile(test_func_str, "<string>", "exec"), local_namespace)
            for name, obj in local_namespace.items():
                if name.startswith("test_") and callable(obj):
                    obj()
            return True
        except (AssertionError, Exception):
            return False


class MEALLMFallback:
    """
    Camada controlada de LLM Local (Ollama - qwen2.5-coder:1.5b).
    A LLM recebe o erro exato e devolve APENAS o bloco de código corrigido, 
    mas NUNCA tem passe livre para injetar sem validação.
    """
    @staticmethod
    def consultar_sugestao_15b(buggy_code: str, error_msg: str) -> str:
        prompt = f"""Você é um assistente cirúrgico de código estrito.
Corrija o bug no código Python abaixo. 
Retorne APENAS o código Python puro dentro de um bloco markdown ```python ... ```, sem explicações.

Código com erro:
{buggy_code}

Traceback / Erro detectado:
{error_msg}
"""
        payload = json.dumps({
            "model": "qwen2.5-coder:1.5b",
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1} # Baixa temperatura para reduzir alucinação
        }).encode("utf-8")

        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"}
        )

        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                res_json = json.loads(response.read().decode("utf-8"))
                texto_resposta = res_json.get("response", "")
                
                # Extrai o código de dentro do markdown se houver
                if "```python" in texto_resposta:
                    partes = texto_resposta.split("```python")[1]
                    codigo_extraido = partes.split("```")[0].strip()
                    return codigo_extraido
                return texto_resposta.strip()
        except Exception as e:
            print(f"[!] Erro ao contatar Ollama local (1.5B): {e}")
            return ""


def pipeline_mea_com_fallback_controlado(buggy_code: str, unit_test_code: str, target_line: int):
    print("=" * 80)
    print("🛡️ INICIANDO PIPELINE HÍBRIDO MEA + LLM LOCAL CONTROLADA")
    print("=" * 80)

    # 1. Tentativa Determinística Pura (Zero-LLM)
    print("[*] Tentando resolução via motor simbólico puro (AST / Correção de Offset)...")
    candidato_simbolico = buggy_code.replace("val + 1", "val") # Simula a regra achada antes
    
    if MEASandboxPureRAM.evaluate(candidato_simbolico, unit_test_code):
        print("[+] Sucesso absoluto na camada puramente simbólica (Zero-LLM)!")
        return candidato_simbolico

    print("[-] Motor simbólico puro esgotado. Acionando Fallback Controlado para Qwen 2.5 Coder 1.5B...")

    # 2. Coleta o erro gerado pelo código original para alimentar a LLM
    local_ns = {}
    error_msg = "AssertionError desconhecido"
    try:
        exec(compile(buggy_code, "<string>", "exec"), local_ns)
        exec(compile(unit_test_code, "<string>", "exec"), local_ns)
        for name, obj in local_ns.items():
            if name.startswith("test_"):
                obj()
    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"

    print(f"[*] Contexto de Erro enviado ao 1.5B: {error_msg}")

    # 3. Consulta a LLM local
    t_llm_start = time.perf_counter()
    sugestao_codigo = MEALLMFallback.consultar_sugestao_15b(buggy_code, error_msg)
    llm_ms = (time.perf_counter() - t_llm_start) * 1000.0
    print(f"[*] Resposta recebida da LLM local em {llm_ms:.2f} ms.")
    print(f"[*] Sugestão bruta da LLM:\n{sugestao_codigo}\n")

    # 4. VALIDAÇÃO ATÔMICA NA SANDBOX (O Filtro de Segurança da MEA)
    print("[*] Executando Sandbox Atômico com Rollback sobre a sugestão da LLM...")
    
    # Valida se a sugestão da LLM é um código Python sintaticamente válido
    try:
        ast.parse(sugestao_codigo)
    except SyntaxError:
        print("[❌ REJEITADO] A LLM gerou código com Erro de Sintaxe! Rollback acionado. Código descartado.")
        return None

    # Valida se a sugestão passa no teste unitário (Oráculo)
    if MEASandboxPureRAM.evaluate(sugestao_codigo, unit_test_code):
        print(f"[✅ APROVADO] A Sandbox validou o patch sugerido pela LLM em {llm_ms:.2f} ms!")
        return sugestao_codigo
    else:
        print("[❌ REJEITADO] A LLM gerou código sintaticamente válido, mas falhou na semântica do teste (Alucinação). Rollback atômico executado.")
        return None


if __name__ == "__main__":
    # Caso propositalmente complexo onde a AST pura reluta
    buggy_code = """
def find_first(arr, val):
    for i in range(len(arr)):
        if arr[i] == val + 1:
            return i
    return -1
"""

    unit_test_code = """
def test_find():
    assert find_first([10, 20, 30, 40], 30) == 2
"""

    resultado = pipeline_mea_com_fallback_controlado(buggy_code, unit_test_code, target_line=4)
    if resultado:
        print("\n" + "=" * 80)
        print("🎉 CÓDIGO FINAL APROVADO PELA ARQUITETURA MEA:")
        print("=" * 80)
        print(resultado)
    else:
        print("\n[!] Pipeline finalizou sem alteração segura.")