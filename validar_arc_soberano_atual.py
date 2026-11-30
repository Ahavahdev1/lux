# -*- coding: utf-8 -*-
"""
VALIDACAO DO ESTADO ATUAL DA MEA EM C:\MEA_Soberano_Clean (SEM ALTERAR NADA)
1. Confirma caminhos exatos carregados por `import mea`
2. Audita comportamento atual de Q-RAG e QuantumBrain em C:\MEA_Soberano_Clean
3. Roda baseline ARC-AGI-1 cego (60 treino + 40 split cego) usando a API atual
"""

import inspect
import io
import json
import math
import random
import re
import time
import zipfile
from collections import Counter, deque
from pathlib import Path

import httpx
import numpy as np
import mea
from mea import QuantumBrain, QuantumFractalMemory1M

CACHE_EXISTENTE = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1")
CACHE_LOCAL = Path("_datasets_cache/arc_agi_1")
MAX_GRID = 30


def carregar_tarefas(n: int = 100) -> list[tuple[str, dict]]:
    pasta = CACHE_EXISTENTE if len(list(CACHE_EXISTENTE.glob("*.json"))) >= n else CACHE_LOCAL
    pasta.mkdir(parents=True, exist_ok=True)
    arqs = sorted(pasta.glob("*.json"))
    if len(arqs) < n:
        print(f"Baixando tarefas ARC-AGI-1 ({n})...", flush=True)
        with httpx.Client(follow_redirects=True, timeout=60.0) as client:
            rz = client.get("https://github.com/fchollet/ARC-AGI/archive/refs/heads/master.zip")
            rz.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                for nm in [x for x in sorted(zf.namelist()) if "/data/training/" in x and x.endswith(".json")][:max(n, 100)]:
                    dest = pasta / Path(nm).name
                    if not dest.exists():
                        dest.write_bytes(zf.read(nm))
        arqs = sorted(pasta.glob("*.json"))
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in arqs[:n]]


def _dom_color(g: np.ndarray) -> int:
    vals = [int(x) for x in g.flatten() if x != 0]
    return Counter(vals).most_common(1)[0][0] if vals else 1


def _extrair_objetos(g: np.ndarray, por_cor: bool = True) -> list[dict]:
    h, w = g.shape
    vis = np.zeros((h, w), dtype=bool)
    objs = []
    for r in range(h):
        for c in range(w):
            if g[r, c] != 0 and not vis[r, c]:
                cor = int(g[r, c])
                q = deque([(r, c)])
                vis[r, c] = True
                pix = []
                while q:
                    cr, cc = q.popleft()
                    pix.append((cr, cc, int(g[cr, cc])))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] != 0:
                            if not por_cor or g[nr, nc] == cor:
                                vis[nr, nc] = True
                                q.append((nr, nc))
                rs, cs = [p[0] for p in pix], [p[1] for p in pix]
                objs.append({"color": cor, "size": len(pix), "pixels": pix, "bbox": (min(rs), min(cs), max(rs), max(cs))})
    return objs


def induzir_contexto_pares(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    ctx = {"color_map": {}, "fill_color": None, "out_dom_color": None, "size_palette": []}
    out_vals, new_on_zero = [], []
    for gi, go in pares_io:
        out_vals.extend(int(x) for x in go.flatten() if x != 0)
        if gi.shape == go.shape:
            new_on_zero.extend(int(x) for x in go[(gi == 0) & (go != 0)])
    if out_vals:
        ctx["out_dom_color"] = Counter(out_vals).most_common(1)[0][0]
    if new_on_zero:
        ctx["fill_color"] = Counter(new_on_zero).most_common(1)[0][0]
    elif ctx["out_dom_color"] is not None:
        ctx["fill_color"] = ctx["out_dom_color"]

    if all(gi.shape == go.shape for gi, go in pares_io):
        obs: dict[int, set[int]] = {}
        for gi, go in pares_io:
            for c_in in np.unique(gi):
                if c_in != 0:
                    obs.setdefault(int(c_in), set()).update(int(x) for x in go[gi == c_in])
        cmap = {c: next(iter(vs)) for c, vs in obs.items() if len(vs) == 1}
        if cmap and any(k != v for k, v in cmap.items()):
            ctx["color_map"] = cmap

        rank_obs: dict[int, Counter] = {}
        for gi, go in pares_io:
            objs = sorted(_extrair_objetos(gi, por_cor=True), key=lambda o: o["size"], reverse=True)
            for rk, ob in enumerate(objs):
                cores_out = [int(go[r, c]) for r, c, _ in ob["pixels"] if go[r, c] != 0]
                if cores_out:
                    rank_obs.setdefault(rk, Counter())[Counter(cores_out).most_common(1)[0][0]] += 1
        if rank_obs:
            pal = [rank_obs[k].most_common(1)[0][0] for k in sorted(rank_obs.keys())]
            if len(set(pal)) >= 2:
                ctx["size_palette"] = pal
    return ctx


def _op_apply_color_map(g, ctx):
    cmap = ctx.get("color_map", {})
    if not cmap: return g.copy()
    out = g.copy()
    for k, v in cmap.items(): out[g == k] = v
    return out


def _op_color_by_obj_size(g, ctx):
    pal = ctx.get("size_palette", [])
    if not pal: return g.copy()
    out = g.copy()
    for rk, ob in enumerate(sorted(_extrair_objetos(g, por_cor=True), key=lambda o: o["size"], reverse=True)):
        if rk < len(pal):
            for r, c, _ in ob["pixels"]: out[r, c] = pal[rk]
    return out


def _op_fill_enclosed(g, ctx):
    h, w = g.shape
    vis = np.zeros((h, w), dtype=bool)
    q = deque()
    for r in range(h):
        for c in (0, w - 1):
            if g[r, c] == 0 and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    for c in range(w):
        for r in (0, h - 1):
            if g[r, c] == 0 and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] == 0:
                vis[nr, nc] = True; q.append((nr, nc))
    out = g.copy()
    out[(g == 0) & (~vis)] = ctx.get("fill_color") or _dom_color(g)
    return out


def _op_repair_periodic_0(g, ctx):
    h, w = g.shape
    if not np.any(g == 0): return g.copy()
    for ph in range(2, min(11, h // 2 + 1)):
        for pw in range(2, min(11, w // 2 + 1)):
            tpl = np.full((ph, pw), -1, dtype=np.int32)
            ok = True
            for r in range(h):
                for c in range(w):
                    v = int(g[r, c])
                    if v == 0: continue
                    if tpl[r % ph, c % pw] == -1: tpl[r % ph, c % pw] = v
                    elif tpl[r % ph, c % pw] != v: ok = False; break
                if not ok: break
            if ok and not np.any(tpl == -1):
                out = g.copy()
                for r in range(h):
                    for c in range(w):
                        if out[r, c] == 0: out[r, c] = tpl[r % ph, c % pw]
                return out
    return g.copy()


def _op_connect_hv(g, ctx):
    out = g.copy(); h, w = g.shape
    for r in range(h):
        d = {}
        for c in range(w):
            if g[r, c] != 0: d.setdefault(int(g[r, c]), []).append(c)
        for cor, cs in d.items():
            if len(cs) >= 2:
                for cm in range(cs[0] + 1, cs[-1]):
                    if out[r, cm] == 0: out[r, cm] = cor
    for c in range(w):
        d = {}
        for r in range(h):
            if g[r, c] != 0: d.setdefault(int(g[r, c]), []).append(r)
        for cor, rs in d.items():
            if len(rs) >= 2:
                for rm in range(rs[0] + 1, rs[-1]):
                    if out[rm, c] == 0: out[rm, c] = cor
    return out


def _op_connect_diag(g, ctx):
    out = g.copy(); h, w = g.shape
    pts_c = {}
    for r in range(h):
        for c in range(w):
            if g[r, c] != 0: pts_c.setdefault(int(g[r, c]), []).append((r, c))
    for cor, pts in pts_c.items():
        for i in range(len(pts)):
            r1, c1 = pts[i]
            for j in range(i + 1, len(pts)):
                r2, c2 = pts[j]
                dr, dc = r2 - r1, c2 - c1
                if dr != 0 and abs(dr) == abs(dc):
                    sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                    for step in range(1, abs(dr)):
                        if out[r1 + sr * step, c1 + sc * step] == 0: out[r1 + sr * step, c1 + sc * step] = cor
    return out


def _op_crop_least(g, ctx):
    counts = Counter(int(x) for x in g.flatten() if x != 0)
    if not counts: return g.copy()
    ys, xs = np.where(g == counts.most_common()[-1][0])
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def _op_crop_nz(g, ctx):
    ys, xs = np.where(g != 0)
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy() if len(ys) else g.copy()


def _op_self_tile(g, ctx):
    h, w = g.shape
    if h * h > MAX_GRID or w * w > MAX_GRID: return g.copy()
    out = np.zeros((h * h, w * w), dtype=g.dtype)
    for r in range(h):
        for c in range(w):
            if g[r, c] != 0: out[r * h:(r + 1) * h, c * w:(c + 1) * w] = g
    return out


def _op_gravity(g, direction):
    out = np.zeros_like(g); h, w = g.shape
    if direction in ("down", "up"):
        for c in range(w):
            nz = [g[r, c] for r in range(h) if g[r, c] != 0]
            if direction == "down":
                for i, v in enumerate(reversed(nz)): out[h - 1 - i, c] = v
            else:
                for i, v in enumerate(nz): out[i, c] = v
    else:
        for r in range(h):
            nz = [g[r, c] for c in range(w) if g[r, c] != 0]
            if direction == "right":
                for i, v in enumerate(reversed(nz)): out[r, w - 1 - i] = v
            else:
                for i, v in enumerate(nz): out[r, i] = v
    return out


def _split_comb(g, ctx, axis, mode):
    h, w = g.shape
    if axis == 0:
        d = next((r for r in range(1, h - 1) if len(set(g[r, :])) == 1 and g[r, 0] != 0), None)
        a, b = (g[:d, :], g[d + 1:, :]) if d is not None else ((g[:h // 2, :], g[h // 2:, :]) if h % 2 == 0 else (None, None))
    else:
        d = next((c for c in range(1, w - 1) if len(set(g[:, c])) == 1 and g[0, c] != 0), None)
        a, b = (g[:, :d], g[:, d + 1:]) if d is not None else ((g[:, :w // 2], g[:, w // 2:]) if w % 2 == 0 else (None, None))
    if a is None or b is None or a.shape != b.shape: return g.copy()
    ma, mb = (a != 0), (b != 0)
    m = (ma & mb) if mode == "and" else ((ma | mb) if mode == "or" else (ma ^ mb))
    out = np.zeros_like(a); out[m] = ctx.get("out_dom_color") or _dom_color(a)
    return out


PRIMITIVAS = {
    "apply_color_map": (_op_apply_color_map, "color"),
    "color_by_obj_size": (_op_color_by_obj_size, "color"),
    "fill_enclosed": (_op_fill_enclosed, "fill"),
    "repair_periodic_0": (_op_repair_periodic_0, "sym"),
    "connect_hv": (_op_connect_hv, "sym"),
    "connect_diag": (_op_connect_diag, "sym"),
    "crop_least_freq": (_op_crop_least, "shrink"),
    "crop_nonzero": (_op_crop_nz, "shrink"),
    "self_tile": (_op_self_tile, "grow"),
    "tile_2x2": (lambda g, c: np.tile(g, (2, 2)) if g.shape[0] * 2 <= MAX_GRID and g.shape[1] * 2 <= MAX_GRID else g.copy(), "grow"),
    "mirror_concat_h": (lambda g, c: np.hstack([g, np.fliplr(g)]) if g.shape[1] * 2 <= MAX_GRID else g.copy(), "grow"),
    "mirror_concat_v": (lambda g, c: np.vstack([g, np.flipud(g)]) if g.shape[0] * 2 <= MAX_GRID else g.copy(), "grow"),
    "rot90": (lambda g, c: np.rot90(g, 1).copy(), "geom"),
    "rot180": (lambda g, c: np.rot90(g, 2).copy(), "geom"),
    "rot270": (lambda g, c: np.rot90(g, 3).copy(), "geom"),
    "flip_h": (lambda g, c: np.fliplr(g).copy(), "geom"),
    "flip_v": (lambda g, c: np.flipud(g).copy(), "geom"),
    "gravity_down": (lambda g, c: _op_gravity(g, "down"), "phys"),
    "gravity_up": (lambda g, c: _op_gravity(g, "up"), "phys"),
    "gravity_left": (lambda g, c: _op_gravity(g, "left"), "phys"),
    "gravity_right": (lambda g, c: _op_gravity(g, "right"), "phys"),
    "split_v_and": (lambda g, c: _split_comb(g, c, 0, "and"), "shrink"),
    "split_v_or": (lambda g, c: _split_comb(g, c, 0, "or"), "shrink"),
    "split_v_xor": (lambda g, c: _split_comb(g, c, 0, "xor"), "shrink"),
    "split_h_and": (lambda g, c: _split_comb(g, c, 1, "and"), "shrink"),
    "split_h_or": (lambda g, c: _split_comb(g, c, 1, "or"), "shrink"),
    "split_h_xor": (lambda g, c: _split_comb(g, c, 1, "xor"), "shrink"),
}


def auditar_ambiente_soberano():
    print("=" * 90)
    print("1. AUDITORIA DE MODULOS EM C:\\MEA_Soberano_Clean")
    print("=" * 90)
    print(f"mea.__version__        : {mea.__version__}")
    print(f"QuantumBrain           : {inspect.getfile(QuantumBrain)}")
    print(f"QuantumFractalMemory1M : {inspect.getfile(QuantumFractalMemory1M)}")
    print(f"MEAAnnealerSolver      : {inspect.getfile(mea.MEAAnnealerSolver)}")
    print(f"EpisodicQRAG           : {inspect.getfile(mea.EpisodicQRAG)}")
    print(f"DestiladorAST          : {inspect.getfile(mea.DestiladorAST)}")
    print(f"DreamTrainer           : {inspect.getfile(mea.DreamTrainer)}")

    # Checa assinatura atual de QuantumBrain e qrag_1m
    sig_qb = inspect.signature(QuantumBrain.otimizar_combinatorio)
    sig_rec = inspect.signature(QuantumFractalMemory1M.recall)
    print(f"Assinatura Brain.otimizar_combinatorio : {sig_qb}")
    print(f"Assinatura QRAG1M.recall               : {sig_rec}")

    # Checa saturacao atual de QRAG1M neste repositorio
    q = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    q.warmup()
    q.remember_batch([(f"old_{i}", "arc_same_shape arc_colors_3 ||OP=rot90||", "arc_dream") for i in range(80)], auto_save=False)
    q.remember("real_0", "arc_same_shape arc_colors_3 ||OP=apply_color_map||", "arc_solved", auto_save=False)
    hits = q.recall("arc_same_shape arc_colors_3", top_k=12)
    achou = any(h["key"] == "real_0" for h in hits)
    print(f"Teste saturacao QRAG1M (80 sonhos + 1 real): achou real? -> {achou}")


def sig_task(task: dict) -> str:
    pares = [(np.array(p["input"]), np.array(p["output"])) for p in task["train"]]
    t = []
    if all(gi.shape == go.shape for gi, go in pares): t.append("arc_same_shape")
    elif all(go.size > gi.size for gi, go in pares): t.append("arc_grow_shape")
    elif all(go.size < gi.size for gi, go in pares): t.append("arc_shrink_shape")
    cols = {int(x) for gi, _ in pares for x in np.unique(gi) if x != 0}
    t.append(f"arc_colors_{min(len(cols)+1, 6)}")
    return " ".join(t)


def avaliar(pares_io, ops, ctx):
    ex = 0; s = 0.0
    for gi, go in pares_io:
        cur = gi.copy()
        for f in ops: cur = f(cur, ctx)
        if cur.shape == go.shape:
            if np.array_equal(cur, go): ex += 1; s += 1.0
            else:
                nz = (cur != 0) | (go != 0)
                iou = float(np.mean(cur[nz] == go[nz])) if np.any(nz) else 1.0
                s += 0.25 + 0.20 * float(np.mean(cur == go)) + 0.55 * iou
        else:
            s += 0.20 * (min(cur.shape[0], go.shape[0]) / max(cur.shape[0], go.shape[0]))
    return ex == len(pares_io), s / max(1, len(pares_io))


def rodar_baseline_arc_soberano():
    print("\n" + "=" * 90)
    print("2. BASELINE ARC-AGI-1 NO ESTADO ATUAL DE MEA_Soberano_Clean (ZERO-LLM & CEGO)")
    print("=" * 90)
    tarefas = carregar_tarefas(100)
    treino, cego = tarefas[:60], tarefas[60:100]
    brain = QuantumBrain()
    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag.warmup()
    bandit = {}
    nomes = list(PRIMITIVAS.keys())
    n = len(nomes)

    def executar(conjunto, label, aprender):
        ok1 = fp = tot_ev = 0
        t0_all = time.perf_counter()
        for tid, task in conjunto:
            brain.reset(math.pi / 2)
            pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
            ctx = induzir_contexto_pares(pares)
            sig = sig_task(task)
            hits = qrag.recall(sig, top_k=12)
            b_q = {}
            for h in hits:
                for op in re.findall(r"\|\|OP=([^|]+)\|\|", str(h.get("content", ""))):
                    b_q[op] = max(b_q.get(op, 0.0), float(h.get("quantum_resonance", 0.0)) / 100.0)

            Q = {}
            for i, nm in enumerate(nomes):
                st = bandit.get(sig, {}).get(nm, {"w": 0.0, "t": 0})
                ucb = (st["w"] + 0.25) / (st["t"] + 1.5)
                Q[(i, i)] = round(-1.5 - 2.0 * b_q.get(nm, 0.0) - 2.5 * ucb, 4)
            for i in range(n):
                for j in range(i + 1, n):
                    Q[(i, j)] = 25.0

            palpite = None; ev = 0; beam = []; testados = set()
            for _ in range(5):
                ativos = [i for i, v in brain.otimizar_combinatorio(Q, n_vars=n).get("sample", {}).items() if v == 1 and i < n]
                for i in ativos:
                    if i in testados: Q[(i, i)] += 16.0; continue
                    ev += 1; testados.add(i)
                    nm = nomes[i]; fn = PRIMITIVAS[nm][0]
                    ok_tr, fit = avaliar(pares, [fn], ctx)
                    beam.append((fit, i))
                    if ok_tr: palpite = (nm, [fn]); break
                    Q[(i, i)] += 16.0
                if palpite: break
            if not palpite:
                for i in sorted([k for k in range(n) if k not in testados], key=lambda k: Q[(k, k)]):
                    ev += 1; testados.add(i)
                    nm = nomes[i]; fn = PRIMITIVAS[nm][0]
                    ok_tr, fit = avaliar(pares, [fn], ctx)
                    beam.append((fit, i))
                    if ok_tr: palpite = (nm, [fn]); break
            if not palpite:
                beam.sort(reverse=True)
                for _, i in beam[:6]:
                    for j in range(n):
                        if i == j: continue
                        ev += 1
                        ok_tr, _ = avaliar(pares, [PRIMITIVAS[nomes[i]][0], PRIMITIVAS[nomes[j]][0]], ctx)
                        if ok_tr: palpite = (f"{nomes[i]}->{nomes[j]}", [PRIMITIVAS[nomes[i]][0], PRIMITIVAS[nomes[j]][0]]); break
                    if palpite: break

            tot_ev += ev
            if palpite:
                if aprender:
                    qrag.deactivate_prefix(f"arc_{tid}")
                    qrag.remember(f"arc_{tid}", f"{sig} ||OP={palpite[0].split('->')[0]}||", "arc_solved", auto_save=False)
                    b = bandit.setdefault(sig, {}).setdefault(palpite[0].split("->")[0], {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1
                ok_tst = all(
                    np.array_equal(
                        palpite[1][1](palpite[1][0](np.array(t["input"], dtype=np.int32), ctx), ctx) if len(palpite[1]) == 2 else palpite[1][0](np.array(t["input"], dtype=np.int32), ctx),
                        np.array(t["output"], dtype=np.int32),
                    )
                    for t in task["test"]
                )
                if ok_tst: ok1 += 1
                else: fp += 1
        print(f"[{label}] Acertos: {ok1}/{len(conjunto)} ({ok1/len(conjunto)*100:5.1f}%) | FalsosPos: {fp} | Ev: {tot_ev} | {time.perf_counter()-t0_all:.1f}s")

    executar(cego, "MEA SOBERANO FRIA (60..99)", False)
    executar(treino, "TREINO SOBERANO   (00..59)", True)
    executar(cego, "MEA SOBERANO TREIN(60..99)", False)


if __name__ == "__main__":
    auditar_ambiente_soberano()
    rodar_baseline_arc_soberano()