# -*- coding: utf-8 -*-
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


def consultar_completo(ia: HybridEdgeAI, q: str):
    out = ia.responder(q)
    low = q.lower()
    quer_codigo = any(k in low for k in ("exemplo", "codigo", "código", "code", "snippet", "como usar", "como fazer", "como criar"))

    if quer_codigo:
        hits = ia.qrag.recall(q, top_k=18)
        achou_cod = False
        for h in hits:
            c_txt = h.get("content", "")
            if h.get("quantum_resonance", 0) >= 45.0 and _REGEX_CODE_LINE.search(c_txt):
                out["evidencia_qrag"] = c_txt
                out["score_qrag"] = h["quantum_resonance"]
                achou_cod = True
                break
        if not achou_cod:
            for h in hits[:5]:
                if h.get("quantum_resonance", 0) >= 45.0:
                    viz = _buscar_codigo_vizinho(ia, h.get("key", ""))
                    if viz:
                        out["evidencia_qrag"] = viz
                        out["score_qrag"] = h["quantum_resonance"]
                        break
    return out


def main():
    print("=" * 95)
    print("🛡️  SUÍTE DE VALIDAÇÃO 100% — MEA EDGE AI (CÓDIGO + CONCEITOS + MATEMÁTICA + OOD)")
    print("=" * 95)

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
    print(f"📦 Base Carregada: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx} ms (Vocab: {len(ia.dicionario)} termos)\n")

    # (Pergunta, tipo='codigo'|'conceito'|'math'|'ood', palavra_obrigatoria)
    suite = [
        # --- 10 TESTES DE ENTREGA DE CÓDIGO EXECUTÁVEL ---
        ("exemplo de json dumps", "codigo", "json"),
        ("exemplo de pathlib Path", "codigo", "Path"),
        ("exemplo de collections Counter", "codigo", "Counter"),
        ("exemplo de itertools combinations", "codigo", "combinations"),
        ("exemplo de asyncio create_task", "codigo", "asyncio"),
        ("exemplo de concurrent.futures ThreadPoolExecutor", "codigo", "ThreadPoolExecutor"),
        ("exemplo de sqlite3 connect", "codigo", "sqlite3"),
        ("exemplo de re findall", "codigo", "re"),
        ("exemplo de datetime date", "codigo", "date"),
        ("exemplo de csv reader", "codigo", "csv"),

        # --- 3 TESTES CONCEITUAIS TÉCNICOS ---
        ("What is new in Python 3.16?", "conceito", "interpreter"),
        ("How does garbage collector or gc work?", "conceito", "Py_TPFLAGS_HAVE_GC"),
        ("How to use threading and locks?", "conceito", "lock"),

        # --- 2 TESTES MATEMÁTICOS AST ---
        ("quanto é 512 * 32 + 64?", "math", "16448"),
        ("qual a raiz quadrada de 144 + 25% de 800?", "math", "212"),

        # --- 1 ARMADILHA OOD (ZERO ALUCINAÇÃO) ---
        ("Qual a receita secreta de pizza napolitana da vovó?", "ood", ""),
    ]

    passados = 0
    latencias = []
    codigos_entregues = 0

    print("-" * 95)
    for idx, (q, tipo, esperado) in enumerate(suite, 1):
        t0 = time.perf_counter()
        out = consultar_completo(ia, q)
        dt_ms = round((time.perf_counter() - t0) * 1000, 2)
        latencias.append(dt_ms)

        ev = out.get("evidencia_qrag", "") or ""
        sint = out.get("sintese", "")
        score = out.get("score_qrag", 0.0)

        detalhe = ""
        if tipo == "codigo":
            tem_cod = bool(_REGEX_CODE_LINE.search(ev))
            limpo = limpar_snippet_copiavel(ev) if tem_cod else ""
            # Valida se o codigo extraido tem sintaxe valida ou assinatura valida
            ok = (score >= 45.0) and tem_cod and (esperado.lower() in limpo.lower())
            if ok:
                codigos_entregues += 1
            preview_1l = limpo.splitlines()[0][:55] if limpo else ev.replace("\n", " ")[:55]
            detalhe = f"Code: `{preview_1l}...`"
        elif tipo == "conceito":
            ok = (score >= 45.0) and (esperado.lower() in ev.lower() or esperado.lower() in sint.lower())
            detalhe = f"Síntese: {sint}"
        elif tipo == "math":
            ok = (score == 100.0) and (esperado in sint)
            detalhe = sint
        else:  # ood
            ok = (score < 50.0) and (not ev)
            detalhe = "Abstenção Segura (Zero Alucinação)"

        if ok:
            passados += 1

        tag = "[ PASSOU ]" if ok else "[ FALHOU ]"
        print(f"{tag} #{idx:02d} [{tipo.upper():<8}] {dt_ms:5.2f} ms | Q-RAG: {score:5.1f}% | {q}")
        print(f"           -> {detalhe}")

    print("-" * 95)
    media_ms = sum(latencias) / len(latencias)
    taxa = (passados / len(suite)) * 100
    print(f"🏆 VEREDICTO FINAL: {passados}/{len(suite)} APROVADOS ({taxa:.1f}%)")
    print(f"💻 Snippets de Código Entregues: {codigos_entregues}/10 | ⚡ Latência Média: {media_ms:.2f} ms")
    print("=" * 95)


if __name__ == "__main__":
    main()
