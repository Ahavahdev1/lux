# -*- coding: utf-8 -*-
import time
from pathlib import Path

from mea_vault_cobol import carregar_vault_cbs_cofre
from mea_web_learner import (
    buscar_duckduckgo_html,
    buscar_stackoverflow,
    carregar_webdoc,
)
from sandbox_frontend_doc import carregar_frontend_doc
from sandbox_python_doc import carregar_pydoc
from sandbox_qrag_borda import HybridEdgeAI


def inspecionar_tokens(qrag, texto: str):
    """Tenta ler os tokens internos da Q-RAG sem depender de nome fixo de metodo."""
    for nome in ("_tokenize", "tokenize", "_tokenizar", "tokenizar"):
        fn = getattr(qrag, nome, None)
        if callable(fn):
            try:
                res = fn(texto)
                return list(res) if res is not None else []
            except Exception:
                pass
    return None


def main():
    print("=" * 95)
    print("EXPERIMENTO EMPIRICO MEA (SOMENTE LEITURA) — IDIOMAS, TYPOS E WEB-LEARNER")
    print("=" * 95)

    t0 = time.perf_counter()
    ia = HybridEdgeAI()
    for label, loader, path in [
        ("PythonDoc", carregar_pydoc, Path("meu_cofre_mea/pythonDoc")),
        ("FrontendDoc", carregar_frontend_doc, Path("meu_cofre_mea/frontendDoc")),
        ("WebDoc", carregar_webdoc, Path("meu_cofre_mea/webDoc")),
        ("VaultCBS", carregar_vault_cbs_cofre, Path("bankPoC/cobol-banking-system")),
    ]:
        if path.exists():
            n_a, n_b, ms_i = loader(ia, path, max_arquivos=1000)
            print(f"  {label:<11}: {n_a:4d} arqs | {n_b:5d} blocos ({ms_i:.1f} ms)")
    print(f"Total indexado: {ia.qrag._n_docs} blocos em {(time.perf_counter()-t0)*1000:.1f} ms\n")

    # -------------------------------------------------------------------------
    # TESTE 1: Como a Q-RAG reage a idiomas, typos e escrita nao-latina
    # -------------------------------------------------------------------------
    bateria_qrag = [
        ("PT-base",      "como fazer sequencia fibonacci em golang"),
        ("PT-typo",      "exemplo de fibonaci em go"),
        ("EN-cognato",   "how to do fibonacci sequence in golang"),
        ("ES-cognato",   "crea un ejemplo de fibonacci en go"),
        ("DE-exemplo",   "fibonacci beispiel in golang"),
        ("JP+ASCII",     "フィボナッチ数列 go"),
        ("JP-puro",      "フィボナッチ数列"),
        ("RU+ASCII",     "последовательность фибоначчи на go"),
        ("PT-sem-cog",   "como fazer busca binaria em golang"),
        ("EN-sem-cog",   "binary search in golang"),
        ("JP-sem-cog",   "二分探索"),
        ("PT-sort",      "como ordenar uma lista"),
        ("EN-sort",      "how to sort a list"),
    ]

    print("-" * 95)
    print("TESTE 1: RECALL Q-RAG (top_k=15) E TOKENIZACAO POR IDIOMA")
    print("-" * 95)
    for tag, prompt in bateria_qrag:
        t_q = time.perf_counter()
        hits = ia.qrag.recall(prompt, top_k=15)
        dt = (time.perf_counter() - t_q) * 1000
        toks = inspecionar_tokens(ia.qrag, prompt)

        web_hits = [h for h in hits if h.get("key", "").startswith("webdoc/")]
        top1 = hits[0] if hits else None
        top1_str = (
            f"{top1.get('quantum_resonance', 0.0):5.1f}% | {top1.get('key', '')[:48]}"
            if top1 else "SEM HITS"
        )
        web_str = (
            f"WebDoc top: {web_hits[0].get('quantum_resonance', 0.0):5.1f}% ({web_hits[0].get('key','')[:38]})"
            if web_hits else "WebDoc: 0 nos top-15"
        )
        print(f"[{tag:<10}] ({dt:5.2f} ms) hits={len(hits):2d} | Top1: {top1_str}")
        print(f"             {web_str}")
        if toks is not None:
            print(f"             Tokens: {toks}")

    # -------------------------------------------------------------------------
    # TESTE 2: Isolar o comportamento do WebLearner (frase longa PT vs limpa)
    # -------------------------------------------------------------------------
    print("\n" + "-" * 95)
    print("TESTE 2: WEB-LEARNER — FRASE LONGA PT vs QUERY LIMPA (SEM SALVAR NO COFRE)")
    print("-" * 95)
    bateria_web = [
        ("PT-longo",  "crie um exemplo de algoritmo dijkstra em golang", "go"),
        ("PT-curto",  "algoritmo dijkstra go",                           "go"),
        ("MEA-limpo", "dijkstra",                                        "go"),
        ("EN-limpo",  "dijkstra golang",                                 "go"),
        ("PT-busca",  "crie um exemplo de busca binaria em go",          "go"),
        ("MEA-busca", "binary search",                                   "go"),
    ]

    for tag, q, lang in bateria_web:
        t_w = time.perf_counter()
        docs_so = buscar_stackoverflow(q, lang_hint=lang)
        n_cod_so = sum(len(d.get("codigos", [])) for d in docs_so)

        docs_ddg = []
        n_cod_ddg = 0
        if n_cod_so == 0:
            docs_ddg = buscar_duckduckgo_html(q, max_pages=2)
            n_cod_ddg = sum(len(d.get("codigos", [])) for d in docs_ddg)

        dt_w = (time.perf_counter() - t_w) * 1000
        print(
            f"[{tag:<9}] ({dt_w:6.1f} ms) query='{q}' | "
            f"SO: {len(docs_so)} docs/{n_cod_so} cods | "
            f"DDG: {len(docs_ddg)} docs/{n_cod_ddg} cods"
        )

    print("=" * 95)
    print("Fim do experimento (nenhum arquivo foi alterado).")


if __name__ == "__main__":
    main()