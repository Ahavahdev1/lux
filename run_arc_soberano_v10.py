# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v10 — 100% ZERO-LLM
DSL Congelada da v9 + Reparo por Residuo + Engramas Abstratos + Reforco (+2/-1) do Chat_MEA_v6
"""

import json
import math
import re
import time
from collections import Counter
from pathlib import Path

import numpy as np
import run_arc_soberano_v9 as v9


# ==============================================================================
# 1. EXECUTOR COM SUPORTE A PASSOS INDUZIDOS SOBRE O RESIDUO (RESIDUE_*)
# ==============================================================================
def executar_prog_v10(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    if isinstance(prog, str):
        return v9.GLOBAL_OPS[prog][0](g_in, ctx)
    if isinstance(prog, tuple) and len(prog) >= 2:
        tag = prog[0]
        if tag == "SEQ":
            cur = g_in
            for step in prog[1:]:
                cur = executar_prog_v10(step, cur, ctx)
            return cur
        if tag == "RESIDUE_CMAP":
            out = g_in.copy()
            for k, v in prog[1]:
                out[g_in == k] = v
            return out
        if tag == "RESIDUE_SHIFT":
            dr, dc, wrap = prog[1]
            return v9._aplicar_shift(g_in, dr, dc, wrap, v9._detect_bg(g_in))
        if tag == "RESIDUE_OBJ":
            eight_way, feat_name, mapa_t = prog[1]
            mapa = dict(mapa_t)
            bg = v9._detect_bg(g_in)
            out = g_in.copy()
            objs = v9._extrair_cc(g_in, eight_way=eight_way, por_cor=True, bg=bg)
            szs = [o["size"] for o in objs]
            for ob in objs:
                fv = v9._feat_objeto(g_in, ob, feat_name, bg, szs)
                if fv in mapa:
                    rv = mapa[fv]
                    if rv == "KEEP":
                        continue
                    c_new = bg if rv == "BG" else rv
                    for r, c, _ in ob["pixels"]:
                        out[r, c] = c_new
            return out
        if tag == "RESIDUE_SHRINK_OBJ":
            eight_way, por_cor, masked, rule = prog[1]
            bg = v9._detect_bg(g_in)
            objs = v9._extrair_cc(g_in, eight_way=eight_way, por_cor=por_cor, bg=bg)
            sel = v9._selecionar_por_regra_shrink(g_in, objs, rule, bg)
            return v9._crop_obj_subgrid(g_in, sel, masked, bg) if sel is not None else g_in.copy()
        if tag == "RESIDUE_CELL":
            mode, mapa_t = prog[1]
            mapa = dict(mapa_t)
            bg = v9._detect_bg(g_in)
            p, n4, d4, s4, rnz, cnz = v9._pad_and_nbrs(g_in, bg)
            out = g_in.copy()
            for r in range(g_in.shape[0]):
                for c in range(g_in.shape[1]):
                    k = v9._cell_key(g_in, p, n4, d4, s4, rnz, cnz, r, c, bg, mode)
                    if k in mapa:
                        val = mapa[k]
                        out[r, c] = v9._nbr_mode(p, r, c, bg) if val == "NBR_MODE" else val
            return out
    return v9.executar_prog(prog, g_in, ctx)


def formatar_prog_v10(prog) -> str:
    if isinstance(prog, str):
        return f"G[{prog}]"
    if isinstance(prog, tuple) and prog[0] == "SEQ":
        return "SEQ[" + "->".join(formatar_prog_v10(s) for s in prog[1:]) + "]"
    if isinstance(prog, tuple) and prog[0].startswith("RESIDUE_"):
        return f"{prog[0]}"
    return f"P[{'+'.join(prog)}]"


def avaliar_prog_v10(prog, pares_io: list, ctx: dict) -> tuple[bool, float]:
    preds = []
    for gi, _ in pares_io:
        try:
            preds.append(executar_prog_v10(prog, gi, ctx))
        except Exception:
            return False, 0.0
    return v9._avaliar_preds(preds, pares_io)


# ==============================================================================
# 2. _aprender_com_residuo (INSPIRADO NO _aprender_com_erro DO Chat_MEA_v6)
# ==============================================================================
def _diagnosticar_sintoma(preds: list[np.ndarray], pares_io: list) -> str:
    if all(p.shape == go.shape for p, (_, go) in zip(preds, pares_io)):
        if all(np.array_equal(p != v9._detect_bg(p), go != v9._detect_bg(go)) for p, (_, go) in zip(preds, pares_io)):
            return "COR_MISMATCH"
        if all(Counter(p.flatten().tolist()) == Counter(go.flatten().tolist()) for p, (_, go) in zip(preds, pares_io)):
            return "PX_PERM"
        if all(np.sum(p != v9._detect_bg(p)) < np.sum(go != v9._detect_bg(go)) for p, (_, go) in zip(preds, pares_io)):
            return "DRAW_OR_SYM"
        if all(np.sum(p != v9._detect_bg(p)) > np.sum(go != v9._detect_bg(go)) for p, (_, go) in zip(preds, pares_io)):
            return "ERASE_EXCESS"
        return "SAME_MIXED"
    if all(go.size <= p.size and (go.shape[0] < p.shape[0] or go.shape[1] < p.shape[1]) for p, (_, go) in zip(preds, pares_io)):
        return "SHRINK_NEEDED"
    if all(go.size > p.size for p, (_, go) in zip(preds, pares_io)):
        return "GROW_NEEDED"
    return "SHAPE_MIXED"


def _induzir_cmap_residuo(preds: list[np.ndarray], gos: list[np.ndarray]):
    obs = {}
    for p, go in zip(preds, gos):
        if p.shape != go.shape:
            return None
        for c_in in np.unique(p):
            obs.setdefault(int(c_in), set()).update(int(x) for x in go[p == c_in])
    if not obs or any(len(vs) != 1 for vs in obs.values()):
        return None
    cmap = {c: next(iter(vs)) for c, vs in obs.items() if c != next(iter(vs))}
    return ("RESIDUE_CMAP", tuple(sorted(cmap.items()))) if cmap else None


def _propor_reparos_por_sintoma(sintoma: str, preds: list[np.ndarray], pares_io: list, ctx: dict) -> list:
    gos = [go for _, go in pares_io]
    pares_res = list(zip(preds, gos))
    reparos = []

    if sintoma == "COR_MISMATCH":
        cm = _induzir_cmap_residuo(preds, gos)
        if cm:
            reparos.append(cm)
        for r in v9._induzir_regras_objetos(pares_res):
            reparos.append(("RESIDUE_OBJ", (r[0], r[1], tuple(sorted(r[2].items())))))
    elif sintoma == "PX_PERM":
        sh = v9._induzir_shift(pares_res)
        if sh:
            reparos.append(("RESIDUE_SHIFT", sh))
        reparos.extend(["rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "gravity_down", "gravity_up", "gravity_left", "gravity_right", "rigid_grav_down", "rigid_grav_up"])
    elif sintoma == "SHRINK_NEEDED":
        sr = v9._induzir_selecao_objeto_shrink(pares_res)
        if sr:
            reparos.append(("RESIDUE_SHRINK_OBJ", sr))
        reparos.extend(["crop_nonzero", "compress_empty", "crop_least_freq", "crop_largest_obj", "crop_frame_interior", "split_h_and", "split_v_xor", "grid_cells_overlay", "grid_cells_unique"])
    elif sintoma == "DRAW_OR_SYM":
        reparos.extend(["complete_sym_auto", "repair_periodic", "fill_enclosed", "fill_enclosed_border", "outline_4", "outline_8", "connect_hv", "connect_diag", "complete_sym_h", "complete_sym_v"])
        if len(pares_res) >= 2:
            cr = v9._induzir_regra_celular(pares_res)
            if cr:
                reparos.append(("RESIDUE_CELL", (cr[0], tuple(sorted(cr[1].items())))))
    elif sintoma == "ERASE_EXCESS":
        for r in v9._induzir_regras_objetos(pares_res):
            reparos.append(("RESIDUE_OBJ", (r[0], r[1], tuple(sorted(r[2].items())))))
        reparos.extend(["interior_only", ("cc4_cor", "singletons", "apagar", "no_lugar"), ("cc8_cor", "menor", "apagar", "no_lugar")])
    elif sintoma == "GROW_NEEDED":
        reparos.extend(["tile_2x2", "tile_mirror_2x2", "tile_rot_2x2", "mirror_concat_h", "mirror_concat_v", "self_tile", "add_border_1px"])
        if ctx["scale_factor"] != (1, 1):
            reparos.insert(0, "upscale_k")
    else:
        cm = _induzir_cmap_residuo(preds, gos)
        if cm:
            reparos.append(cm)
        reparos.extend(["rot90", "rot180", "flip_h", "flip_v", "apply_color_map", "fill_enclosed", "crop_nonzero"])
    return reparos


def _instanciar_schema(schema, pares_io: list, ctx: dict):
    # Converte um Engrama Abstrato ("SCHEMA", p1, "AUTO_*") em programa concreto para a tarefa atual
    _, p1, auto_tag = schema
    try:
        preds1 = [executar_prog_v10(p1, gi, ctx) for gi, _ in pares_io]
    except Exception:
        return None
    gos = [go for _, go in pares_io]
    pares_res = list(zip(preds1, gos))
    same_sh = all(p.shape == go.shape for p, go in pares_res)
    if auto_tag in ("AUTO_CMAP", "AUTO_OBJ", "AUTO_SHIFT", "AUTO_CELL") and not same_sh:
        return None
    if auto_tag == "AUTO_CMAP":
        step2 = _induzir_cmap_residuo(preds1, gos)
    elif auto_tag == "AUTO_OBJ":
        rs = v9._induzir_regras_objetos(pares_res)
        step2 = ("RESIDUE_OBJ", (rs[0][0], rs[0][1], tuple(sorted(rs[0][2].items())))) if rs else None
    elif auto_tag == "AUTO_SHIFT":
        sh = v9._induzir_shift(pares_res)
        step2 = ("RESIDUE_SHIFT", sh) if sh else None
    elif auto_tag == "AUTO_SHRINK_OBJ":
        sr = v9._induzir_selecao_objeto_shrink(pares_res)
        step2 = ("RESIDUE_SHRINK_OBJ", sr) if sr else None
    elif auto_tag == "AUTO_CELL":
        cr = v9._induzir_regra_celular(pares_res)
        step2 = ("RESIDUE_CELL", (cr[0], tuple(sorted(cr[1].items())))) if cr else None
    else:
        step2 = auto_tag
    if step2 is None:
        return None
    return ("SEQ", p1, step2) if not (isinstance(p1, tuple) and p1[0] == "SEQ") else ("SEQ",) + p1[1:] + (step2,)


# ==============================================================================
# 3. RESOLVEDOR v10 (PHASE 0/1 LIMPAS + ENGRAMAS + REPARO POR RESIDUO)
# ==============================================================================
def resolver_tarefa_v10(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 240) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = v9.induzir_contexto(pares)
    regime = ctx["regime"]
    sig = v9.assinatura_task(pares, ctx)
    sig_toks = set(sig.split())
    in_hash = v9._hash_grids([gi for gi, _ in pares])

    candidatos_validos, ev_p1, evals, testados = [], None, 0, set()
    estados_unicos = {}

    def _parar():
        if len(candidatos_validos) >= 2 or evals >= max_evals:
            return True
        if len(candidatos_validos) == 1:
            if permitir_aprender:
                return True
            if ev_p1 is not None and (evals - ev_p1) >= 6:
                return True
        return False

    def _registrar_preds(prog, preds):
        nonlocal evals, ev_p1
        if prog in testados or _parar():
            return False, 0.0, None
        evals += 1
        testados.add(prog)
        ok, fit = v9._avaliar_preds(preds, pares)
        if fit > 0.02:
            sh = v9._hash_grids(preds)
            if sh != in_hash:
                ant = estados_unicos.get(sh)
                if ant is None or fit > ant[0]:
                    estados_unicos[sh] = (fit, prog, preds)
        if ok:
            candidatos_validos.append(prog)
            if ev_p1 is None:
                ev_p1 = evals
        return ok, fit, preds

    def _registrar_se_ok(prog):
        if prog in testados or _parar():
            return False, 0.0, None
        preds = []
        for gi, _ in pares:
            try:
                preds.append(executar_prog_v10(prog, gi, ctx))
            except Exception:
                return False, 0.0, None
        return _registrar_preds(prog, preds)

    # 0. Verificadores & Regras Induzidas Deterministicas (ordem LIMPA e fixa)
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

    # 1. Globais rapidas (ORDEM ESTRUTURAL LIMPA — sem ruido de Q-RAG atrasar tarefas simples!)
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

    # 2. ENGRAMAS EPISODICOS ABSTRATOS (aprendidos em tarefas compostas + Reforco +2/-1!)
    if not _parar() and mem.get("engramas"):
        eng_cands = []
        for eng in mem["engramas"]:
            if eng["regime"] != regime: continue
            mt = set(eng["sig"].split())
            jacc = len(sig_toks & mt) / max(1, len(sig_toks | mt))
            if jacc >= 0.60 and eng["score"] > -2.0:
                eng_cands.append((jacc * 2.0 + eng["score"] * 0.25, eng))
        eng_cands.sort(key=lambda x: x[0], reverse=True)
        for _, eng in eng_cands[:10]:
            if _parar(): break
            prog_inst = _instanciar_schema(eng["schema"], pares, ctx) if eng["schema"][0] == "SCHEMA" else eng["schema"]
            if prog_inst is None: continue
            ok, _, _ = _registrar_se_ok(prog_inst)
            # Reforco estilo Chat_MEA_v6 (+2.0 se acertou, -1.0 se falhou quando alta similaridade)
            if ok:
                eng["score"] = min(10.0, eng["score"] + 2.0)
            else:
                eng["score"] = max(-4.0, eng["score"] - 0.5)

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

    # 5. REPARO DIRIGIDO PELO RESIDUO + SINTESE MULTI-PASSO GUIADA POR Q-RAG
    if not _parar():
        ordenados = sorted(estados_unicos.values(), key=lambda x: x[0], reverse=True)
        cands_d1 = ordenados[:8]
        progs_d1 = {x[1] for x in cands_d1}
        for item in ordenados[8:]:
            if len(cands_d1) >= 12: break
            if item[1] in ("rot90", "flip_h", "flip_v", "gravity_down", "apply_color_map") or (isinstance(item[1], tuple) and len(item[1]) == 4 and item[1][2] in ("apagar", "preencher_bbox")):
                if item[1] not in progs_d1:
                    cands_d1.append(item); progs_d1.add(item[1])
        if regime != "SAME_SHAPE":
            for pre_g in ("rot180", "rot90", "flip_h", "flip_v", "transpose", "apply_color_map"):
                if pre_g not in progs_d1:
                    if pre_g == "apply_color_map" and not ctx["color_map"]: continue
                    try:
                        pr = [executar_prog_v10(pre_g, gi, ctx) for gi, _ in pares]
                        cands_d1.append((0.25, pre_g, pr)); progs_d1.add(pre_g)
                    except Exception:
                        pass

        # 5A. Diagnostico de Residuo (_aprender_com_residuo) nos melhores parciais!
        seq_scores = mem.get("seq_pairs", {}).get(regime, {})
        d2_melhorados = []
        teto_d2 = max(evals + 15, max_evals - 45)
        for f1, p1, preds1 in cands_d1:
            if _parar() or evals >= teto_d2: break
            sintoma = _diagnosticar_sintoma(preds1, pares)
            reparos = _propor_reparos_por_sintoma(sintoma, preds1, pares, ctx)
            # Ordena reparos pelo aprendizado de transicoes (Q-RAG + seq_pairs)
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
                    try: preds2.append(executar_prog_v10(op2, g1, ctx))
                    except Exception: ok_exec = False; break
                if not ok_exec: continue
                ok2, f2, _ = _registrar_preds(prog2, preds2)
                if ok2: break
                if f2 > f1 + 0.02 and v9._hash_grids(preds2) != v9._hash_grids(preds1):
                    d2_melhorados.append((f2, prog2, preds2, op2))

        # 5B. Depth 3 nos estados que reduziram erro via Residuo
        if not _parar() and d2_melhorados:
            d2_melhorados.sort(key=lambda x: x[0], reverse=True)
            for f2, prog2, preds2, last_op in d2_melhorados[:4]:
                if _parar(): break
                sint2 = _diagnosticar_sintoma(preds2, pares)
                reps3 = _propor_reparos_por_sintoma(sint2, preds2, pares, ctx)
                for op3 in reps3[:10]:
                    if op3 == last_op or _parar(): break
                    prog3 = ("SEQ",) + prog2[1:] + (op3,)
                    if prog3 in testados: continue
                    preds3, ok_exec = [], True
                    for g2 in preds2:
                        try: preds3.append(executar_prog_v10(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec:
                        _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    # Consolidacao de Engramas Abstratos (LOO obrigatorio)
    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                ok_sub, _ = avaliar_prog_v10(prog_ok, sub_pares, ctx)
                if not ok_sub: passou_loo = False; break

        if passou_loo:
            qrag.deactivate_prefix(f"arc_{tid}")
            if isinstance(prog_ok, str):
                tags = f"||GLOB={prog_ok}||"; atoms = [prog_ok]
            elif isinstance(prog_ok, tuple) and len(prog_ok) == 4 and prog_ok[0] not in ("SEQ",):
                tags = f"||SEG={prog_ok[0]}|| ||SEL={prog_ok[1]}|| ||ACT={prog_ok[2]}|| ||CAN={prog_ok[3]}||"; atoms = list(prog_ok)
                if not any(e["schema"] == prog_ok for e in mem["engramas"]):
                    mem["engramas"].append({"schema": prog_ok, "sig": sig, "regime": regime, "score": 2.0, "origem": tid})
            else:
                steps = prog_ok[1:]
                tags = " ".join(f"||SEQ{i+1}={s}||" for i, s in enumerate(steps) if isinstance(s, str))
                atoms = [s for s in steps if isinstance(s, str)]
                sp = mem.setdefault("seq_pairs", {}).setdefault(regime, {})
                for i in range(len(steps) - 1):
                    ck = f"{steps[i]}->{steps[i+1]}"
                    sp[ck] = sp.get(ck, 0.0) + 1.0
                # Converte passo RESIDUE_* em schema abstrato reutilizavel!
                if len(steps) == 2:
                    s2 = steps[1]
                    if isinstance(s2, tuple) and s2[0] == "RESIDUE_CMAP": schema = ("SCHEMA", steps[0], "AUTO_CMAP")
                    elif isinstance(s2, tuple) and s2[0] == "RESIDUE_OBJ": schema = ("SCHEMA", steps[0], "AUTO_OBJ")
                    elif isinstance(s2, tuple) and s2[0] == "RESIDUE_SHIFT": schema = ("SCHEMA", steps[0], "AUTO_SHIFT")
                    elif isinstance(s2, tuple) and s2[0] == "RESIDUE_SHRINK_OBJ": schema = ("SCHEMA", steps[0], "AUTO_SHRINK_OBJ")
                    elif isinstance(s2, tuple) and s2[0] == "RESIDUE_CELL": schema = ("SCHEMA", steps[0], "AUTO_CELL")
                    else: schema = prog_ok
                else:
                    schema = prog_ok
                if not any(e["schema"] == schema for e in mem["engramas"]):
                    mem["engramas"].append({"schema": schema, "sig": sig, "regime": regime, "score": 2.0, "origem": tid})

            qrag.remember(f"arc_{tid}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)
            for atom in atoms:
                for tk in sig_toks:
                    b = mem["bandit_tok"].setdefault(tk, {}).setdefault(atom, {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1

    return {"palpites": palpites, "evals": ev_p1 if ev_p1 is not None else evals, "ctx": ctx}


def executar_suite_v10(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=240) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | ENGRAMAS={len(mem.get('engramas', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_v10(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog_v10(prog, ti, ctx)
                        if not np.array_equal(pred, to): return False
                    except Exception: return False
                return True

            ok1 = _testa_palpite(palpites[0])
            ok2 = ok1 or (len(palpites) > 1 and _testa_palpite(palpites[1]))
            if ok1: p1_res[tid] = (res["evals"], ms, formatar_prog_v10(palpites[0]))
            if ok2:
                prog_win = palpites[0] if ok1 else palpites[1]
                p2_res[tid] = (res["evals"], ms, formatar_prog_v10(prog_win))
                tag_p = "P@1" if ok1 else "P@2"
                print(f"[{idx:03d}/{len(tarefas)}] [ARC/{tid}] OK {tag_p} | {ms:5.1f} ms | Ev:{res['evals']:3d} | `{formatar_prog_v10(prog_win)}`", flush=True)
            else:
                fp += 1

    if permitir_aprender: mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Pass@1: {len(p1_res)}/{len(tarefas)} ({len(p1_res)/len(tarefas)*100:5.1f}%) | Pass@2: {len(p2_res)}/{len(tarefas)} ({len(p2_res)/len(tarefas)*100:5.1f}%) | FP: {fp} | Tempo: {dur:.1f}s", flush=True)
    return {"p1": p1_res, "p2": p2_res, "sec": dur, "fp": fp}


def main():
    QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
    print("=" * 98)
    print("MOTOR ARC-AGI-1 SOBERANO v10 (DSL v9 CONGELADA + RESIDUO + ENGRAMAS + REFORCO)")
    print("=" * 98)
    tarefas_400 = v9.carregar_tarefas(400)
    split_treino, split_cego = tarefas_400[:300], tarefas_400[300:400]
    brain = Brain_Cls()

    mem_fria = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite_v10(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=240)

    mem_tr = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite_v10(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=240)
    n_sonhos = v9.dreaming_soberano(qrag_tr, mem_tr, n_sonhos=100)
    print(f"\n[DREAMING] +{n_sonhos} sinteses | Engramas Abstratos: {len(mem_tr['engramas'])} | Q-RAG ativos: {int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    # Salva os engramas aprendidos para inspecao (estilo Chat_MEA_v6)
    Path("scripts_gerados").mkdir(exist_ok=True)
    Path("scripts_gerados/arc_engramas_v10.json").write_text(
        json.dumps([{"origem": e["origem"], "regime": e["regime"], "schema": str(e["schema"]), "score": e["score"], "sig": e["sig"]} for e in mem_tr["engramas"]], indent=2),
        encoding="utf-8",
    )

    res_tr = executar_suite_v10(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=240)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))

    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v10 — SPLIT CEGO (300..399)")
    print("=" * 98)
    print(f"Fria     -> Pass@1: {len(res_fria['p1']):2d}/100 | Pass@2: {len(rf):2d}/100 ({len(rf):.1f}%)")
    print(f"Treinada -> Pass@1: {len(res_tr['p1']):2d}/100 | Pass@2: {len(rt):2d}/100 ({len(rt):.1f}%)")
    if comuns:
        ev_f = [rf[t][0] for t in comuns]
        ev_t = [rt[t][0] for t in comuns]
        econ = (1.0 - (sum(ev_t) / max(1, sum(ev_f)))) * 100.0
        print(f"Eficiencia (Ev@1) nas {len(comuns)} comuns: Fria media={np.mean(ev_f):.1f} Ev | Treinada media={np.mean(ev_t):.1f} Ev | Economia: {econ:+.1f}%")
    ganhas = sorted(set(rt.keys()) - set(rf.keys()))
    perdidas = sorted(set(rf.keys()) - set(rt.keys()))
    if ganhas: print(f"Ineditas ganhas com treino ({len(ganhas)}): {', '.join(ganhas)}")
    if perdidas: print(f"Perdidas apos treino ({len(perdidas)}): {', '.join(perdidas)}")
    print("=" * 98)


if __name__ == "__main__":
    main()
