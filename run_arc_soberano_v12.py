# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v12 — 100% ZERO-LLM
Fix color_map(bg) + fill_color Dinamico + Periodic Diagonal + Simetria por Eixo + Cell Color-Nbr + RowCol Dir
"""

import json
import math
import time
from collections import Counter
from pathlib import Path

import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v10 as v10
import run_arc_soberano_v11 as v11


# ==============================================================================
# 1. CONTEXTO & INDUTORES v12 (100% GERAIS)
# ==============================================================================
def _resolve_fill_color(g: np.ndarray, ctx: dict) -> int:
    rule = ctx.get("fill_color_rule")
    bg = v9._detect_bg(g)
    if rule == "dom_in":
        return v9._dom_color(g, bg=bg)
    if rule == "rare_in":
        cnt = Counter(int(x) for x in g.flatten() if x != bg)
        return cnt.most_common()[-1][0] if cnt else ctx.get("fill_color", 1)
    if rule == "border_dom":
        borda = [int(x) for x in np.concatenate([g[0, :], g[-1, :], g[:, 0], g[:, -1]]) if x != bg]
        return Counter(borda).most_common(1)[0][0] if borda else ctx.get("fill_color", 1)
    if rule == "max_obj":
        objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
        return max(objs, key=lambda o: o["size"])["color"] if objs else ctx.get("fill_color", 1)
    if rule == "min_obj":
        objs = v9._extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
        return min(objs, key=lambda o: o["size"])["color"] if objs else ctx.get("fill_color", 1)
    return ctx.get("fill_color", 1)


def _induzir_fill_color_rule(pares_io: list) -> str | None:
    per_pair_new = []
    for gi, go in pares_io:
        if gi.shape != go.shape:
            return None
        bg = v9._detect_bg(gi)
        vals = [int(x) for x in go[(gi == bg) & (go != bg)]]
        if not vals:
            return None
        per_pair_new.append(Counter(vals).most_common(1)[0][0])
    if len(set(per_pair_new)) <= 1:
        return None  # Constante simples ja basta
    for rule in ("dom_in", "rare_in", "border_dom", "max_obj", "min_obj"):
        ok = True
        for (gi, _), target_c in zip(pares_io, per_pair_new):
            if _resolve_fill_color(gi, {"fill_color_rule": rule, "fill_color": target_c}) != target_c:
                ok = False
                break
        if ok:
            return rule
    return None


def _induzir_cmap_completo(pares_io: list) -> dict:
    # Mapeia TODAS as cores presentes em gi (inclusive bg se nao houver 0 ou se bg mudar)
    obs = {}
    for gi, go in pares_io:
        if gi.shape != go.shape:
            return {}
        for c_in in np.unique(gi):
            obs.setdefault(int(c_in), set()).update(int(x) for x in go[gi == c_in])
    if not obs or any(len(vs) != 1 for vs in obs.values()):
        return {}
    cmap = {c: next(iter(vs)) for c, vs in obs.items()}
    return cmap if any(k != v for k, v in cmap.items()) else {}


def _induzir_cell_nbr_color(pares_io: list):
    if len(pares_io) < 2:
        return None
    def _feat_grid(g, bg):
        p = np.pad(g, 1, mode="constant", constant_values=bg)
        h, w = g.shape
        feats = {}
        for r in range(h):
            for c in range(w):
                v = int(g[r, c])
                if v != bg:
                    continue
                n4c = [int(p[r + 1 + dr, c + 1 + dc]) for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if p[r + 1 + dr, c + 1 + dc] != bg]
                d4c = [int(p[r + 1 + dr, c + 1 + dc]) for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)) if p[r + 1 + dr, c + 1 + dc] != bg]
                if not n4c and not d4c:
                    continue
                un4 = n4c[0] if len(set(n4c)) == 1 else (0 if not n4c else -1)
                ud4 = d4c[0] if len(set(d4c)) == 1 else (0 if not d4c else -1)
                feats[(r, c)] = (un4, ud4)
        return feats

    ok_loo = True
    for hold in range(len(pares_io)):
        m_tr, ok_tr = {}, True
        for idx, (gi, go) in enumerate(pares_io):
            if idx == hold: continue
            bg = v9._detect_bg(gi)
            for (r, c), k in _feat_grid(gi, bg).items():
                vo = int(go[r, c])
                if k in m_tr and m_tr[k] != vo: ok_tr = False; break
                m_tr[k] = vo
            if not ok_tr: break
        if not ok_tr: ok_loo = False; break
        gi_h, go_h = pares_io[hold]; bg = v9._detect_bg(gi_h)
        fh = _feat_grid(gi_h, bg)
        pred = gi_h.copy()
        for (r, c), k in fh.items():
            if k in m_tr: pred[r, c] = m_tr[k]
        if not np.array_equal(pred, go_h): ok_loo = False; break
    if not ok_loo:
        return None
    full_map = {}
    for gi, go in pares_io:
        bg = v9._detect_bg(gi)
        for (r, c), k in _feat_grid(gi, bg).items():
            full_map[k] = int(go[r, c])
    return full_map if any(v != 0 for v in full_map.values()) else None


def _aplicar_cell_nbr_color(g: np.ndarray, mapa: dict) -> np.ndarray:
    bg = v9._detect_bg(g); p = np.pad(g, 1, mode="constant", constant_values=bg)
    h, w = g.shape; out = g.copy()
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg: continue
            n4c = [int(p[r + 1 + dr, c + 1 + dc]) for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if p[r + 1 + dr, c + 1 + dc] != bg]
            d4c = [int(p[r + 1 + dr, c + 1 + dc]) for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)) if p[r + 1 + dr, c + 1 + dc] != bg]
            if not n4c and not d4c: continue
            un4 = n4c[0] if len(set(n4c)) == 1 else (0 if not n4c else -1)
            ud4 = d4c[0] if len(set(d4c)) == 1 else (0 if not d4c else -1)
            if (un4, ud4) in mapa: out[r, c] = mapa[(un4, ud4)]
    return out


def _aplicar_row_col_dir(g: np.ndarray, info: tuple) -> np.ndarray:
    dir_map, order = info
    bg = v9._detect_bg(g); h, w = g.shape; out = g.copy()
    phases = ("h", "v") if order == "hv" else ("v", "h")
    for ph in phases:
        for r in range(h):
            for c in range(w):
                col = int(g[r, c])
                if col != bg and col in dir_map and dir_map[col] in (ph, "hv"):
                    if ph == "h":
                        for cc in range(w):
                            if out[r, cc] == bg: out[r, cc] = col
                    else:
                        for rr in range(h):
                            if out[rr, c] == bg: out[rr, c] = col
    return out


def _induzir_row_col_dir(pares_io: list):
    if len(pares_io) < 2: return None
    dir_map = {}
    for gi, go in pares_io:
        bg = v9._detect_bg(gi); h, w = gi.shape
        for r in range(h):
            for c in range(w):
                col = int(gi[r, c])
                if col == bg: continue
                row_full = all(go[r, cc] != bg for cc in range(w))
                col_full = all(go[rr, c] != bg for rr in range(h))
                d = "hv" if (row_full and col_full) else ("h" if row_full else ("v" if col_full else "none"))
                if col in dir_map and dir_map[col] != d:
                    return None
                dir_map[col] = d
    if not any(v != "none" for v in dir_map.values()):
        return None
    for order in ("hv", "vh"):
        if all(np.array_equal(_aplicar_row_col_dir(gi, (dir_map, order)), go) for gi, go in pares_io):
            return (dir_map, order)
    return None


def _op_repair_periodic_v12(g: np.ndarray, ctx: dict) -> np.ndarray:
    res = v9._op_repair_periodic(g, ctx)
    if not np.array_equal(res, g):
        return res
    bg = v9._detect_bg(g); occ = ctx.get("occluder_color")
    miss = (g == bg) if occ is None else ((g == bg) | (g == occ))
    if not np.any(miss): return g.copy()
    h, w = g.shape
    for mode in ("add", "sub"):
        for k in range(2, min(11, max(h, w))):
            tpl = np.full(k, -1, dtype=np.int32); ok = True
            for r in range(h):
                for c in range(w):
                    if miss[r, c]: continue
                    idx = (r + c) % k if mode == "add" else (r - c) % k
                    v = int(g[r, c])
                    if tpl[idx] == -1: tpl[idx] = v
                    elif tpl[idx] != v: ok = False; break
                if not ok: break
            if ok and not np.any(tpl == -1):
                out = g.copy()
                for r in range(h):
                    for c in range(w):
                        if miss[r, c]:
                            idx = (r + c) % k if mode == "add" else (r - c) % k
                            out[r, c] = tpl[idx]
                return out
    return g.copy()


def _op_complete_sym_v12(g: np.ndarray, ctx: dict) -> np.ndarray:
    res = v9._op_complete_sym_auto(g, ctx)
    if not np.array_equal(res, g):
        return res
    bg = v9._detect_bg(g); h, w = g.shape
    ys, xs = np.where(g != bg)
    if len(ys) < 3: return g.copy()
    r_mid = int(ys.min() + ys.max())
    c_mid = int(xs.min() + xs.max())
    for rs in range(r_mid - 2, r_mid + 3):
        for cs in range(c_mid - 2, c_mid + 3):
            out = g.copy(); conflito = False; mudou = False
            for r in range(h):
                for c in range(w):
                    if out[r, c] == bg:
                        for rr, cc in ((r, cs - c), (rs - r, c), (rs - r, cs - c)):
                            if 0 <= rr < h and 0 <= cc < w and g[rr, cc] != bg:
                                out[r, c] = g[rr, cc]; mudou = True; break
                    else:
                        for rr, cc in ((r, cs - c), (rs - r, c), (rs - r, cs - c)):
                            if 0 <= rr < h and 0 <= cc < w and g[rr, cc] != bg and g[rr, cc] != g[r, c]:
                                conflito = True; break
                    if conflito: break
                if conflito: break
            if not conflito and mudou:
                return out
    return g.copy()


def induzir_contexto_v12(pares_io: list) -> dict:
    ctx = v9.induzir_contexto(pares_io)
    if ctx["regime"] == "SAME_SHAPE":
        cmap_full = _induzir_cmap_completo(pares_io)
        if cmap_full:
            ctx["color_map"] = cmap_full
        ctx["fill_color_rule"] = _induzir_fill_color_rule(pares_io)
        ctx["cell_nbr_col"] = _induzir_cell_nbr_color(pares_io)
        ctx["row_col_dir"] = _induzir_row_col_dir(pares_io)
    else:
        ctx["fill_color_rule"] = None
        ctx["cell_nbr_col"] = None
        ctx["row_col_dir"] = None
    return ctx


# ==============================================================================
# 2. EXECUTOR + OVERRIDES DINAMICOS + LOO CORRIGIDO (00dbd492!)
# ==============================================================================
def executar_prog_v12(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    # Injeta fill_color dinamico para este grid especifico
    if ctx.get("fill_color_rule"):
        ctx_loc = dict(ctx)
        ctx_loc["fill_color"] = _resolve_fill_color(g_in, ctx)
    else:
        ctx_loc = ctx

    if prog == "apply_cell_nbr_col":
        m = ctx_loc.get("cell_nbr_col")
        return _aplicar_cell_nbr_color(g_in, m) if m else g_in.copy()
    if prog == "apply_row_col_dir":
        d = ctx_loc.get("row_col_dir")
        return _aplicar_row_col_dir(g_in, d) if d else g_in.copy()
    if prog == "complete_sym_auto":
        return _op_complete_sym_v12(g_in, ctx_loc)
    if prog == "repair_periodic":
        return _op_repair_periodic_v12(g_in, ctx_loc)
    if isinstance(prog, tuple) and prog[0] == "SEQ":
        cur = g_in
        for step in prog[1:]:
            cur = executar_prog_v12(step, cur, ctx)
        return cur
    return v10.executar_prog_v10(prog, g_in, ctx_loc)


def _loo_residuo_v12(prog, pares_io: list, ctx: dict) -> bool:
    if len(pares_io) < 3 or not (isinstance(prog, tuple) and prog[0] == "SEQ"):
        return True
    last = prog[-1]
    if not (isinstance(last, tuple) and last[0] in ("RESIDUE_CMAP", "RESIDUE_OBJ")):
        return True
    prefix = prog[1] if len(prog) == 3 else ("SEQ",) + prog[1:-1]
    try:
        preds_pre = [executar_prog_v12(prefix, gi, ctx) for gi, _ in pares_io]
    except Exception:
        return False

    if last[0] == "RESIDUE_CMAP":
        for hold in range(len(pares_io)):
            sub_p = [preds_pre[j] for j in range(len(pares_io)) if j != hold]
            sub_g = [pares_io[j][1] for j in range(len(pares_io)) if j != hold]
            cm = v10._induzir_cmap_residuo(sub_p, sub_g)
            if cm is None: return False
            if not np.array_equal(executar_prog_v12(cm, preds_pre[hold], ctx), pares_io[hold][1]):
                return False
        return True

    if last[0] == "RESIDUE_OBJ":
        ew_req, feat_req, mapa_t = last[1]
        # So bloqueia por LOO em bbox_shape ou se mapa tiver quase 1 chave por objeto (overfit)
        total_objs = sum(len(v9._extrair_cc(p, eight_way=ew_req, por_cor=True, bg=v9._detect_bg(p))) for p in preds_pre)
        if feat_req != "bbox_shape" and len(mapa_t) < total_objs:
            return True
        for hold in range(len(pares_io)):
            sub_res = [(preds_pre[j], pares_io[j][1]) for j in range(len(pares_io)) if j != hold]
            rs = v9._induzir_regras_objetos(sub_res)
            match = [r for r in rs if r[0] == ew_req and r[1] == feat_req]
            if not match: return False
            r_sub = ("RESIDUE_OBJ", (match[0][0], match[0][1], tuple(sorted(match[0][2].items()))))
            if not np.array_equal(executar_prog_v12(r_sub, preds_pre[hold], ctx), pares_io[hold][1]):
                return False
        return True
    return True


def resolver_tarefa_v12(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 240) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto_v12(pares)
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
        if ok and v11._tem_residuo_literal(prog) and not _loo_residuo_v12(prog, pares, ctx):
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
            try: preds.append(executar_prog_v12(prog, gi, ctx))
            except Exception: return False, 0.0, None
        return _registrar_preds(prog, preds, from_engram=from_engram)

    # 0. Verificadores & Indutores Deterministicos v12
    for ind_op in ("apply_obj_rule_0", "apply_obj_rule_1", "apply_shrink_obj_rule", "apply_shift_rule", "apply_slide_rule", "apply_cell_rule", "apply_cell_nbr_col", "apply_row_col_dir", "split_truth_table", "apply_color_map", "color_by_obj_size", "complete_sym_auto", "repair_periodic"):
        if _parar(): break
        if ind_op == "apply_obj_rule_0" and not ctx["obj_rules"]: continue
        if ind_op == "apply_obj_rule_1" and len(ctx["obj_rules"]) < 2: continue
        if ind_op == "apply_shrink_obj_rule" and not ctx["shrink_obj_rule"]: continue
        if ind_op == "apply_shift_rule" and not ctx["shift_rule"]: continue
        if ind_op == "apply_slide_rule" and not ctx["slide_rule"]: continue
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
                        pr = [executar_prog_v12(pre_g, gi, ctx) for gi, _ in pares]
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
                    try: preds2.append(executar_prog_v12(op2, g1, ctx))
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
                        try: preds3.append(executar_prog_v12(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec: _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                preds_s = []
                try:
                    preds_s = [executar_prog_v12(prog_ok, gi, ctx) for gi, _ in sub_pares]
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


def executar_suite_v12(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=240) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | ENGRAMAS={len(mem.get('engramas', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_v12(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog_v12(prog, ti, ctx)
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
    print("MOTOR ARC-AGI-1 SOBERANO v12 (CMAP COMPLETO + FILL DINAMICO + PERIODIC DIAG + SYM EIXO + NBR COR)")
    print("=" * 98)
    tarefas_400 = v9.carregar_tarefas(400)
    split_treino, split_cego = tarefas_400[:300], tarefas_400[300:400]
    brain = Brain_Cls()

    mem_fria = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite_v12(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=240)

    mem_tr = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite_v12(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=240)
    n_sonhos = v9.dreaming_soberano(qrag_tr, mem_tr, n_sonhos=100)
    v11.salvar_engramas(mem_tr["engramas"], Path("scripts_gerados/arc_engramas_v12.json"))
    print(f"\n[DREAMING] +{n_sonhos} sinteses | Engramas={len(mem_tr['engramas'])} | Q-RAG ativos={int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    res_tr = executar_suite_v12(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=240)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))
    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v12 — SPLIT CEGO (300..399)")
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
