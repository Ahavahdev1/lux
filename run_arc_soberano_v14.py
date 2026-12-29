# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v14 — 100% ZERO-LLM
+ Indutor Universal de Particao Binaria de Objetos (LOO Estrito)
+ Indutor Topologico de Cavidades / Furos (Holes Only)
+ Filtro Anti-Memorizacao de Residuo Literal
+ Dreaming Direcionado v14
"""

import math
import random
import time
from collections import Counter, deque
from pathlib import Path

import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v10 as v10
import run_arc_soberano_v11 as v11
import run_arc_soberano_v12 as v12
import run_arc_soberano_v13 as v13


# ==============================================================================
# 1. INDUTOR UNIVERSAL DE CAVIDADES / FUROS (HOLES ONLY)
# ==============================================================================
def _aplicar_cavidades_furos(g: np.ndarray, target_col: int) -> np.ndarray:
    bg = v9._detect_bg(g)
    objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    out = np.full_like(g, bg)
    for ob in objs:
        furos = v13._extrair_furos_componentes(g, ob, bg)
        for f in furos:
            for r, c in f["pixels"]:
                out[r, c] = target_col
    return out


def _induzir_cavidades_furos(pares_io: list):
    if not all(gi.shape == go.shape for gi, go in pares_io):
        return None
    cores_out = set()
    for gi, go in pares_io:
        bg = v9._detect_bg(gi)
        c_diff = set(np.unique(go)) - {bg}
        cores_out.update(c_diff)
    if len(cores_out) != 1:
        return None
    target_col = int(list(cores_out)[0])

    # Validação LOO estrita
    if len(pares_io) >= 2:
        for hold in range(len(pares_io)):
            sub = [pares_io[j] for j in range(len(pares_io)) if j != hold]
            if not all(np.array_equal(_aplicar_cavidades_furos(gi, target_col), go) for gi, go in sub):
                return None
            if not np.array_equal(_aplicar_cavidades_furos(pares_io[hold][0], target_col), pares_io[hold][1]):
                return None

    if all(np.array_equal(_aplicar_cavidades_furos(gi, target_col), go) for gi, go in pares_io):
        if any(not np.array_equal(gi, _aplicar_cavidades_furos(gi, target_col)) for gi, _ in pares_io):
            return target_col
    return None


# ==============================================================================
# 2. INDUTOR UNIVERSAL DE PARTICAO BINARIA DE OBJETOS (LOO ESTRITO)
# ==============================================================================
def _avaliar_predicado_obj(g: np.ndarray, ob: dict, bg: int, pred_tipo: str, pred_val) -> bool:
    if pred_tipo == "size_eq":
        return ob["size"] == pred_val
    if pred_tipo == "has_holes":
        furos = v13._extrair_furos_componentes(g, ob, bg)
        return len(furos) > 0
    if pred_tipo == "touches_border":
        h, w = g.shape
        r0, c0, r1, c1 = ob["bbox"]
        return r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1
    return False


def _aplicar_obj_partition(g: np.ndarray, rule: tuple) -> np.ndarray:
    pred_tipo, pred_val, col_match, col_else = rule
    bg = v9._detect_bg(g)
    objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    out = g.copy()
    for ob in objs:
        is_match = _avaliar_predicado_obj(g, ob, bg, pred_tipo, pred_val)
        c_alvo = col_match if is_match else col_else
        for r, c, _ in ob["pixels"]:
            out[r, c] = c_alvo
    return out


def _induzir_obj_partition(pares_io: list):
    if not all(gi.shape == go.shape for gi, go in pares_io):
        return None
    # Verifica preservacao da geometria de pixels de primeiro plano
    for gi, go in pares_io:
        bg = v9._detect_bg(gi)
        if not np.array_equal(gi != bg, go != bg):
            return None

    todos_tamanhos = set()
    cores_alvo = set()
    for gi, go in pares_io:
        bg = v9._detect_bg(gi)
        objs = v9._extrair_cc(gi, eight_way=False, por_cor=True, bg=bg)
        for ob in objs:
            todos_tamanhos.add(ob["size"])
            r0, c0 = ob["pixels"][0][:2]
            cores_alvo.add(int(go[r0, c0]))

    if len(cores_alvo) != 2:
        return None
    c_list = list(cores_alvo)

    hipoteses = []
    for sz in sorted(todos_tamanhos):
        for c_match, c_else in ((c_list[0], c_list[1]), (c_list[1], c_list[0])):
            hipoteses.append(("size_eq", sz, c_match, c_else))
    for pred_bin in ("has_holes", "touches_border"):
        for c_match, c_else in ((c_list[0], c_list[1]), (c_list[1], c_list[0])):
            hipoteses.append((pred_bin, None, c_match, c_else))

    # Teste LOO estrito para cada hipotese
    for hip in hipoteses:
        ok_loo = True
        for hold in range(len(pares_io)):
            sub = [pares_io[j] for j in range(len(pares_io)) if j != hold]
            if not all(np.array_equal(_aplicar_obj_partition(gi, hip), go) for gi, go in sub):
                ok_loo = False; break
            if not np.array_equal(_aplicar_obj_partition(pares_io[hold][0], hip), pares_io[hold][1]):
                ok_loo = False; break
        if ok_loo:
            if all(np.array_equal(_aplicar_obj_partition(gi, hip), go) for gi, go in pares_io):
                return hip
    return None


# ==============================================================================
# 3. CONTEXTO E EXECUTOR v14
# ==============================================================================
def induzir_contexto_v14(pares_io: list) -> dict:
    ctx = v13.induzir_contexto_v13(pares_io)
    ctx["cavidades_target"] = None
    ctx["obj_partition"] = None

    if ctx["regime"] == "SAME_SHAPE":
        ctx["cavidades_target"] = _induzir_cavidades_furos(pares_io)
        ctx["obj_partition"] = _induzir_obj_partition(pares_io)
    return ctx


def executar_prog_v14(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    if prog == "apply_cavidades_furos":
        tc = ctx.get("cavidades_target")
        return _aplicar_cavidades_furos(g_in, tc) if tc is not None else g_in.copy()
    if prog == "apply_obj_partition":
        part = ctx.get("obj_partition")
        return _aplicar_obj_partition(g_in, part) if part is not None else g_in.copy()
    if isinstance(prog, tuple) and prog[0] == "SEQ":
        cur = g_in
        for step in prog[1:]:
            cur = executar_prog_v14(step, cur, ctx)
        return cur
    return v13.executar_prog_v13(prog, g_in, ctx)


# ==============================================================================
# 4. RESOLVEDOR SOBERANO v14
# ==============================================================================
def resolver_tarefa_v14(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 240) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto_v14(pares)
    regime = ctx["regime"]
    sig = v9.assinatura_task(pares, ctx)
    sig_toks = set(sig.split())
    in_hash = v9._hash_grids([gi for gi, _ in pares])

    candidatos_validos, ev_p1, evals, testados = [], None, 0, set()
    estados_unicos, engram_states = {}, []

    def _parar():
        if len(candidatos_validos) >= 2 or evals >= max_evals: return True
        if len(candidatos_validos) == 1:
            if permitir_aprender: return True
            if ev_p1 is not None and (evals - ev_p1) >= 6: return True
        return False

    def _filtro_anti_overfitting(prog) -> bool:
        if isinstance(prog, tuple) and len(prog) > 1:
            for st in prog[1:]:
                if isinstance(st, tuple) and len(st) > 1 and st[0] == "RESIDUE_OBJ":
                    st_str = str(st)
                    if "size" in st_str and st_str.count("+") > 5:
                        return False
        return True

    def _registrar_preds(prog, preds, from_engram: bool = False):
        nonlocal evals, ev_p1
        if prog in testados or _parar(): return False, 0.0, None
        evals += 1; testados.add(prog)
        ok, fit = v9._avaliar_preds(preds, pares)
        if ok and v11._tem_residuo_literal(prog) and not v12._loo_residuo_v12(prog, pares, ctx):
            ok = False
        if ok and not _filtro_anti_overfitting(prog):
            ok = False
        if fit > 0.02:
            sh = v9._hash_grids(preds)
            if sh != in_hash:
                ant = estados_unicos.get(sh)
                if ant is None or fit > ant[0]: estados_unicos[sh] = (fit, prog, preds)
                if from_engram and fit >= 0.35: engram_states.append((fit, prog, preds))
        if ok:
            candidatos_validos.append(prog)
            if ev_p1 is None: ev_p1 = evals
        return ok, fit, preds

    def _registrar_se_ok(prog, from_engram: bool = False):
        if prog in testados or _parar(): return False, 0.0, None
        preds = []
        for gi, _ in pares:
            try: preds.append(executar_prog_v14(prog, gi, ctx))
            except Exception: return False, 0.0, None
        return _registrar_preds(prog, preds, from_engram=from_engram)

    # 0. Indutores Autonomos Prioritarios v14 (Zero Evals em Regras Identificadas)
    ind_list = (
        "apply_obj_partition", "apply_cavidades_furos",
        "apply_obj_rule_0", "apply_obj_rule_1", "apply_shrink_obj_rule",
        "apply_shift_rule", "apply_slide_rule",
        "apply_rel_fit_holes", "apply_rel_center_bbox", "apply_rel_align_anchor",
        "apply_kernel_local", "apply_cell_rule", "apply_cell_nbr_col", "apply_row_col_dir",
        "split_truth_table", "apply_color_map", "color_by_obj_size",
        "complete_sym_auto", "repair_periodic",
    )
    for ind_op in ind_list:
        if _parar(): break
        if ind_op == "apply_obj_partition" and not ctx["obj_partition"]: continue
        if ind_op == "apply_cavidades_furos" and ctx["cavidades_target"] is None: continue
        if ind_op == "apply_obj_rule_0" and not ctx["obj_rules"]: continue
        if ind_op == "apply_obj_rule_1" and len(ctx["obj_rules"]) < 2: continue
        if ind_op == "apply_shrink_obj_rule" and not ctx["shrink_obj_rule"]: continue
        if ind_op == "apply_shift_rule" and not ctx["shift_rule"]: continue
        if ind_op == "apply_slide_rule" and not ctx["slide_rule"]: continue
        if ind_op == "apply_rel_fit_holes" and not ctx["rel_fit_holes"]: continue
        if ind_op == "apply_rel_center_bbox" and not ctx["rel_center_bbox"]: continue
        if ind_op == "apply_rel_align_anchor" and not ctx["rel_align_anchor"]: continue
        if ind_op == "apply_kernel_local" and not ctx["kernel_local"]: continue
        if ind_op == "apply_cell_rule" and not ctx["cell_rule"]: continue
        if ind_op == "apply_cell_nbr_col" and not ctx["cell_nbr_col"]: continue
        if ind_op == "apply_row_col_dir" and not ctx["row_col_dir"]: continue
        if ind_op == "split_truth_table" and not ctx["split_tt"]: continue
        if ind_op == "apply_color_map" and not ctx["color_map"]: continue
        if ind_op == "color_by_obj_size" and not ctx["size_palette"]: continue
        if ind_op in ("complete_sym_auto", "repair_periodic") and regime != "SAME_SHAPE": continue
        _registrar_se_ok(ind_op)

    # 1. Globais rapidas
    if not _parar():
        glob_ops = v9.ops_globais_para_regime(regime)
        def _prior_limpo(nm):
            p = 0.0
            if nm == "upscale_k" and ctx["scale_factor"] != (1, 1): p += 12.0
            if (nm.startswith("downsample") or nm.startswith("blocks_")) and ctx["down_factor"] != (1, 1): p += 10.0
            if nm == "add_border_1px": p += 10.0
            if ctx["px_eq"] and nm in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "gravity_down", "gravity_up", "gravity_left", "gravity_right"): p += 4.0
            if ("div_h" in sig or "div_v" in sig) and (nm.startswith("split_") or nm.startswith("grid_cells_")): p += 3.0
            return p
        glob_ops.sort(key=_prior_limpo, reverse=True)
        for gnm in glob_ops:
            if _parar(): break
            if gnm in ("apply_color_map", "color_by_obj_size", "apply_cell_rule", "split_truth_table", "apply_shrink_obj_rule", "apply_shift_rule", "apply_slide_rule", "complete_sym_auto", "repair_periodic") or gnm.startswith("apply_obj_rule"): continue
            if (gnm.startswith("downsample_") or gnm.startswith("blocks_")) and ctx["down_factor"] == (1, 1): continue
            if gnm == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
            if gnm.startswith("color_rank_bar") and not all(go.shape[0] == 1 or go.shape[1] == 1 for _, go in pares): continue
            _registrar_se_ok(gnm)

    # 2. Engramas Abstratos da MEA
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
                eng["wins"] = eng.get("wins", 1) + 1; eng["tries"] = eng.get("tries", 1) + 1; eng["score"] = min(10.0, eng.get("score", 2.0) + 2.0)
            elif jacc >= 0.80:
                eng["tries"] = eng.get("tries", 1) + 1; eng["score"] = max(0.0, eng.get("score", 2.0) - 0.2)

    # 3. QUBO Tabu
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

    # 4. Beam Intercalado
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

    # 5. Reparo por Residuo + Depth 3
    if not _parar():
        ordenados = sorted(estados_unicos.values(), key=lambda x: x[0], reverse=True)
        cands_d1 = ordenados[:7]; progs_d1 = {x[1] for x in cands_d1}
        engram_states.sort(key=lambda x: x[0], reverse=True)
        for item in engram_states[:3]:
            if item[1] not in progs_d1: cands_d1.append(item); progs_d1.add(item[1])
        for item in ordenados[7:]:
            if len(cands_d1) >= 13: break
            if item[1] in ("rot90", "flip_h", "flip_v", "gravity_down", "apply_color_map") or (isinstance(item[1], tuple) and len(item[1]) == 4 and item[1][2] in ("apagar", "preencher_bbox")):
                if item[1] not in progs_d1: cands_d1.append(item); progs_d1.add(item[1])
        if regime != "SAME_SHAPE":
            for pre_g in ("rot180", "rot90", "flip_h", "flip_v", "transpose", "apply_color_map"):
                if pre_g not in progs_d1:
                    if pre_g == "apply_color_map" and not ctx["color_map"]: continue
                    try:
                        pr = [executar_prog_v14(pre_g, gi, ctx) for gi, _ in pares]
                        cands_d1.append((0.25, pre_g, pr)); progs_d1.add(pre_g)
                    except Exception: pass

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
                + seq_scores.get(f"{p1}->{op2}", 0.0) * 3.0 + bonus_seq.get(f"{p1}->{op2}", 0.0) * 2.0,
                reverse=True,
            )
            for op2 in reparos_ord:
                if op2 == p1 or _parar() or evals >= teto_d2: break
                prog2 = ("SEQ", p1, op2) if not (isinstance(p1, tuple) and p1[0] == "SEQ") else ("SEQ",) + p1[1:] + (op2,)
                if prog2 in testados: continue
                preds2, ok_exec = [], True
                for g1 in preds1:
                    try: preds2.append(executar_prog_v14(op2, g1, ctx))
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
                        try: preds3.append(executar_prog_v14(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec: _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    # Aprendizado Autonomo Legítimo (LOO de Tarefa)
    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                try:
                    preds_s = [executar_prog_v14(prog_ok, gi, ctx) for gi, _ in sub_pares]
                    ok_sub, _ = v9._avaliar_preds(preds_s, sub_pares)
                except Exception: ok_sub = False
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
                    ck = f"{steps[i]}->{steps[i+1]}"; sp[ck] = sp.get(ck, 0.0) + 1.0
                schema = v11._converter_para_schema(prog_ok)
                if schema is not None and not any(e["schema"] == schema for e in mem["engramas"]):
                    mem["engramas"].append({"schema": schema, "sig": sig, "regime": regime, "wins": 1, "tries": 1, "score": 2.0, "origem": tid})
            qrag.remember(f"arc_{tid}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)
            for atom in atoms:
                for tk in sig_toks:
                    b = mem["bandit_tok"].setdefault(tk, {}).setdefault(atom, {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1

    return {"palpites": palpites, "evals": ev_p1 if ev_p1 is not None else evals, "ctx": ctx}


def dreaming_direcionado_v14(qrag, mem: dict, n_sonhos: int = 100) -> int:
    n_base = v13.dreaming_direcionado_v13(qrag, mem, n_sonhos=n_sonhos // 2)
    rng = random.Random(4040 + mem.get("passadas", 0))
    itens, cnt = [], 0
    for idx in range(n_sonhos // 2):
        h, w = rng.randint(8, 12), rng.randint(8, 12)
        g_in = np.zeros((h, w), dtype=np.int32)
        # Gera componentes fechadas com furos
        r0, c0 = rng.randint(1, 3), rng.randint(1, 3)
        g_in[r0:r0+4, c0:c0+4] = 2
        g_in[r0+1:r0+3, c0+1:c0+3] = 0
        g_out = _aplicar_cavidades_furos(g_in, 3)
        ctx_d = induzir_contexto_v14([(g_in, g_out)])
        sig = v9.assinatura_task([(g_in, g_out)], ctx_d)
        itens.append((f"dream_cav_{mem['passadas']}_{idx}", f"{sig} ||GLOB=apply_cavidades_furos||", "arc_dream", 0.50))
        cnt += 1
    if itens:
        qrag.remember_batch(itens, auto_save=False, exact_tokens=True)
    return n_base + cnt


def executar_suite_v14(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=240) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | ENGRAMAS={len(mem.get('engramas', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_v14(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog_v14(prog, ti, ctx)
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

    if permitir_aprender: mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Pass@1: {len(p1_res)}/{len(tarefas)} ({len(p1_res)/len(tarefas)*100:5.1f}%) | Pass@2: {len(p2_res)}/{len(tarefas)} ({len(p2_res)/len(tarefas)*100:5.1f}%) | FP: {fp} | Tempo: {dur:.1f}s", flush=True)
    return {"p1": p1_res, "p2": p2_res, "sec": dur, "fp": fp}


def main():
    QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
    print("=" * 98)
    print("MOTOR ARC-AGI-1 SOBERANO v14 (PARTICAO DE OBJETOS + CAVIDADES TOPOLOGICAS + LOO)")
    print("=" * 98)
    tarefas_400 = v9.carregar_tarefas(400)
    split_treino, split_cego = tarefas_400[:300], tarefas_400[300:400]
    brain = Brain_Cls()

    mem_fria = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite_v14(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=240)

    mem_tr = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite_v14(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=240)
    n_sonhos = dreaming_direcionado_v14(qrag_tr, mem_tr, n_sonhos=100)
    v11.salvar_engramas(mem_tr["engramas"], Path("scripts_gerados/arc_engramas_v14.json"))
    print(f"\n[DREAMING v14] +{n_sonhos} sinteses | Engramas={len(mem_tr['engramas'])} | Q-RAG ativos={int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    res_tr = executar_suite_v14(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=240)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))
    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v14 — SPLIT CEGO (300..399)")
    print("=" * 98)
    print(f"Fria     -> Pass@1: {len(res_fria['p1']):2d}/100 | Pass@2: {len(rf):2d}/100 ({len(rf):.1f}%) | FP: {res_fria['fp']}")
    print(f"Treinada -> Pass@1: {len(res_tr['p1']):2d}/100 | Pass@2: {len(rt):2d}/100 ({len(rt):.1f}%) | FP: {res_tr['fp']}")
    if comuns:
        ev_f, ev_t = [rf[t][0] for t in comuns], [rt[t][0] for t in comuns]
        econ = (1.0 - (sum(ev_t) / max(1, sum(ev_f)))) * 100.0
        print(f"Eficiencia (Ev@1) nas {len(comuns)} comuns: Fria={np.mean(ev_f):.1f} Ev | Treinada={np.mean(ev_t):.1f} Ev | Economia: {econ:+.1f}%")
    ganhas = sorted(set(rt.keys()) - set(rf.keys()))
    perdidas = sorted(set(rf.keys()) - set(rt.keys()))
    if ganhas: print(f"Ineditas ganhas com treino ({len(ganhas)}): {', '.join(ganhas)}")
    if perdidas: print(f"Perdidas apos treino ({len(perdidas)}): {', '.join(perdidas)}")
    print("=" * 98)


if __name__ == "__main__":
    main()
