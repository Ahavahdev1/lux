# -*- coding: utf-8 -*-
"""
EXPERIMENTO DE TRANSPLANTE DE MEMORIA TRANS-DIRETORIO (100% ZERO-LLM)
C:\MEA_Soberano_Clean assimila engramas e Q-RAG de C:\MEA_Web_Qrag
Avalia o impacto em tarefas ineditas (20..59) sem treino local prévio.
"""

import copy
import inspect
import json
import math
import os
import re
import time
from collections import Counter
from pathlib import Path

import numpy as np
import mea
from mea import QuantumBrain, QuantumFractalMemory1M
from validar_arc_soberano_atual import (
    PRIMITIVAS,
    avaliar,
    carregar_tarefas,
    induzir_contexto_pares,
    sig_task,
)

DIR_ORIGEM = Path(r"C:\MEA_Web_Qrag")
ARQ_MEM_ORIGEM = DIR_ORIGEM / "mea_arc_brain_mem_v4.json"
CACHE_QRAG_ORIGEM = DIR_ORIGEM / "_mea_arc_qrag_cache_v4"


def auditar_engramas_importados():
    print("=" * 94)
    print("1. RAIO-X DOS ENGRAMAS A SEREM TRANSPLANTADOS DE C:\\MEA_Web_Qrag")
    print("=" * 94)
    if not ARQ_MEM_ORIGEM.exists():
        raise FileNotFoundError(f"Arquivo de memoria nao encontrado: {ARQ_MEM_ORIGEM}")
    if not CACHE_QRAG_ORIGEM.exists():
        raise FileNotFoundError(f"Cache Q-RAG nao encontrado: {CACHE_QRAG_ORIGEM}")

    mem_bruta = json.loads(ARQ_MEM_ORIGEM.read_text(encoding="utf-8"))
    bandit = mem_bruta.get("bandit", {})
    pairs = mem_bruta.get("pairs", {})
    macros = mem_bruta.get("macros", [])
    partials = mem_bruta.get("partials", {})
    passadas = mem_bruta.get("passadas", 0)

    print(f"• Origem da Memoria    : {ARQ_MEM_ORIGEM} ({ARQ_MEM_ORIGEM.stat().st_size:,} bytes)")
    print(f"• Passadas registradas : {passadas}")
    print(f"• Assinaturas no Bandit: {len(bandit)} categorias contextuais")
    print(f"• Afinidades de Pares  : {len(pairs)} pares (op1 -> op2)")
    print(f"• Macros Aprendidas    : {len(macros)}")
    print(f"• Parciais Guardados   : {len(partials)}")

    # Carrega snapshot Q-RAG temporario para inspecionar
    q_insp = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    q_insp.load_snapshot(str(CACHE_QRAG_ORIGEM))
    n_docs = q_insp._n_docs
    cats = Counter(q_insp._cats[:n_docs])
    print(f"• Snapshot Q-RAG 1M    : {CACHE_QRAG_ORIGEM} ({n_docs} documentos | Categorias: {dict(cats)})")
    return mem_bruta


def rodar_tarefas_com_memoria(
    tarefas: list[tuple[str, dict]],
    brain: QuantumBrain,
    qrag: QuantumFractalMemory1M,
    mem: dict,
    label: str,
    max_evals: int = 120,
) -> dict:
    t0_all = time.perf_counter()
    nomes = list(PRIMITIVAS.keys())
    n = len(nomes)
    bandit = mem.get("bandit", {})
    pairs = mem.get("pairs", {})
    resolvidas = {}
    falsos_pos = 0

    print("\n" + "=" * 94)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | PARES={len(pairs)})")
    print("=" * 94, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        brain.reset(math.pi / 2)
        pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
        ctx = induzir_contexto_pares(pares)
        sig = sig_task(task)

        # Consulta Q-RAG (usa chamada segura compativel)
        sig_rec = inspect.signature(qrag.recall)
        kw_rec = {"top_k": 16}
        if "category_boosts" in sig_rec.parameters:
            kw_rec["category_boosts"] = {"arc_solved": 1.6, "arc_dream": 0.4}
        if "exact_tokens" in sig_rec.parameters:
            kw_rec["exact_tokens"] = True

        hits = qrag.recall(sig, **kw_rec) if qrag._n_docs > 0 else []
        bonus_qrag = {}
        for h in hits:
            peso = 1.6 if h.get("category") == "arc_solved" else 0.4
            ress = (float(h.get("quantum_resonance", 0.0)) / 100.0) * peso
            for op in re.findall(r"\|\|OP=([^|]+)\|\|", str(h.get("content", ""))):
                bonus_qrag[op] = max(bonus_qrag.get(op, 0.0), ress)

        # Matriz QUBO com priors assimilados do Bandit e Q-RAG
        Q = {}
        for i, nm in enumerate(nomes):
            st = bandit.get(sig, {}).get(nm, {"w": 0.0, "t": 0, "wins": 0.0, "tries": 0})
            w = st.get("wins", st.get("w", 0.0))
            t_cnt = st.get("tries", st.get("t", 0))
            ucb = (w + 0.25) / (t_cnt + 1.5)
            e = -1.5 - 2.5 * bonus_qrag.get(nm, 0.0) - 2.0 * ucb
            if "arc_same_shape" in sig and nm in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "apply_color_map"):
                e -= 0.5
            Q[(i, i)] = round(e, 4)

        for i in range(n):
            for j in range(i + 1, n):
                Q[(i, j)] = 25.0

        palpite = None
        ev = 0
        beam = []
        testados = set()

        # 1. Busca 1-Step via QuantumBrain / Annealer
        for _ in range(5):
            if ev >= max_evals: break
            res_qb = brain.otimizar_combinatorio(Q, n_vars=n)
            ativos = [i for i, v in res_qb.get("sample", {}).items() if v == 1 and i < n]
            for i in ativos:
                if i in testados or ev >= max_evals:
                    Q[(i, i)] += 16.0
                    continue
                ev += 1
                testados.add(i)
                nm = nomes[i]
                fn = PRIMITIVAS[nm][0]
                ok_tr, fit = avaliar(pares, [fn], ctx)
                beam.append((fit, i))
                if ok_tr:
                    palpite = (nm, [fn])
                    break
                Q[(i, i)] += 16.0
            if palpite:
                break

        # 2. Varredura dos restantes por ordem de atratividade
        if not palpite and ev < max_evals:
            for i in sorted([k for k in range(n) if k not in testados], key=lambda k: Q[(k, k)]):
                if ev >= max_evals: break
                ev += 1
                testados.add(i)
                nm = nomes[i]
                fn = PRIMITIVAS[nm][0]
                ok_tr, fit = avaliar(pares, [fn], ctx)
                beam.append((fit, i))
                if ok_tr:
                    palpite = (nm, [fn])
                    break

        # 3. Composicao 2-Passos guiada por 'pairs' assimilados da outra MEA!
        if not palpite and ev < max_evals and beam:
            beam.sort(reverse=True)
            for _, i in beam[:6]:
                ni = nomes[i]
                # Ordena o segundo operador pela afinidade aprendida no outro diretorio!
                js = sorted(
                    [j for j in range(n) if j != i],
                    key=lambda j: (
                        pairs.get(f"{ni}->{nomes[j]}", {"score": 0.0})["score"],
                        -Q[(j, j)],
                    ),
                    reverse=True,
                )
                for j in js:
                    if ev >= max_evals: break
                    ev += 1
                    nj = nomes[j]
                    fn_i = PRIMITIVAS[ni][0]
                    fn_j = PRIMITIVAS[nj][0]
                    ok_tr, _ = avaliar(pares, [fn_i, fn_j], ctx)
                    if ok_tr:
                        palpite = (f"{ni}->{nj}", [fn_i, fn_j])
                        break
                if palpite:
                    break

        ms = (time.perf_counter() - t0) * 1000.0

        # Verificacao cega contra o gabarito de teste
        ok_test = False
        if palpite:
            fns = palpite[1]
            ok_all = True
            for t_item in task["test"]:
                ti = np.array(t_item["input"], dtype=np.int32)
                to = np.array(t_item["output"], dtype=np.int32)
                pred = ti.copy()
                for f in fns:
                    pred = f(pred, ctx)
                if not np.array_equal(pred, to):
                    ok_all = False
                    break
            ok_test = ok_all
            if ok_test:
                resolvidas[tid] = (ev, ms, palpite[0])
                print(f"[{idx:02d}/{len(tarefas)}] [ARC/{tid}] OK P@1 | {ms:5.1f} ms | Ev:{ev:2d} | `{palpite[0]}`", flush=True)
            else:
                falsos_pos += 1

    dur = time.perf_counter() - t0_all
    print(f"[{label}] Resolvidas: {len(resolvidas)}/{len(tarefas)} ({len(resolvidas)/len(tarefas)*100:5.1f}%) | FalsosPos: {falsos_pos} | Tempo: {dur:.1f}s", flush=True)
    return {"resolvidas": resolvidas, "sec": dur, "fp": falsos_pos}


def main():
    mem_engramas = auditar_engramas_importados()
    tarefas_100 = carregar_tarefas(100)

    # Conjunto de Teste: Tarefas 20..59 (40 tarefas nunca vistas)
    split_teste_inedito = tarefas_100[20:60]
    brain = QuantumBrain()

    # ==========================================================================
    # BRACO A: MEA FRIA (TABULA RASA EM C:\MEA_Soberano_Clean)
    # ==========================================================================
    mem_fria = {"bandit": {}, "pairs": {}, "macros": []}
    qrag_fria = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = rodar_tarefas_com_memoria(
        split_teste_inedito, brain, qrag_fria, mem_fria,
        "BRACO A: MEA FRIA EM SOBERANO_CLEAN (SEM MEMORIA)", max_evals=120
    )

    # ==========================================================================
    # BRACO B: MEA TRANSPLANTADA (COM ENGRAMAS DE C:\MEA_Web_Qrag)
    # ==========================================================================
    mem_transplantada = copy.deepcopy(mem_engramas)
    qrag_transplantada = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag_transplantada.load_snapshot(str(CACHE_QRAG_ORIGEM))
    res_transp = rodar_tarefas_com_memoria(
        split_teste_inedito, brain, qrag_transplantada, mem_transplantada,
        "BRACO B: MEA TRANSPLANTADA (COM ENGRAMAS DE MEA_Web_Qrag)", max_evals=120
    )

    # ==========================================================================
    # COMPARATIVO FINAL E RELATORIO DE TRANSFERENCIA
    # ==========================================================================
    rf = res_fria["resolvidas"]
    rt = res_transp["resolvidas"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))

    print("\n" + "=" * 94)
    print("RELATORIO DO EXPERIMENTO: TRANSFERENCIA DE CONHECIMENTO TRANS-DIRETORIO")
    print("=" * 94)
    print(f"Tarefas Testadas (Inéditas) : 40 (Índices 20..59)")
    print(f"MEA Fria (Tabula Rasa)      : {len(rf):2d}/40 ({len(rf)/40*100:5.1f}%) | Tempo: {res_fria['sec']:.1f}s")
    print(f"MEA com Memória Transplantada: {len(rt):2d}/40 ({len(rt)/40*100:5.1f}%) | Tempo: {res_transp['sec']:.1f}s")

    if comuns:
        evs_f = [rf[t][0] for t in comuns]
        evs_t = [rt[t][0] for t in comuns]
        ms_f = [rf[t][1] for t in comuns]
        ms_t = [rt[t][1] for t in comuns]
        vitorias_ev = sum(1 for t in comuns if rt[t][0] < rf[t][0])
        empates_ev = sum(1 for t in comuns if rt[t][0] == rf[t][0])
        derrotas_ev = sum(1 for t in comuns if rt[t][0] > rf[t][0])
        econ_ev = (1.0 - (sum(evs_t) / max(1, sum(evs_f)))) * 100.0

        print(f"\nComparação Pareada nas {len(comuns)} Tarefas Resolvidas por Ambas:")
        print(f"  • Avaliações (Ev) : Fria média = {np.mean(evs_f):.1f} | Transplantada média = {np.mean(evs_t):.1f} (Economia de busca: {econ_ev:+.1f}%)")
        print(f"  • Latência  (ms)  : Fria média = {np.mean(ms_f):.1f} ms | Transplantada média = {np.mean(ms_t):.1f} ms")
        print(f"  • Duelo de Busca  : Transplantada mais rápida = {vitorias_ev} | Empate = {empates_ev} | Fria mais rápida = {derrotas_ev}")

    novas = sorted(set(rt.keys()) - set(rf.keys()))
    if novas:
        print(f"\nTarefas resolvidas EXCLUSIVAMENTE pela MEA Transplantada ({len(novas)}):")
        for tid in novas:
            ev, ms, prog = rt[tid]
            print(f"  • [ARC/{tid}] `{prog}` | {ms:.1f} ms | Ev: {ev}")

    print("=" * 94)


if __name__ == "__main__":
    main()