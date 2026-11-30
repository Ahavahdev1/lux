# -*- coding: utf-8 -*-
import ast
import inspect
import json
from pathlib import Path

from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


def main():
    print("=" * 80)
    print("🔬 DIAGNÓSTICO PROFUNDO MEA — SOMENTE LEITURA")
    print("=" * 80)

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    ia.ensinar("gerar identificador unico e medir tempo usa uuid e timeit")
    ia.ensinar("tokens aleatorios seguros e senhas criptograficas utiliza secrets e base64")
    ia.ensinar("compressao de dados e estatistica usa zlib e statistics")

    # ------------------------------------------------------------------
    # 1. INVESTIGAÇÃO DO PONTO FRACO 1 (QRAG vs ia.ensinar vs Módulos)
    # ------------------------------------------------------------------
    print("\n📌 [1] INVESTIGANDO DESCOBERTA DE MÓDULOS (TOP 8 DO QRAG):")
    prompts_teste = [
        "tokens aleatorios seguros e senhas criptograficas",
        "gerar identificador unico e medir tempo",
        "calcular desvio padrao de uma lista de numeros",
        "usar struct e re e datetime",
    ]
    for p in prompts_teste:
        print(f"\n🔎 Prompt: '{p}'")
        hits = ia.qrag.recall(p, top_k=8) or []
        for i, h in enumerate(hits, 1):
            score = h.get("quantum_resonance", 0)
            key = h.get("key", "<sem key>")
            trecho = h.get("content", "").replace("\n", " ")[:75]
            print(f"   {i}. [{score:5.1f}%] key='{key}' | '{trecho}...'")

    # ------------------------------------------------------------------
    # 2. INVESTIGAÇÃO DO PONTO FRACO 2 (Extração AST + _buscar_codigo_vizinho + Cofre)
    # ------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("📌 [2] INVESTIGANDO EXTRAÇÃO DE CÓDIGO (bisect, difflib) E COFRE:")
    print(f"🔧 Assinatura _buscar_codigo_vizinho: {inspect.signature(_buscar_codigo_vizinho)}")

    for mod in ("bisect", "difflib"):
        print(f"\n🧪 Testando extração para '{mod}':")
        for busca in (f"como usar {mod}", f"exemplo de {mod}"):
            hits = ia.qrag.recall(busca, top_k=4) or []
            print(f"   Busca '{busca}' -> {len(hits)} hits")
            for idx, h in enumerate(hits, 1):
                key = h.get("key", "")
                c_txt = h.get("content", "")
                tem_regex = bool(_REGEX_CODE_LINE.search(c_txt))
                limpo = limpar_snippet_copiavel(c_txt) if tem_regex else ""
                status_ast = "sem codigo (regex False)"
                if tem_regex:
                    try:
                        arvore = ast.parse(limpo)
                        tipos = [type(n).__name__ for n in arvore.body]
                        status_ast = f"AST OK -> nós: {tipos}"
                    except Exception as e:
                        status_ast = f"AST ERRO ({type(e).__name__}: {e}) | limpo={repr(limpo[:90])}"
                print(f"      Hit {idx} | key='{key}' | {status_ast}")

    # Auditoria do Cofre Episódico atual
    pasta_ep = Path("scripts_gerados/solucoes_episodicas")
    indice_arq = pasta_ep / "indice_episodico.json"
    if indice_arq.exists():
        indice = json.loads(indice_arq.read_text(encoding="utf-8"))
        vazios = 0
        for chave, meta in indice.items():
            arq_py = pasta_ep / meta.get("arquivo", "")
            if arq_py.exists():
                txt = arq_py.read_text(encoding="utf-8", errors="ignore")
                if "[*] MEA ativou:" in txt:
                    vazios += 1
        print(f"\n📦 Auditoria do Cofre: {len(indice)} soluções salvas | {vazios} são fallback vazio ('[*] MEA ativou:')")
    else:
        print("\n📦 Nenhum indice_episodico.json encontrado.")

    # ------------------------------------------------------------------
    # 3. INVESTIGAÇÃO DO PONTO FRACO 3 (Fora de Domínio)
    # ------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("📌 [3] INVESTIGANDO RESPOSTA FORA DE DOMÍNIO:")
    resp = ia.responder("qual a receita de bolo de cenoura")
    print(f"   Retorno bruto de ia.responder(): {resp}")
    print("=" * 80)


if __name__ == "__main__":
    main()