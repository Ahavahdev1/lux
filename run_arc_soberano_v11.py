# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v11 — 100% ZERO-LLM
DSL v9 Congelada + LOO em Residuo + Schemas N-Passos + Engramas Garantidos no Depth 3 + Cofre Persistente
"""

import json
import math
import time
from collections import Counter
from pathlib import Path

import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v10 as v10

ENGRAM_VAULT_PATH = Path("scripts_gerados/arc_engramas_v11.json")


def salvar_engramas(engramas: list, path: Path = ENGRAM_VAULT_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    serial = []
    for e in engramas:
        serial.append({
            "origem": e["origem"],
            "regime": e["regime"],
            "schema": e["schema"],
            "wins": e.get("wins", 1),
            "tries": e.get("tries", 1),
            "score": round(e.get("score", 2.0), 3),
            "sig": e["sig"],
        })
    path.write_text(json.dumps(serial, indent=2, ensure_ascii=False), encoding="utf-8")


def _tuplify(x):
    return tuple(_tuplify(i) for i in x) if isinstance(x, list) else x


def carregar_engramas(path: Path = ENGRAM_VAULT_PATH) -> list:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        for e in raw:
            e["schema"] = _tuplify(e["schema"])
        return raw
    except Exception:
        return []


def _tem_residuo_literal(prog) -> bool:
    if isinstance(prog, tuple) and len(prog) >= 2:
        if str(prog[0]).startswith("RESIDUE_"):
            return True
        if prog[0] == "SEQ":
            return any(_tem_residuo_literal(s) for s in prog[1:])
    return False


def _loo_residuo_valido(prog, pares_io: list, ctx: dict) -> bool:
    # Valida passos RESIDUE_CMAP / RESIDUE_OBJ por Leave-One-Out quando >= 3 pares
    if len(pares_io) < 3 or not (isinstance(prog, tuple) and prog[0] == "SEQ"):
        return True
    last = prog[-1]
    if not (isinstance(last, tuple) and last[0] in ("RESIDUE_CMAP", "RESIDUE_OBJ")):
        return True
    prefix = prog[1] if len(prog) == 3 else ("SEQ",) + prog[1:-1]
    try:
        preds_pre = [v10.executar_prog_v10(prefix, gi, ctx) for gi, _ in pares_io]
    except Exception:
        return False

    if last[0] == "RESIDUE_CMAP":
        for hold in range(len(pares_io)):
            sub_p = [preds_pre[j] for j in range(len(pares_io)) if j != hold]
            sub_g = [pares_io[j][1] for j in range(len(pares_io)) if j != hold]
            cm = v10._induzir_cmap_residuo(sub_p, sub_g)
            if cm is None:
                return False
            pred_h = v10.executar_prog_v10(cm, preds_pre[hold], ctx)
            if not np.array_equal(pred_h, pares_io[hold][1]):
                return False
        return True

    if last[0] == "RESIDUE_OBJ":
        ew_req, feat_req, _ = last[1]
        for hold in range(len(pares_io)):
            sub_res = [(preds_pre[j], pares_io[j][1]) for j in range(len(pares_io)) if j != hold]
            rs = v9._induzir_regras_objetos(sub_res)
            match = [r for r in rs if r[0] == ew_req and r[1] == feat_req]
            if not match:
                return False
            r_sub = ("RESIDUE_OBJ", (match[0][0], match[0][1], tuple(sorted(match[0][2].items()))))
            pred_h = v10.executar_prog_v10(r_sub, preds_pre[hold], ctx)
            if not np.array_equal(pred_h, pares_io[hold][1]):
                return False
        return True
    return True


def _converter_para_schema(prog):
    if not (isinstance(prog, tuple) and prog[0] == "SEQ"):
        return prog
    steps = prog[1:]
    if any(_tem_residuo_literal(s) for s in steps[:-1]):
        return None  # Nao abstrai passo intermediario com dicionario literal
    s_last = steps[-1]
    prefix = steps[0] if len(steps) == 2 else ("SEQ",) + steps[:-1]
    if isinstance(s_last, tuple):
        if s_last[0] == "RESIDUE_CMAP": return ("SCHEMA", prefix, "AUTO_CMAP")
        if s_last[0] == "RESIDUE_OBJ": return ("SCHEMA", prefix, "AUTO_OBJ")
        if s_last[0] == "RESIDUE_SHIFT": return ("SCHEMA", prefix, "AUTO_SHIFT")
        if s_last[0] == "RESIDUE_SHRINK_OBJ": return ("SCHEMA", prefix, "AUTO_SHRINK_OBJ")
        if s_last[0] == "RESIDUE_CELL": return ("SCHEMA", prefix, "AUTO_CELL")
    return prog


def resolver_tarefa_v11(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 240) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = v9.induzir_contexto(pares)
    regime = ctx["regime"]
    sig = v9.assinatura_task(pares, ctx)
    sig_toks = set(sig.split())
    in_hash = v9._hash_grids([gi for gi, _ in pares])

    candidatos_validos, ev_p1, evals, testados = [], None, 0, set()
    estados_unicos = {}
    engram_states = []

    def _parar():
        if len(candidatos_validos) >= 2 or evals >= max_evals:
            return True
        if len(candidatos_validos) == 1:
            if permitir_aprender:
                return True
            if ev_p1 is not None and (evals - ev_p1) >= 6:
                return True
        return False

    def _registrar_preds(prog, preds, from_engram: bool = False):
        nonlocal evals, ev_p1
        if prog in testados or _parar():
            return False, 0.0, None
        evals += 1
        testados.add(prog)
        ok, fit = v9._avaliar_preds(preds, pares)
        if ok and _tem_residuo_literal(prog) and not _loo_residuo_valido(prog, pares, ctx):
            ok = False  # Rejeita overfit de residuo antes de aceitar!
        if fit > 0.02:
            sh = v9._hash_grids(preds)
            if sh != in_hash:
                ant = estados_unicos.get(sh)
                if ant is None or fit > ant[0]:
                    estados_unicos[sh] = (fit, prog, preds)
                if from_engram and fit >= 0.35:
                    engram_states.append((fit, prog, preds))
        if ok:
            candidatos_validos.append(prog)
            if ev_p1 is None:
                ev_p1 = evals
        return ok, fit, preds

    def _registrar_se_ok(prog, from_engram: bool = False):
        if prog in testados or _parar():
            return False, 0.0, None
        preds = []
        for gi, _ in pares:
            try:
                preds.append(v10.executar_prog_v10(prog, gi, ctx))
            except Exception:
                return False, 0.0, None
        return _registrar_preds(prog, preds, from_engram=from_engram)

    # 0. Verificadores & Regras Induzidas Deterministicas
    for ind_op in ("apply_obj_rule_0", "apply_obj_rule_1", "apply_shrink_obj_rule", "apply_shift_rule", "apply_slide_rule", "apply_cell_rule", "split_truth_table", "apply_color_map", "color_by_obj_size", "complete_sym_auto", "repair_periodic"):
        if _parar(): break
        if ind_op == "apply_obj_rule_0" and not ctx["obj_rules"]: continue
        if ind_op == "apply_obj_rule_1" and len(ctx["obj_rules"]) < 2: continue
        if ind_op == "apply_shrink_obj_rule" and not ctx["shrink_obj_rule"]: continue
        if ind_op == "apply_shift_rule" and not ctx["shift_rule"]: continue
        if ind_op == "apply_slide_rule" and not ctx["slide_rule"]: continue
        if ind_op == "apply_cell_rule" and not ctx["cell_rule"]: continue
        if ind_op == "split_truth_table" and not ctx["split_tt"]: continue
        if ind_op == "apply_color_map" and not ctx["color_map"]: continue
        if ind_op == "color_by_obj_size" and not ctx["size_palette"]: continue
        if ind_op in ("complete_sym_auto", "repair_periodic") and regime != "SAME_SHAPE": continue
        _registrar_se_ok(ind_op)

    # 1. Globais rapidas (limpas)
    if not _parar():
        glob_ops = v9.ops_globais_para_regime(regime)
        def _prior_limpo(nm):
            p = 0.0
            if nm == "upscale_k" and ctx["scale_factor"] != (1, 1): p += 12.0
            if (nm.startswith("downsample") or nm.startswith("blocks_")) and ctx["down_factor"] != (1, 1): p += 10.0
            if nm == "add_border_1px": p += 10.0
            if ctx["px_eq"] and nm in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "gravity_down", "gravity_up", "gravity_left", "gravity_right"):
                p += 4.0
            if ("div_h" in sig or "div_v" in sig) and (nm.startswith("split_") or nm.startswith("grid_cells_")):
                p += 3.0
            return p
        glob_ops.sort(key=_prior_limpo, reverse=True)
        for gnm in glob_ops:
            if _parar(): break
            if gnm in ("apply_color_map", "color_by_obj_size", "apply_cell_rule", "split_truth_table", "apply_shrink_obj_rule", "apply_shift_rule", "apply_slide_rule", "complete_sym_auto", "repair_periodic") or gnm.startswith("apply_obj_rule"): continue
            if (gnm.startswith("downsample_") or gnm.startswith("blocks_")) and ctx["down_factor"] == (1, 1): continue
            if gnm == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
            if gnm.startswith("color_rank_bar") and not all(go.shape[0] == 1 or go.shape[1] == 1 for _, go in pares): continue
            _registrar_se_ok(gnm)

    # 2. ENGRAMAS EPISODICOS ABSTRATOS (SEM SILENCIAMENTO PREMATURO!)
    if not _parar() and mem.get("engramas"):
        eng_cands = []
        for eng in mem["engramas"]:
            if eng["regime"] != regime: continue
            mt = set(eng["sig"].split())
            jacc = len(sig_toks & mt) / max(1, len(sig_toks | mt))
            if jacc >= 0.55:
                wr = (eng.get("wins", 1) + 0.5) / (eng.get("tries", 1) + 1.5)
                eng_cands.append((jacc * 2.5 + wr, jacc, eng))
        eng_cands.sort(key=lambda x: x[0], reverse=True)
        for _, jacc, eng in eng_cands[:14]:
            if _parar(): break
            prog_inst = v10._instanciar_schema(eng["schema"], pares, ctx) if eng["schema"][0] == "SCHEMA" else eng["schema"]
            if prog_inst is None: continue
            ok, _, _ = _registrar_se_ok(prog_inst, from_engram=True)
            if ok:
                eng["wins"] = eng.get("wins", 1) + 1
                eng["tries"] = eng.get("tries", 1) + 1
                eng["score"] = min(10.0, eng.get("score", 2.0) + 2.0)
            elif jacc >= 0.80:
                eng["tries"] = eng.get("tries", 1) + 1
                eng["score"] = max(0.0, eng.get("score", 2.0) - 0.2)

    # 3. QUBO Tabu guiado por Q-RAG (2x8)
    if not _parar() and regime in ("SAME_SHAPE", "SHRINK", "MIXED"):
        Q, bonus_atomos, bonus_seq = v9.montar_qubo_algebra(qrag, mem["bandit_tok"], mem["pairs"], sig, sig_toks, regime, ctx["is_erase"])
        for _ in range(2):
            if _parar(): break
            res_qb = brain.otimizar_combinatorio(Q, n_vars=v9.N_VARS_QUBO, adaptive=True, top_k=8)
            for cand in res_qb.get("candidates", [res_qb]):
                if _parar(): break
                pipe = v9.decodificar_sample(cand["sample"], regime, sig)
                ok, fit, _ = _registrar_se_ok(pipe)
                if not ok:
                    for s_idx, atom in enumerate(pipe):
                        if atom in v9.ESTAGIOS[s_idx]:
                            v = v9.OFFSETS[s_idx] + v9.ESTAGIOS[s_idx].index(atom)
                            Q[(v, v)] = Q.get((v, v), 0.0) + (0.45 if fit < 0.7 else 0.10)
                    brain.pulse(fit > 0.75, severity=0.2 if fit > 0.75 else 0.35)
    else:
        bonus_atomos, bonus_seq = {}, {}

    # 4. Beam Multi-Segmentador Intercalado (teto 48)
    if not _parar() and regime in ("SAME_SHAPE", "SHRINK", "MIXED"):
        can_default = "no_lugar" if regime == "SAME_SHAPE" else ("resumo_celulas" if ("div_h" in sig or "div_v" in sig) else "recortar_bbox")
        cans_list = ["apenas_selecionados", "no_lugar"] if ctx["is_erase"] else [can_default]
        segs_pref = ["cc4_cor", "cc8_cor", "pixels_isolados", "celulas_grade"] if ("div_h" in sig or "div_v" in sig) else ["cc4_cor", "cc8_cor", "pixels_isolados", "cc4_qualquer"]
        acts_beam = ("apagar", "preencher_bbox", "recolorir_fill", "noop") if ctx["is_erase"] else ("preencher_bbox", "preencher_furos", "recolorir_fill", "apagar", "sym_bbox_4way", "gravidade_down", "conectar_hv")
        evals_beam = 0
        for can_n in cans_list:
            for act_n in acts_beam:
                for sel_n in ("nao_singletons", "todos", "cor_dom", "cor_rara", "maior", "menor", "com_furos", "singletons"):
                    for seg_n in segs_pref:
                        if _parar() or evals_beam >= 48: break
                        prev_ev = evals
                        _registrar_se_ok((seg_n, sel_n, act_n, can_n))
                        evals_beam += (evals - prev_ev)
                    if _parar() or evals_beam >= 48: break
                if _parar() or evals_beam >= 48: break
            if _parar() or evals_beam >= 48: break

    # 5. REPARO POR RESIDUO + EXPANSAO GARANTIDA DE ENGRAMAS PARA DEPTH 3
    if not _parar():
        ordenados = sorted(estados_unicos.values(), key=lambda x: x[0], reverse=True)
        cands_d1 = ordenados[:7]
        progs_d1 = {x[1] for x in cands_d1}

        # Garante os melhores estados vindos de Engramas dentro de cands_d1!
        engram_states.sort(key=lambda x: x[0], reverse=True)
        for item in engram_states[:3]:
            if item[1] not in progs_d1:
                cands_d1.append(item); progs_d1.add(item[1])

        for item in ordenados[7:]:
            if len(cands_d1) >= 13: break
            if item[1] in ("rot90", "flip_h", "flip_v", "gravity_down", "apply_color_map") or (isinstance(item[1], tuple) and len(item[1]) == 4 and item[1][2] in ("apagar", "preencher_bbox")):
                if item[1] not in progs_d1:
                    cands_d1.append(item); progs_d1.add(item[1])
        if regime != "SAME_SHAPE":
            for pre_g in ("rot180", "rot90", "flip_h", "flip_v", "transpose", "apply_color_map"):
                if pre_g not in progs_d1:
                    if pre_g == "apply_color_map" and not ctx["color_map"]: continue
                    try:
                        pr = [v10.executar_prog_v10(pre_g, gi, ctx) for gi, _ in pares]
                        cands_d1.append((0.25, pre_g, pr)); progs_d1.add(pre_g)
                    except Exception:
                        pass

        seq_scores = mem.get("seq_pairs", {}).get(regime, {})
        d2_melhorados = []
        teto_d2 = max(evals + 15, max_evals - 45)
        for f1, p1, preds1 in cands_d1:
            if _parar() or evals >= teto_d2: break
            sintoma = v10._diagnosticar_sintoma(preds1, pares)
            reparos = v10._propor_reparos_por_sintoma(sintoma, preds1, pares, ctx)
            reparos_ord = sorted(
                reparos,
                key=lambda op2: (10.0 if isinstance(op2, tuple) and str(op2[0]).startswith("RESIDUE_") else 0.0)
                + seq_scores.get(f"{p1}->{op2}", 0.0) * 3.0
                + bonus_seq.get(f"{p1}->{op2}", 0.0) * 2.0,
                reverse=True,
            )
            for op2 in reparos_ord:
                if op2 == p1 or _parar() or evals >= teto_d2: break
                prog2 = ("SEQ", p1, op2) if not (isinstance(p1, tuple) and p1[0] == "SEQ") else ("SEQ",) + p1[1:] + (op2,)
                if prog2 in testados: continue
                preds2, ok_exec = [], True
                for g1 in preds1:
                    try: preds2.append(v10.executar_prog_v10(op2, g1, ctx))
                    except Exception: ok_exec = False; break
                if not ok_exec: continue
                ok2, f2, _ = _registrar_preds(prog2, preds2)
                if ok2: break
                if f2 > f1 + 0.02 and v9._hash_grids(preds2) != v9._hash_grids(preds1):
                    d2_melhorados.append((f2, prog2, preds2, op2))

        if not _parar() and d2_melhorados:
            d2_melhorados.sort(key=lambda x: x[0], reverse=True)
            for f2, prog2, preds2, last_op in d2_melhorados[:4]:
                if _parar(): break
                sint2 = v10._diagnosticar_sintoma(preds2, pares)
                reps3 = v10._propor_reparos_por_sintoma(sint2, preds2, pares, ctx)
                for op3 in reps3[:10]:
                    if op3 == last_op or _parar(): break
                    prog3 = ("SEQ",) + prog2[1:] + (op3,)
                    if prog3 in testados: continue
                    preds3, ok_exec = [], True
                    for g2 in preds2:
                        try: preds3.append(v10.executar_prog_v10(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec:
                        _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    # Consolidacao de Engramas Abstratos N-Passos (LOO obrigatorio)
    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                ok_sub, _ = v10.avaliar_prog_v10(prog_ok, sub_pares, ctx)
                if not ok_sub: passou_loo = False; break

        if passou_loo:
            qrag.deactivate_prefix(f"arc_{tid}")
            if isinstance(prog_ok, str):
                tags = f"||GLOB={prog_ok}||"; atoms = [prog_ok]
            elif isinstance(prog_ok, tuple) and len(prog_ok) == 4 and prog_ok[0] != "SEQ":
                tags = f"||SEG={prog_ok[0]}|| ||SEL={prog_ok[1]}|| ||ACT={prog_ok[2]}|| ||CAN={prog_ok[3]}||"; atoms = list(prog_ok)
                if not any(e["schema"] == prog_ok for e in mem["engramas"]):
                    mem["engramas"].append({"schema": prog_ok, "sig": sig, "regime": regime, "wins": 1, "tries": 1, "score": 2.0, "origem": tid})
            else:
                steps = prog_ok[1:]
                tags = " ".join(f"||SEQ{i+1}={s}||" for i, s in enumerate(steps) if isinstance(s, str))
                atoms = [s for s in steps if isinstance(s, str)]
                sp = mem.setdefault("seq_pairs", {}).setdefault(regime, {})
                for i in range(len(steps) - 1):
                    ck = f"{steps[i]}->{steps[i+1]}"
                    sp[ck] = sp.get(ck, 0.0) + 1.0
                schema = _converter_para_schema(prog_ok)
                if schema is not None and not any(e["schema"] == schema for e in mem["engramas"]):
                    mem["engramas"].append({"schema": schema, "sig": sig, "regime": regime, "wins": 1, "tries": 1, "score": 2.0, "origem": tid})

            qrag.remember(f"arc_{tid}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)
            for atom in atoms:
                for tk in sig_toks:
                    b = mem["bandit_tok"].setdefault(tk, {}).setdefault(atom, {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1

    return {"palpites": palpites, "evals": ev_p1 if ev_p1 is not None else evals, "ctx": ctx}


def executar_suite_v11(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=240) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | ENGRAMAS={len(mem.get('engramas', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_v11(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = v10.executar_prog_v10(prog, ti, ctx)
                        if not np.array_equal(pred, to): return False
                    except Exception: return False
                return True

            ok1 = _testa_palpite(palpites[0])
            ok2 = ok1 or (len(palpites) > 1 and _testa_palpite(palpites[1]))
            if ok1: p1_res[tid] = (res["evals"], ms, v10.formatar_prog_v10(palpites[0]))
            if ok2:
                prog_win = palpites[0] if ok1 else palpites[1]
                p2_res[tid] = (res["evals"], ms, v10.formatar_prog_v10(prog_win))
                tag_p = "P@1" if ok1 else "P@2"
                print(f"[{idx:03d}/{len(tarefas)}] [ARC/{tid}] OK {tag_p} | {ms:5.1f} ms | Ev:{res['evals']:3d} | `{v10.formatar_prog_v10(prog_win)}`", flush=True)
            else:
                fp += 1

    if permitir_aprender:
        mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Pass@1: {len(p1_res)}/{len(tarefas)} ({len(p1_res)/len(tarefas)*100:5.1f}%) | Pass@2: {len(p2_res)}/{len(tarefas)} ({len(p2_res)/len(tarefas)*100:5.1f}%) | FP: {fp} | Tempo: {dur:.1f}s", flush=True)
    return {"p1": p1_res, "p2": p2_res, "sec": dur, "fp": fp}
