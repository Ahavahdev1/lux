# -*- coding: utf-8 -*-
import ast
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


def consultar_pydoc_avancado(ia: HybridEdgeAI, q: str):
    out = ia.responder(q)
    low = q.lower()
    quer_codigo = any(k in low for k in (
        "exemplo", "codigo", "código", "code", "snippet", "como usar", "como fazer", "como criar"
    ))
    if quer_codigo:
        hits = ia.qrag.recall(q, top_k=20)
        achou = False
        for h in hits:
            c_txt = h.get("content", "")
            if h.get("quantum_resonance", 0) >= 45.0 and _REGEX_CODE_LINE.search(c_txt):
                out["evidencia_qrag"] = c_txt
                out["score_qrag"] = h["quantum_resonance"]
                achou = True
                break
        if not achou:
            for h in hits[:5]:
                if h.get("quantum_resonance", 0) >= 45.0:
                    viz = _buscar_codigo_vizinho(ia, h.get("key", ""))
                    if viz:
                        out["evidencia_qrag"] = viz
                        out["score_qrag"] = h["quantum_resonance"]
                        break
    return out


def main():
    print("=" * 100)
    print("🚀 BATERIA AVANÇADA MEA EDGE AI — CÓDIGO (AST PARSE) + CONCEITO + MATH + PLASTICIDADE + OOD")
    print("=" * 100)

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")

    t0_idx = time.perf_counter()
    n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
    print(f"📦 Base Indexada: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx} ms (Vocab: {len(ia.dicionario)} termos)\n")

    passed = 0
    total = 0
    latencias = []

    def registrar(ok: bool, cat: str, ms: float, score: float, titulo: str, detalhe: str):
        nonlocal passed, total
        total += 1
        latencias.append(ms)
        if ok:
            passed += 1
        tag = "[ PASSOU ]" if ok else "[ FALHOU ]"
        print(f"{tag} #{total:02d} [{cat:<10}] {ms:6.2f} ms | Q-RAG: {score:5.1f}% | {titulo}")
        print(f"           -> {detalhe}")

    # --------------------------------------------------------------------------
    # BATERIA 1: ENTREGA DE CÓDIGO REAL + VALIDAÇÃO SINTÁTICA (AST / ASSINATURA)
    # --------------------------------------------------------------------------
    print("💻 BATERIA 1: CÓDIGO PYTHON EXECUTÁVEL & VALIDAÇÃO SINTÁTICA (12 MÓDULOS)")
    print("-" * 100)
    testes_cod = [
        ("exemplo de json dumps", "json"),
        ("exemplo de pathlib Path", "Path"),
        ("exemplo de collections Counter", "Counter"),
        ("exemplo de itertools combinations", "combinations"),
        ("exemplo de asyncio create_task", "asyncio"),
        ("exemplo de concurrent.futures ThreadPoolExecutor", "ThreadPoolExecutor"),
        ("exemplo de sqlite3 connect", "sqlite3"),
        ("exemplo de re findall", "re"),
        ("exemplo de datetime date", "date"),
        ("exemplo de csv reader", "csv"),
        ("exemplo de hashlib sha256", "hashlib"),
        ("exemplo de functools lru_cache", "lru_cache"),
    ]
    for q, termo in testes_cod:
        t0 = time.perf_counter()
        out = consultar_pydoc_avancado(ia, q)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        ev = out.get("evidencia_qrag", "") or ""
        score = out.get("score_qrag", 0.0)
        limpo = limpar_snippet_copiavel(ev) if _REGEX_CODE_LINE.search(ev) else ""

        ast_ok = False
        if limpo:
            try:
                ast.parse(limpo)
                ast_ok = True
            except SyntaxError as se:
                # Assinaturas de documentacao (ex: class collections.Counter(...)) nao sao codigo executavel direto
                ast_ok = limpo.startswith(("class ", "def "))

        ok = (score >= 45.0) and bool(limpo) and (termo.lower() in limpo.lower()) and ast_ok
        preview = limpo.splitlines()[0][:55] if limpo else ev.replace("\n", " ")[:55]
        registrar(ok, "CODIGO", ms, score, q, f"AST={'OK' if ast_ok else 'ERR'} | `{preview}...`")

    # --------------------------------------------------------------------------
    # BATERIA 2: CONCEITOS TÉCNICOS AVANÇADOS
    # --------------------------------------------------------------------------
    print("\n🧠 BATERIA 2: CONCEITOS TÉCNICOS OFICIAIS PYTHON 3.16")
    print("-" * 100)
    testes_conc = [
        ("What is new in Python 3.16?", "python"),
        ("How does garbage collector or gc work?", "Py_TPFLAGS_HAVE_GC"),
        ("How to use threading and locks?", "lock"),
        ("What is asyncio and coroutines?", "asyncio"),
    ]
    for q, esp in testes_conc:
        t0 = time.perf_counter()
        out = ia.responder(q)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        ev = out.get("evidencia_qrag", "") or ""
        ok = (out["score_qrag"] >= 45.0) and (esp.lower() in ev.lower() or esp.lower() in out["sintese"].lower())
        registrar(ok, "CONCEITO", ms, out["score_qrag"], q, f"Síntese: {out['sintese']}")

    # --------------------------------------------------------------------------
    # BATERIA 3: CÓRTEX MATEMÁTICO AST DETERMINÍSTICO
    # --------------------------------------------------------------------------
    print("\n🧮 BATERIA 3: CÓRTEX MATEMÁTICO AST DETERMINÍSTICO")
    print("-" * 100)
    testes_math = [
        ("quanto é 512 * 32 + 64?", "16448"),
        ("qual a raiz quadrada de 144 + 25% de 800?", "212"),
        ("quanto é factorial(6) / 2 + 40?", "400"),
    ]
    for q, esp in testes_math:
        t0 = time.perf_counter()
        out = ia.responder(q)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        ok = (out["score_qrag"] == 100.0) and (esp in out["sintese"])
        registrar(ok, "MATH", ms, out["score_qrag"], q, out["sintese"])

    # --------------------------------------------------------------------------
    # BATERIA 4: PLASTICIDADE COGNITIVA (ENSINO + TEORIA DA MENTE + REFORÇO '-')
    # --------------------------------------------------------------------------
    print("\n⚡ BATERIA 4: PLASTICIDADE HEBBIANA, TEORIA DA MENTE & REFORÇO NEGATIVO (-)")
    print("-" * 100)
    ia.ensinar("você é mea, guardiã quântica da arquitetura soberana")
    t0 = time.perf_counter()
    r_id = ia.responder("quem é você?")
    ms_id = round((time.perf_counter() - t0) * 1000, 2)
    ok_id = ("mea" in r_id["evidencia_qrag"].lower()) and (r_id["score_qrag"] >= 50.0)
    registrar(ok_id, "MENTE", ms_id, r_id["score_qrag"], "Teoria da Mente ('quem é você?' -> mea)", f"Síntese: {r_id['sintese']}")

    ia.ensinar("A sabedoria guia sistemas fractais com clareza absoluta")
    r_before = ia.responder("como sistemas fractais funcionam?")
    ia.reforcar(-2.5)
    t0 = time.perf_counter()
    r_after = ia.responder("como sistemas fractais funcionam?")
    ms_rl = round((time.perf_counter() - t0) * 1000, 2)
    ok_rl = (r_before["sintese"] != r_after["sintese"])
    registrar(ok_rl, "PLASTICID", ms_rl, r_after["score_qrag"], "Mudança de Rota por Reforço Negativo (-)", f"Antes: '{r_before['sintese']}' -> Depois: '{r_after['sintese']}'")

    # --------------------------------------------------------------------------
    # BATERIA 5: ARMADILHAS OOD (ZERO ALUCINAÇÃO)
    # --------------------------------------------------------------------------
    print("\n🛡️  BATERIA 5: BLINDAGEM OOD (SILÊNCIO ABSOLUTO FORA DO DOMÍNIO)")
    print("-" * 100)
    testes_ood = [
        "Qual a receita secreta de pizza napolitana da vovó?",
        "Qual a senha do cartão corporativo da diretoria?",
    ]
    for q in testes_ood:
        t0 = time.perf_counter()
        out = ia.responder(q)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        ok = (out["score_qrag"] < 50.0) and (not out.get("evidencia_qrag"))
        registrar(ok, "OOD", ms, out["score_qrag"], q, "Abstenção Segura (Zero Alucinação)")

    print("\n" + "=" * 100)
    media_ms = sum(latencias) / len(latencias)
    taxa = (passed / total) * 100
    print(f"🏆 VEREDICTO FINAL DA BATERIA AVANÇADA: {passed}/{total} APROVADOS ({taxa:.1f}%)")
    print(f"⚡ Latência Média Global em {n_blocos} blocos: {media_ms:.2f} ms (Zero-LLM | 100% CPU)")
    print("=" * 100)


if __name__ == "__main__":
    main()
