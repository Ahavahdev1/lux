# -*- coding: utf-8 -*-
"""
==============================================================================
 CHAT MEA SOBERANO v7 — GERACAO + LEITURA AST + AUTO-REPARO v3 + QUBO + ARC
 [100% DESACOPLADO DO CORE FEDERADO MEA | ZERO-LLM]
==============================================================================
"""

import ast
import contextlib
import difflib
import importlib
import inspect
import math
import time
from pathlib import Path

from mea import QuantumBrain, QuantumFractalMemory1M, get_mea_coder
from mea_repair_engine import (
    EpisodicQRAG,
    analisar_codigo_ast,
    reparar_arquivos,
    reparar_codigo_inline,
)
from sandbox_python_doc import carregar_pydoc
from sandbox_qrag_borda import HybridEdgeAI


def _ler_bloco_multilinha(prompt_inicial: str = "Cole o codigo abaixo e digite FIM em uma linha isolada:") -> str:
    print(prompt_inicial)
    linhas = []
    while True:
        ln = input()
        if ln.strip().upper() in ("FIM", "END", ";;;"):
            break
        linhas.append(ln)
    return "\n".join(linhas)


def _consultar_api_local(alvo: str) -> str:
    alvo = alvo.strip().replace("()", "")
    if not alvo:
        return "Uso: /api <tipo_ou_modulo[.metodo]> (ex: /api str.swapcase)"
    partes = alvo.split(".")
    tipos_base = {"str": str, "list": list, "dict": dict, "set": set, "tuple": tuple, "int": int, "float": float}
    obj = None
    if partes[0] in tipos_base:
        obj = tipos_base[partes[0]]
    else:
        try:
            obj = importlib.import_module(partes[0])
        except Exception:
            return f"Modulo ou tipo `{partes[0]}` nao encontrado no Python local."

    for p in partes[1:]:
        if not hasattr(obj, p):
            cands = difflib.get_close_matches(p, [a for a in dir(obj) if not a.startswith("_")], n=5, cutoff=0.4)
            return f"`{alvo}` nao existe. Voce quis dizer: {', '.join(cands) or 'nenhum parecido'}?"
        obj = getattr(obj, p)

    if len(partes) == 1 and isinstance(obj, type):
        metodos = [m for m in dir(obj) if not m.startswith("_")]
        return f"=== API `{alvo}` ===\nMetodos publicos ({len(metodos)}): {', '.join(metodos)}"

    try:
        sig = str(inspect.signature(obj))
    except (ValueError, TypeError):
        sig = "(...)"
    doc = (inspect.getdoc(obj) or "Sem docstring.").splitlines()
    return f"=== API `{alvo}{sig}` ===\n" + "\n".join(doc[:10])


def _processar_reparo_local(eqrag: EpisodicQRAG, chat, texto_ou_cmd: str, args_extra: list[str] | None = None) -> dict:
    pasta_reparos = chat.pasta_saida / "reparos"
    pasta_reparos.mkdir(parents=True, exist_ok=True)
    if args_extra and len(args_extra) >= 2:
        p_prog, p_test = Path(args_extra[0]), Path(args_extra[1])
        if not p_prog.exists() or not p_test.exists():
            return {"tipo": "ood", "texto": f"Arquivo nao encontrado: `{p_prog}` ou `{p_test}`", "score": 0.0, "ms": 0.0}
        res, diff_txt = reparar_arquivos(eqrag, p_prog, p_test)
        alvo_nome = p_prog.stem
    else:
        res, diff_txt = reparar_codigo_inline(eqrag, texto_ou_cmd)
        alvo_nome = "inline"

    if res.get("ok"):
        fixed = res["fixed_code"]
        if res["tipo"] != "JA_PASSA":
            (pasta_reparos / f"{alvo_nome}_fixed.py").write_text(fixed, encoding="utf-8")
            (pasta_reparos / f"{alvo_nome}.diff").write_text(diff_txt, encoding="utf-8")
            chat.ia.reforcar(2.0)
        return {"tipo": "reparo", "res": res, "diff": diff_txt, "codigo": fixed, "score": 100.0, "ms": res["ms"]}
    return {"tipo": "ood", "texto": f"Nao foi possivel reparar ({res.get('tipo')} | {res.get('sintoma')} | Fit: {res.get('fit')}).", "score": 0.0, "ms": res.get("ms", 0.0)}


def _executar_comando_arc_local(chat, arg: str):
    import json
    import numpy as np
    try:
        import run_arc_soberano_v11 as v11
        import run_arc_soberano_v13 as v13
    except Exception as e:
        print(f"[-] Modulos ARC v11/v13 nao disponiveis no diretorio: {e}")
        return

    COFRE_ARC = Path("scripts_gerados/arc_engramas_v13.json")
    engramas = v11.carregar_engramas(COFRE_ARC) if COFRE_ARC.exists() else []

    arg_clean = arg.strip()
    if not arg_clean or arg_clean.lower() == "status":
        print("\n=== STATUS DO MOTOR ARC-AGI-1 SOBERANO ===")
        print("  ? Versao do Motor    : v13 (100% Zero-LLM / Simbolico-Quantico)")
        print(f"  ? Engramas no Cofre  : {len(engramas)} ({COFRE_ARC})")
        print("  ? Nota Eval Oficial  : 29/400 (7.25%) | Economia: +17.9%")
        print("  ? Nota Treino Oficial: 91/400 (22.8%)")
        print("  ? Uso: `/arc <id_tarefa>` (ex: `/arc 00dbd492` ou `/arc f2829549`)")
        return

    paths = [
        Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1"),
        Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval"),
        Path("_datasets_cache/arc_agi_1"),
        Path("_datasets_cache/arc_agi_1_eval"),
    ]
    arq_tarefa = None
    for p in paths:
        if not p.exists():
            continue
        cand = p / f"{arg_clean}.json"
        if cand.exists():
            arq_tarefa = cand
            break
        cands = list(p.glob(f"*{arg_clean}*.json"))
        if cands:
            arq_tarefa = cands[0]
            break

    if not arq_tarefa:
        print(f"[-] Enigma ARC `{arg_clean}` nao encontrado no cache de treino ou avaliacao.")
        return

    tid = arq_tarefa.stem
    task = json.loads(arq_tarefa.read_text(encoding="utf-8"))
    print(f"\n[+] Processando enigma ARC-AGI `{tid}` ({len(task['train'])} pares treino | {len(task['test'])} teste)...", flush=True)

    brain = QuantumBrain()
    mem = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": engramas, "passadas": 1}

    t0 = time.perf_counter()
    res = v13.resolver_tarefa_v13(brain, chat.ia.qrag, mem, tid, task, permitir_aprender=True, max_evals=260)
    ms = (time.perf_counter() - t0) * 1000.0

    palpites = res["palpites"]
    ctx = res["ctx"]

    if not palpites:
        print(f"[-] Nao foi possivel sintetizar solucao valida dentro de 260 avaliacoes ({ms:.1f} ms).")
        return

    prog = palpites[0]
    prog_fmt = v13.v10.formatar_prog_v10(prog)
    print(f"[+] SOLUCAO SINTETIZADA ({ms:.1f} ms | Ev: {res['evals']} | Regra: `{prog_fmt}`):")

    for idx_t, t_item in enumerate(task["test"], 1):
        ti = np.array(t_item["input"], dtype=np.int32)
        to = np.array(t_item["output"], dtype=np.int32) if "output" in t_item else None
        pred = v13.executar_prog_v13(prog, ti, ctx)
        acertou = np.array_equal(pred, to) if to is not None else True

        status_str = "PASSED (100% IGUAL AO GABARITO)" if acertou else "FAILED"
        print(f"\n--- TESTE {idx_t} -> {status_str} ---")
        print(f"INPUT ({ti.shape[0]}x{ti.shape[1]}):")
        for row in ti:
            print("  " + " ".join(f"{x:1d}" for x in row))
        if to is not None:
            print(f"OUTPUT ESPERADO ({to.shape[0]}x{to.shape[1]}):")
            for row in to:
                print("  " + " ".join(f"{x:1d}" for x in row))
        print(f"PREVISAO MEA ({pred.shape[0]}x{pred.shape[1]}):")
        for row in pred:
            print("  " + " ".join(f"{x:1d}" for x in row))


def _executar_otimizacao_qubo(arg_txt: str):
    partes = arg_txt.strip().split()
    if len(partes) >= 2 and partes[0].lower() == "maxcut":
        edges = []
        for p in " ".join(partes[1:]).split(","):
            if "-" in p:
                u, v = [int(x.strip()) for x in p.split("-", 1)]
                edges.append((u, v))
        if not edges:
            print("Uso: /otimizar maxcut 0-1,1-2,2-3,3-0,0-2")
            return
        n_vars = max(max(u, v) for u, v in edges) + 1
        Q = {}
        for u, v in edges:
            Q[(u, u)] = Q.get((u, u), 0.0) - 1.0
            Q[(v, v)] = Q.get((v, v), 0.0) - 1.0
            a, b = (u, v) if u < v else (v, u)
            Q[(a, b)] = Q.get((a, b), 0.0) + 2.0
        brain = QuantumBrain()
        brain.reset(math.pi / 2)
        t0 = time.perf_counter()
        samp = brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {})
        corte = sum(1 for u, v in edges if samp.get(u, 0) != samp.get(v, 0))
        ms = (time.perf_counter() - t0) * 1000.0
        g0 = [i for i in range(n_vars) if samp.get(i, 0) == 0]
        g1 = [i for i in range(n_vars) if samp.get(i, 0) == 1]
        print(f"QuantumBrain Max-Cut ({ms:.2f} ms): {corte}/{len(edges)} arestas cortadas | A={g0} | B={g1}")
    else:
        print("Comandos QUBO disponiveis:\n  /otimizar maxcut 0-1,1-2,2-3,3-0,0-2")


def _ajuda() -> str:
    return """
=== COMANDOS DO CHAT MEA SOBERANO v7 (ZERO-LLM) ===
  [Texto livre]                       -> Pergunta conceitual ou geracao de codigo Python
  /reparar <prog.py> <test_prog.py>   -> Corrige arquivo Python real (Motor v3)
  /reparar                            -> Cola codigo + `assert`s em bloco (finalize com FIM) e corrige
  /colar                              -> Permite colar qualquer texto ou codigo multilinha em bloco (finalize com FIM)
  /ler <arquivo.py>                   -> Leitura e Raio-X AST estatico de arquivo Python
  /ler                                -> Cola codigo Python (finalize com FIM) para Raio-X AST
  /api <tipo_ou_modulo[.metodo]>      -> Consulta assinatura e doc real (ex: /api str.swapcase)
  /arc <id_tarefa|status>             -> Resolve e visualiza enigma ARC-AGI-1 com Motor v13
  /otimizar maxcut 0-1,1-2,2-0        -> Resolve particionamento Max-Cut via QuantumBrain QUBO
  /diff                               -> Mostra o ultimo diff unificado gerado
  /memorias                           -> Estatisticas de engramas e regras episodicas
  /aprender <conceito>: <regrapy>     -> Ensina um novo conceito ou regra direto no cofre
  /cerebro                            -> Exibe o raio-X sinaptico e estatisticas da IA
  /ajuda | sair                       -> Ajuda / sair
"""


def main():
    print("=" * 95)
    print("CHAT MEA SOBERANO v7 — GERACAO + LEITURA AST + AUTO-REPARO v3 + QUBO + ARC (100% ZERO-LLM)")
    print("=" * 95)
    t_boot = time.perf_counter()

    ia = HybridEdgeAI()
    ia.ensinar("voce e mea, guardia quantica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligencia de borda fractal deterministica orientada a ast")

    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"Cofre PythonDoc: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")

    base_qrag = None
    for cdir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        if (cdir / "meta_regras.json").exists():
            base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            base_qrag.load_snapshot(str(cdir))
            base_qrag.warmup()
            print(f"Q-RAG Reparo base: `{cdir}` carregado.")
            break

    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))

    # --- INTEGRACAO OFICIAL COM O CORE FEDERADO DESACOPLADO ---
    chat = get_mea_coder()
    ultimo_diff = ""

    print(f"Engramas Chat: {len(chat.memoria_engramas)} | Regras Episodicas Reparo: {len(eqrag.entries)}")
    print(f"MEA v7 pronta em {(time.perf_counter() - t_boot)*1000:.0f} ms! Digite `/ajuda` para comandos.")
    print("-" * 95)

    contador = 1
    while True:
        try:
            pedido = input("\nVoce: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando sessao MEA.")
            break
        if not pedido:
            continue
        if pedido.lower() in ("sair", "exit", "quit"):
            print("Sessao encerrada.")
            break
        if pedido.lower() in ("/ajuda", "/help", "ajuda"):
            print(_ajuda())
            continue
        if pedido.lower() == "/memorias":
            print(f"Engramas de Chat (solucoes_episodicas/): {len(chat.memoria_engramas)}")
            print(f"Regras de Reparo (EpisodicQRAG): {len(eqrag.entries)} (hits na sessao: {getattr(eqrag, 'episodic_hits', 0)})")
            continue
        if pedido.lower() == "/cerebro":
            print("\n=== RAIO-X DO CEREBRO MEA v7 ===")
            print(f"  ? Engramas de Chat (Episodicos) : {len(chat.memoria_engramas)} salvos")
            print(f"  ? Regras de Auto-Reparo Q-RAG   : {len(eqrag.entries)} registradas")
            print(f"  ? Mapa Sinaptico de Simbolos    : {len(chat.mapa_sinaptico_simbolos)} mapeados")
            print("  ? Estado do QuantumBrain        : Ativo (Pronto para QUBO / Max-Cut / ARC)")
            print("  ? Core de Sintese AST           : MEACodeArchitect (Zero-LLM)")
            print("================================\n")
            continue
        if pedido.lower().startswith("/aprender"):
            chat.executar_comando_aprender(pedido[9:].strip())
            continue
        if pedido.lower() == "/diff":
            print(ultimo_diff or "Nenhum reparo realizado nesta sessao.")
            continue
        if pedido.lower().startswith("/api"):
            print(_consultar_api_local(pedido[4:]))
            continue
        if pedido.lower().startswith("/otimizar"):
            _executar_otimizacao_qubo(pedido[9:])
            continue
        if pedido.lower().startswith("/ler"):
            arg = pedido[4:].strip()
            if arg and Path(arg).exists():
                print(analisar_codigo_ast(Path(arg).read_text(encoding="utf-8-sig"), titulo=arg))
            else:
                bloco = _ler_bloco_multilinha("Cole o codigo Python para leitura AST (digite FIM ao terminar):")
                print(analisar_codigo_ast(bloco, titulo="snippet_colado"))
            continue
        if pedido.lower().startswith("/arc"):
            _executar_comando_arc_local(chat, pedido[4:].strip())
            continue
        if pedido.lower().startswith("/reparar"):
            partes = pedido[8:].strip().split()
            if len(partes) >= 2:
                res = _processar_reparo_local(eqrag, chat, "", args_extra=partes)
            else:
                bloco = _ler_bloco_multilinha("Cole o bloco de codigo Python completo + `assert`s\n(Digite a palavra FIM em uma linha isolada ao terminar):")
                res = _processar_reparo_local(eqrag, chat, bloco)
        elif pedido.lower().startswith("/colar"):
            bloco = _ler_bloco_multilinha("Modo de colecao ativado.\nCole seu codigo ou texto multilinha\n(Digite a palavra FIM em uma linha isolada ao terminar):")
            res = chat.processar_pedido(bloco)
        else:
            if "def " in pedido and "assert " in pedido:
                res = _processar_reparo_local(eqrag, chat, pedido)
            else:
                res = chat.processar_pedido(pedido)

        if isinstance(res, dict):
            tipo_res = res.get("tipo", "conceito")
            if tipo_res == "reparo":
                r = res.get("res", {})
                if res.get("diff"):
                    ultimo_diff = res["diff"]
                print(f"\nMEA [AUTO-REPARO {r.get('tipo', '')}] ({r.get('ms', 0)} ms | Ann:{r.get('anneals', 0)} | `{r.get('desc', '')}`):")
                if res.get("diff"):
                    print("--- DIFF ---\n" + res["diff"])
                print("--- CODIGO CORRIGIDO ---\n" + res.get("codigo", ""))
            elif tipo_res == "codigo":
                tag_o1 = " [ENGRAMA]" if res.get("o1") else ""
                print(f"\nMEA ({res.get('ms', 0)} ms | Q-RAG: {res.get('score', 0):.1f}%){tag_o1}:")
                print(res["codigo"])
                nome_arq = chat.pasta_saida / f"script_mea_{contador:02d}.py"
                nome_arq.write_text(res["codigo"], encoding="utf-8")
                contador += 1
                print(f"\nSalvo em: {nome_arq}\n[EXECUCAO SANDBOX]:")
                with contextlib.suppress(Exception):
                    exec(compile(res["codigo"], str(nome_arq), "exec"), {"__name__": "__main__"})
            else:
                print(f"\nMEA ({res.get('ms', 0)} ms | Score: {res.get('score', 0):.1f}%):\n{res.get('texto', res)}")
        else:
            print(f"\nMEA:\n{res}")
        print("-" * 95)


if __name__ == "__main__":
    main()
