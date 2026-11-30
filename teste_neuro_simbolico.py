# -*- coding: utf-8 -*-
import inspect
import json
import re
import time
import urllib.request
from mea.ast_coder import MEABugSurgeon
from mea.repair_rules_v4 import gerar_mutacoes_estruturais_v4
from mea.distiller import DestiladorAST, OllamaTeacher


def listar_modelos_ollama(base_url: str = "http://127.0.0.1:11434") -> list[str]:
    with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
        return [m.get("name") for m in dados.get("models", []) if m.get("name")]


def extrair_codigo_tupla(tupla):
    candidatos = [x for x in tupla if isinstance(x, str) and ("def " in x or "\n" in x)]
    for cand in sorted(candidatos, key=len, reverse=True):
        try:
            compile(cand, "<mut>", "exec")
            desc = " | ".join(str(x) for x in tupla if x is not cand)
            return cand, desc
        except SyntaxError:
            continue
    return None, ""


def limpar_markdown_codigo(texto: str) -> str:
    blocos = re.findall(r"```(?:python)?\s*\n(.*?)```", texto, re.DOTALL | re.IGNORECASE)
    if blocos:
        return blocos[0].strip()
    return texto.strip()


def chamar_ollama_gerar(modelo: str, prompt: str, base_url: str = "http://127.0.0.1:11434") -> str:
    payload = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
        return dados.get("response", "")


def tentar_camada_simbolica(codigo: str, oraculo: str, cirurgiao: MEABugSurgeon):
    # Camada 1: MEABugSurgeon (sintaxe, imports, crashes estruturais)
    t0 = time.perf_counter()
    cod_c1, diags, passou_c1, _ = cirurgiao.curar_codigo_iterativo(codigo + "\n" + oraculo, max_iter=8)
    if passou_c1:
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return True, "CAMADA 1 (MEABugSurgeon Zero-LLM)", cod_c1, f"Curas: {diags}", ms

    # Camada 2: Mutações estruturais v4 (somente se o código já compila)
    try:
        compile(codigo, "<c2>", "exec")
        muts = gerar_mutacoes_estruturais_v4(codigo, cirurgiao=cirurgiao, limite=160)
        for tupla in muts:
            cod_mut, desc = extrair_codigo_tupla(tupla)
            if not cod_mut:
                continue
            try:
                exec(cod_mut + "\n" + oraculo, {})
                ms = round((time.perf_counter() - t0) * 1000, 2)
                return True, "CAMADA 2 (repair_rules_v4 Zero-LLM)", cod_mut, desc, ms
            except Exception:
                continue
    except SyntaxError:
        pass

    ms = round((time.perf_counter() - t0) * 1000, 2)
    return False, "NENHUMA (bateu no teto simbólico)", codigo, "", ms


def resolver_hibrido(titulo: str, intencao: str, codigo: str, oraculo: str, cirurgiao: MEABugSurgeon, teacher: OllamaTeacher, modelo_llm: str):
    print("\n" + "=" * 90)
    print(f"🧪 {titulo}")
    print("=" * 90)

    # Tenta primeiro 100% Zero-LLM (Camadas 1 e 2)
    ok, camada, cod_final, detalhe, ms = tentar_camada_simbolica(codigo, oraculo, cirurgiao)
    if ok:
        print(f"✅ Resolvido SEM LLM pela {camada} em {ms} ms!")
        if detalhe:
            print(f"   Detalhe: {detalhe}")
        print(f"--- Código final ---\n{cod_final.strip()}")
        return

    print(f"🛡️  Camadas Zero-LLM falharam ({ms} ms) -> Escalando para CAMADA 3 (Ollama '{modelo_llm}' + Sandbox MEA)...")
    t_llm = time.perf_counter()

    # Tenta usar OllamaTeacher.propor_correcao se compatível ou chamada direta ao modelo detectado
    feedback_erro = ""
    for tentativa in range(1, 3):
        prompt_llm = (
            f"Corrija ou implemente a função Python abaixo para atender exatamente à intenção.\n"
            f"Intenção: {intencao}\n\n"
            f"Código atual:\n```python\n{codigo.strip()}\n```\n\n"
            f"Testes que precisam passar:\n```python\n{oraculo.strip()}\n```\n"
            f"{feedback_erro}\n"
            f"Responda APENAS com o código Python completo da função (sem explicações e sem os asserts)."
        )

        resposta_bruta = ""
        # Se existir método propor_correcao com assinatura compatível, tenta primeiro na tentativa 1
        if tentativa == 1 and hasattr(teacher, "propor_correcao"):
            try:
                params = list(inspect.signature(teacher.propor_correcao).parameters.keys())
                if len(params) == 1:
                    resposta_bruta = str(teacher.propor_correcao(prompt_llm) or "")
                elif len(params) == 2:
                    resposta_bruta = str(teacher.propor_correcao(codigo, intencao + "\n" + oraculo) or "")
            except Exception:
                resposta_bruta = ""

        if not resposta_bruta or "def " not in resposta_bruta:
            resposta_bruta = chamar_ollama_gerar(modelo_llm, prompt_llm)

        cod_candidato = limpar_markdown_codigo(resposta_bruta)

        # Hemisfério Direito (MEA) valida na sandbox e cura possíveis erros de sintaxe/import do LLM!
        cod_curado, diags, passou_sandbox, msg_sandbox = cirurgiao.curar_codigo_iterativo(
            cod_candidato + "\n" + oraculo, max_iter=8
        )
        if passou_sandbox:
            ms_tot = round((time.perf_counter() - t_llm) * 1000, 2)
            print(f"✅ [SUCESSO NEURO-SIMBÓLICO] Tentativa {tentativa} | Tempo LLM+MEA: {ms_tot} ms")
            if diags:
                print(f"   🔧 A MEA ainda auto-corrigiu deslizes do LLM: {diags}")
            print(f"--- Código validado na Sandbox MEA ---\n{cod_candidato.strip()}")
            return
        else:
            feedback_erro = f"\nA tentativa anterior falhou na sandbox MEA com o erro: {msg_sandbox}. Corrija."
            print(f"   ⚠️ Tentativa {tentativa} do LLM reprovada pela sandbox MEA: {msg_sandbox}")

    print("❌ Mesmo em modo híbrido, não passou nos testes após 2 tentativas.")


def main():
    print("=" * 90)
    print("🤖 PIPELINE NEURO-SIMBÓLICO REAL: MEA (Zero-LLM) + OLLAMA")
    print("=" * 90)

    try:
        modelos = listar_modelos_ollama()
    except Exception as e:
        print(f"❌ Não consegui conectar no Ollama em http://127.0.0.1:11434 ({e})")
        return

    teacher = OllamaTeacher()
    modelo_detectado = None
    try:
        modelo_detectado = teacher.detectar_modelo()
    except Exception:
        pass
    modelo_ativo = modelo_detectado or (modelos[0] if modelos else None)

    print(f"📦 Modelos disponíveis no Ollama: {modelos}")
    print(f"🧠 Modelo selecionado pelo OllamaTeacher: {modelo_ativo}")
    print(f"🔎 Assinatura OllamaTeacher.propor_correcao: {inspect.signature(OllamaTeacher.propor_correcao)}")
    print(f"🔎 Assinatura DestiladorAST.destilar_e_salvar: {inspect.signature(DestiladorAST.destilar_e_salvar)}")

    if not modelo_ativo:
        print("⚠️ Nenhum modelo encontrado no Ollama (rode ex: 'ollama pull qwen2.5-coder:1.5b').")
        return

    cirurgiao = MEABugSurgeon()

    # CASO 1: Estrutural -> MEA resolve SOZINHA em ms (não gasta LLM)
    resolver_hibrido(
        "CASO 1: Erro Estrutural (Sintaxe + Import + .hex) — Deve ir sem LLM",
        "Gerar hash sha256 hexadecimal",
        "def assinar(txt)\n    return hashlib.sha256(txt.encode()).hex()\n",
        "assert len(assinar('MEA')) == 64",
        cirurgiao, teacher, modelo_ativo,
    )

    # CASO 2: Algorítmico simples -> MEA resolve SOZINHA em ms (não gasta LLM)
    resolver_hibrido(
        "CASO 2: Mutação Simples (< vs >) — Deve ir sem LLM",
        "Retornar o maior entre a e b",
        "def maximo(a, b):\n    return a if a < b else b\n",
        "assert maximo(10, 3) == 10 and maximo(2, 9) == 9",
        cirurgiao, teacher, modelo_ativo,
    )

    # CASO 3: Fatorial (+ vs *) -> Falhou no simbólico puro -> LLM + MEA resolvem juntos
    resolver_hibrido(
        "CASO 3: Fatorial (+ em vez de *) — Simbólico falha, LLM + MEA resolvem",
        "Calcular o fatorial recursivo de n",
        "def fatorial(n):\n    return 1 if n <= 1 else n + fatorial(n - 1)\n",
        "assert fatorial(5) == 120 and fatorial(4) == 24 and fatorial(0) == 1",
        cirurgiao, teacher, modelo_ativo,
    )

    # CASO 4: Regra de Negócio (5% Premium às terças) -> O teto do texto!
    resolver_hibrido(
        "CASO 4: Regra de Negócio Semântica (5% desconto Premium às terças-feiras)",
        "Dar 5% de desconto apenas se plano for 'premium' e dia_semana for 'terca'; nos demais casos retornar valor integral.",
        "def calcular_preco(valor, plano, dia_semana):\n    return valor\n",
        (
            "assert calcular_preco(100.0, 'premium', 'terca') == 95.0\n"
            "assert calcular_preco(100.0, 'comum', 'terca') == 100.0\n"
            "assert calcular_preco(100.0, 'premium', 'segunda') == 100.0"
        ),
        cirurgiao, teacher, modelo_ativo,
    )


if __name__ == "__main__":
    main()