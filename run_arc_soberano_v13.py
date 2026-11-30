# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v13 — 100% ZERO-LLM
Indutor Autonomo de Kernel Local (3x3/5x5 LOO) + Indutor Relacional entre Objetos + Dreaming Direcionado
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


# ==============================================================================
# 1. INDUTOR AUTONOMO DE KERNEL LOCAL (3x3 / 5x5 COM LOO ESTRITO)
# ==============================================================================
def _extrair_ancoras_kernel(g: np.ndarray, bg: int, mode: str) -> list[tuple[int, int, int]]:
    if mode == "singletons":
        objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
        return [ob["pixels"][0] for ob in objs if ob["size"] == 1]
    h, w = g.shape
    return [(r, c, int(g[r, c])) for r in range(h) for c in range(w) if g[r, c] != bg]


def _aprender_kernels_de_pares(pares_io: list, rad: int, mode: str, only_bg: bool):
    kernels_por_cor = {}
    conflito = set()
    mudou_por_cor = set()

    for gi, go in pares_io:
        if gi.shape != go.shape:
            return None
        bg = v9._detect_bg(gi)
        h, w = gi.shape
        ancs = _extrair_ancoras_kernel(gi, bg, mode)
        if not ancs:
            continue
        for r, c, col in ancs:
            if col in conflito:
                continue
            win = {}
            mudou = False
            for dr in range(-rad, rad + 1):
                for dc in range(-rad, rad + 1):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        vo = int(go[nr, nc])
                        if vo != bg:
                            if not only_bg or gi[nr, nc] == bg or (dr == 0 and dc == 0):
                                win[(dr, dc)] = vo
                                if vo != int(gi[nr, nc]):
                                    mudou = True
            if not win:
                continue
            if col not in kernels_por_cor:
                kernels_por_cor[col] = win
            elif kernels_por_cor[col] != win:
                conflito.add(col)
                kernels_por_cor.pop(col, None)
            if mudou:
                mudou_por_cor.add(col)

    validos = {c: w for c, w in kernels_por_cor.items() if c not in conflito and c in mudou_por_cor}
    return validos if validos else None


def _aplicar_kernel_local(g: np.ndarray, info: tuple) -> np.ndarray:
    rad, mode, only_bg, kernels = info
    bg = v9._detect_bg(g)
    h, w = g.shape
    out = g.copy()
    for r, c, col in _extrair_ancoras_kernel(g, bg, mode):
        if col not in kernels:
            continue
        for (dr, dc), val in kernels[col].items():
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                if not only_bg or out[nr, nc] == bg:
                    out[nr, nc] = val
    return out


def _induzir_kernel_local(pares_io: list):
    if len(pares_io) < 2:
        return None
    for rad in (1, 2):
        for mode in ("singletons", "all_nonbg"):
            for only_bg in (True, False):
                # Valida LOO
                ok_loo = True
                for hold in range(len(pares_io)):
                    sub = [pares_io[j] for j in range(len(pares_io)) if j != hold]
                    k_sub = _aprender_kernels_de_pares(sub, rad, mode, only_bg)
                    if not k_sub:
                        ok_loo = False; break
                    pred_h = _aplicar_kernel_local(pares_io[hold][0], (rad, mode, only_bg, k_sub))
                    if not np.array_equal(pred_h, pares_io[hold][1]):
                        ok_loo = False; break
                if ok_loo:
                    k_full = _aprender_kernels_de_pares(pares_io, rad, mode, only_bg)
                    if k_full and all(np.array_equal(_aplicar_kernel_local(gi, (rad, mode, only_bg, k_full)), go) for gi, go in pares_io):
                        return (rad, mode, only_bg, k_full)
    return None


# ==============================================================================
# 2. INDUTORES RELACIONAIS ENTRE OBJETOS (objs(IN) -> objs(OUT))
# ==============================================================================
def _extrair_furos_componentes(g: np.ndarray, ob: dict, bg: int) -> list[dict]:
    r0, c0, r1, c1 = ob["bbox"]
    bh, bw = r1 - r0 + 1, c1 - c0 + 1
    if bh < 3 or bw < 3:
        return []
    sub = np.ones((bh, bw), dtype=bool)
    for r, c, _ in ob["pixels"]:
        sub[r - r0, c - c0] = False
    vis = np.zeros((bh, bw), dtype=bool); q = deque()
    for r in range(bh):
        for c in (0, bw - 1):
            if sub[r, c] and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    for c in range(bw):
        for r in (0, bh - 1):
            if sub[r, c] and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < bh and 0 <= nc < bw and not vis[nr, nc] and sub[nr, nc]:
                vis[nr, nc] = True; q.append((nr, nc))
    holes_mask = sub & (~vis)
    furos = []
    for r in range(bh):
        for c in range(bw):
            if holes_mask[r, c]:
                pix = []; qh = deque([(r, c)]); holes_mask[r, c] = False
                while qh:
                    cr, cc = qh.popleft(); pix.append((r0 + cr, c0 + cc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < bh and 0 <= nc < bw and holes_mask[nr, nc]:
                            holes_mask[nr, nc] = False; qh.append((nr, nc))
                rs = [p[0] for p in pix]; cs = [p[1] for p in pix]
                mr, mc = min(rs), min(cs)
                sig = tuple(sorted((pr - mr, pc - mc) for pr, pc in pix))
                furos.append({"pixels": pix, "sig": sig, "size": len(pix)})
    return furos


def _aplicar_fit_holes(g: np.ndarray) -> np.ndarray:
    bg = v9._detect_bg(g)
    objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if len(objs) < 2:
        return g.copy()
    furos, base_ids = [], set()
    for idx_o, ob in enumerate(objs):
        fs = _extrair_furos_componentes(g, ob, bg)
        if fs:
            furos.extend(fs)
            base_ids.add(idx_o)
    if not furos:
        return g.copy()

    out = g.copy()
    usados = set()
    for idx_o, ob in enumerate(objs):
        if idx_o in base_ids:
            continue
        # So move objetos fora do interior da bbox da base ou de cor diferente
        sig_ob = v9._obj_shape_sig(ob)
        for idx_f, furo in enumerate(furos):
            if idx_f not in usados and furo["sig"] == sig_ob:
                usados.add(idx_f)
                for r, c, _ in ob["pixels"]:
                    out[r, c] = bg
                for r, c in furo["pixels"]:
                    out[r, c] = ob["color"]
                break
    return out


def _aplicar_center_in_bbox(g: np.ndarray, anchor_mode: str) -> np.ndarray:
    bg = v9._detect_bg(g)
    objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if len(objs) < 2:
        return g.copy()
    if anchor_mode == "singletons":
        ancs = [o for o in objs if o["size"] == 1]
        mobs = [o for o in objs if o["size"] >= 2]
    elif anchor_mode == "rare_color_pts":
        cnt = Counter(int(x) for x in g.flatten() if x != bg)
        if len(cnt) < 2: return g.copy()
        rc = cnt.most_common()[-1][0]
        ancs = [o for o in objs if o["color"] == rc]
        mobs = [o for o in objs if o["color"] != rc]
    else:
        return g.copy()
    if len(ancs) < 2 or len(mobs) != 1:
        return g.copy()

    mob = mobs[0]
    ar0 = min(o["bbox"][0] for o in ancs); ac0 = min(o["bbox"][1] for o in ancs)
    ar1 = max(o["bbox"][2] for o in ancs); ac1 = max(o["bbox"][3] for o in ancs)
    mr0, mc0, mr1, mc1 = mob["bbox"]
    dr = ((ar0 + ar1) - (mr0 + mr1)) // 2
    dc = ((ac0 + ac1) - (mc0 + mc1)) // 2
    h, w = g.shape
    out = g.copy()
    for r, c, _ in mob["pixels"]:
        out[r, c] = bg
    for r, c, v in mob["pixels"]:
        nr, nc = r + dr, c + dc
        if not (0 <= nr < h and 0 <= nc < w) or out[nr, nc] != bg:
            return g.copy()
        out[nr, nc] = v
    return out


def _aplicar_align_anchor(g: np.ndarray, info: tuple) -> np.ndarray:
    anc_sel, axis_mode = info
    bg = v9._detect_bg(g)
    objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if len(objs) < 2:
        return g.copy()
    if anc_sel == "rightmost": anc = max(objs, key=lambda o: o["bbox"][3])
    elif anc_sel == "leftmost": anc = min(objs, key=lambda o: o["bbox"][1])
    elif anc_sel == "topmost": anc = min(objs, key=lambda o: o["bbox"][0])
    elif anc_sel == "bottommost": anc = max(objs, key=lambda o: o["bbox"][2])
    elif anc_sel == "max_size": anc = max(objs, key=lambda o: o["size"])
    elif anc_sel == "min_size": anc = min(objs, key=lambda o: o["size"])
    elif anc_sel == "median_r": anc = sorted(objs, key=lambda o: o["bbox"][0])[len(objs) // 2]
    elif anc_sel == "median_c": anc = sorted(objs, key=lambda o: o["bbox"][1])[len(objs) // 2]
    elif isinstance(anc_sel, int):
        cands = [o for o in objs if o["color"] == anc_sel]
        if not cands: return g.copy()
        anc = cands[0]
    else:
        return g.copy()

    ar0, ac0, ar1, ac1 = anc["bbox"]
    out = np.full_like(g, bg)
    h, w = g.shape
    for ob in objs:
        r0, c0, r1, c1 = ob["bbox"]
        dr, dc = 0, 0
        if axis_mode == "align_r0": dr = ar0 - r0
        elif axis_mode == "align_rc": dr = ((ar0 + ar1) - (r0 + r1)) // 2
        elif axis_mode == "align_c0": dc = ac0 - c0
        elif axis_mode == "align_cc": dc = ((ac0 + ac1) - (c0 + c1)) // 2
        for r, c, v in ob["pixels"]:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < h and 0 <= nc < w):
                return g.copy()
            out[nr, nc] = v
    return out


def _induzir_relacional_objetos(pares_io: list) -> dict:
    res = {"fit_holes": False, "center_bbox": None, "align_anchor": None}
    if all(np.array_equal(_aplicar_fit_holes(gi), go) for gi, go in pares_io) and any(not np.array_equal(gi, go) for gi, go in pares_io):
        res["fit_holes"] = True
        return res
    for amode in ("singletons", "rare_color_pts"):
        if all(np.array_equal(_aplicar_center_in_bbox(gi, amode), go) for gi, go in pares_io):
            res["center_bbox"] = amode
            return res
    # Testa ancoras gerais (cor fixa apenas se presente em todos os pares)
    comuns_cols = set.intersection(*[{int(x) for x in np.unique(gi) if x != v9._detect_bg(gi)} for gi, _ in pares_io])
    anc_sels = ("rightmost", "leftmost", "topmost", "bottommost", "max_size", "min_size", "median_r", "median_c") + tuple(sorted(comuns_cols))
    for anc_sel in anc_sels:
        for axis_mode in ("align_r0", "align_rc", "align_c0", "align_cc"):
            if all(np.array_equal(_aplicar_align_anchor(gi, (anc_sel, axis_mode)), go) for gi, go in pares_io):
                res["align_anchor"] = (anc_sel, axis_mode)
                return res
    return res


# ==============================================================================
# 3. CONTEXTO, EXECUTOR E RESOLVEDOR v13
# ==============================================================================
def induzir_contexto_v13(pares_io: list) -> dict:
    ctx = v12.induzir_contexto_v12(pares_io)
    ctx["kernel_local"] = None
    ctx["rel_fit_holes"] = False
    ctx["rel_center_bbox"] = None
    ctx["rel_align_anchor"] = None

    if ctx["regime"] == "SAME_SHAPE":
        if ctx["px_eq"]:
            rel = _induzir_relacional_objetos(pares_io)
            ctx["rel_fit_holes"] = rel["fit_holes"]
            ctx["rel_center_bbox"] = rel["center_bbox"]
            ctx["rel_align_anchor"] = rel["align_anchor"]
        elif all(np.sum(go != v9._detect_bg(gi)) > np.sum(gi != v9._detect_bg(gi)) for gi, go in pares_io):
            ctx["kernel_local"] = _induzir_kernel_local(pares_io)
    return ctx


def executar_prog_v13(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    if prog == "apply_kernel_local":
        kl = ctx.get("kernel_local")
        return _aplicar_kernel_local(g_in, kl) if kl else g_in.copy()
    if prog == "apply_rel_fit_holes":
        return _aplicar_fit_holes(g_in)
    if prog == "apply_rel_center_bbox":
        cm = ctx.get("rel_center_bbox")
        return _aplicar_center_in_bbox(g_in, cm) if cm else g_in.copy()
    if prog == "apply_rel_align_anchor":
        aa = ctx.get("rel_align_anchor")
        return _aplicar_align_anchor(g_in, aa) if aa else g_in.copy()
    if isinstance(prog, tuple) and prog[0] == "SEQ":
        cur = g_in
        for step in prog[1:]:
            cur = executar_prog_v13(step, cur, ctx)
        return cur
    return v12.executar_prog_v12(prog, g_in, ctx)


def resolver_tarefa_v13(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 240) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto_v13(pares)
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

    def _registrar_preds(prog, preds, from_engram: bool = False):
        nonlocal evals, ev_p1
        if prog in testados or _parar(): return False, 0.0, None
        evals += 1; testados.add(prog)
        ok, fit = v9._avaliar_preds(preds, pares)
        if ok and v11._tem_residuo_literal(prog) and not v12._loo_residuo_v12(prog, pares, ctx):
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
            try: preds.append(executar_prog_v13(prog, gi, ctx))
            except Exception: return False, 0.0, None
        return _registrar_preds(prog, preds, from_engram=from_engram)

    # 0. Indutores Autonomos v13 (inclui Kernel 3x3/5x5 LOO e Relacionais de Objetos)
    ind_list = (
        "apply_obj_rule_0", "apply_obj_rule_1", "apply_shrink_obj_rule",
        "apply_shift_rule", "apply_slide_rule",
        "apply_rel_fit_holes", "apply_rel_center_bbox", "apply_rel_align_anchor",
        "apply_kernel_local", "apply_cell_rule", "apply_cell_nbr_col", "apply_row_col_dir",
        "split_truth_table", "apply_color_map", "color_by_obj_size",
        "complete_sym_auto", "repair_periodic",
    )
    for ind_op in ind_list:
        if _parar(): break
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

    # 2. Engramas Abstratos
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
                        pr = [executar_prog_v13(pre_g, gi, ctx) for gi, _ in pares]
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
                    try: preds2.append(executar_prog_v13(op2, g1, ctx))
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
                        try: preds3.append(executar_prog_v13(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec: _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                try:
                    preds_s = [executar_prog_v13(prog_ok, gi, ctx) for gi, _ in sub_pares]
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


def dreaming_direcionado_v13(qrag, mem: dict, n_sonhos: int = 100) -> int:
    n_base = v9.dreaming_soberano(qrag, mem, n_sonhos=n_sonhos // 2)
    rng = random.Random(3030 + mem.get("passadas", 0))
    itens, cnt = [], 0
    engramas_seq = [e for e in mem.get("engramas", []) if isinstance(e["schema"], tuple) and e["schema"][0] == "SEQ"]
    for idx in range(n_sonhos // 2):
        h, w = rng.randint(6, 11), rng.randint(6, 11)
        g_in = np.zeros((h, w), dtype=np.int32)
        for _ in range(rng.randint(2, 4)):
            r0, c0 = rng.randint(0, h - 3), rng.randint(0, w - 3)
            g_in[r0:r0 + rng.randint(1, 3), c0:c0 + rng.randint(1, 3)] = rng.randint(1, 5)
        ctx_d = {"bg": 0, "fill_color": rng.randint(1, 5), "out_dom": rng.randint(1, 5), "color_map": {}, "size_palette": [], "obj_rules": [], "shrink_obj_rule": None, "shift_rule": None, "slide_rule": None, "cell_rule": None, "split_tt": None, "occluder_color": None, "scale_factor": (1, 1), "down_factor": (1, 1), "regime": "SAME_SHAPE", "px_eq": False, "is_erase": False, "fill_color_rule": None, "cell_nbr_col": None, "row_col_dir": None, "kernel_local": None, "rel_fit_holes": False, "rel_center_bbox": None, "rel_align_anchor": None}
        if engramas_seq:
            e = rng.choice(engramas_seq)
            prog = e["schema"]
            if any(isinstance(s, tuple) and str(s[0]).startswith("RESIDUE_") for s in prog[1:]):
                continue
        else:
            prog = ("SEQ", rng.choice(["fill_enclosed", "outline_8"]), rng.choice(["rot90", "flip_h"]))
        try:
            g_out = executar_prog_v13(prog, g_in, ctx_d)
        except Exception:
            continue
        if np.array_equal(g_in, g_out) or g_out.size == 0:
            continue
        sig = v9.assinatura_task([(g_in, g_out)], ctx_d)
        steps = prog[1:]
        tags = " ".join(f"||SEQ{i+1}={s}||" for i, s in enumerate(steps) if isinstance(s, str))
        itens.append((f"dream_dir_{mem['passadas']}_{idx}", f"{sig} {tags}", "arc_dream", 0.45))
        cnt += 1
    if itens:
        qrag.remember_batch(itens, auto_save=False, exact_tokens=True)
    return n_base + cnt


def executar_suite_v13(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=240) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | ENGRAMAS={len(mem.get('engramas', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_v13(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog_v13(prog, ti, ctx)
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
    print("MOTOR ARC-AGI-1 SOBERANO v13 (KERNEL LOCAL 3x3/5x5 LOO + RELACIONAL OBJETOS)")
    print("=" * 98)
    tarefas_400 = v9.carregar_tarefas(400)
    split_treino, split_cego = tarefas_400[:300], tarefas_400[300:400]
    brain = Brain_Cls()

    mem_fria = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite_v13(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=240)

    mem_tr = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite_v13(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=240)
    n_sonhos = dreaming_direcionado_v13(qrag_tr, mem_tr, n_sonhos=100)
    v11.salvar_engramas(mem_tr["engramas"], Path("scripts_gerados/arc_engramas_v13.json"))
    print(f"\n[DREAMING] +{n_sonhos} sinteses | Engramas={len(mem_tr['engramas'])} | Q-RAG ativos={int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    res_tr = executar_suite_v13(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=240)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))
    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v13 — SPLIT CEGO (300..399)")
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
