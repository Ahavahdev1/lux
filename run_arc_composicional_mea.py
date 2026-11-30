# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 COMPOSICIONAL SOBERANO — 100% ZERO-LLM (UNIVERSAL & CEGO)
Algebra de 4 Estagios (Segmentador -> Seletor -> Acao -> Canvas) guiada por QUBO (MEAAnnealerSolver)
Treino Autonomo (0..299) -> Prova Cega em Teste Inedito (300..399) | Budget = 120 evals
"""

import copy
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

CACHE_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1")
if not CACHE_DIR.exists() or len(list(CACHE_DIR.glob("*.json"))) < 100:
    CACHE_DIR = Path("_datasets_cache/arc_agi_1")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
MAX_GRID = 30


# ==============================================================================
# ADAPTADORES UNIVERSAIS (COMPATIVEL COM MEA ORIGINAL OU PATCHADA)
# ==============================================================================
def safe_recall(qrag, query: str, top_k: int = 16, boosts: dict = None, exact: bool = True):
    sig = inspect.signature(qrag.recall)
    kw = {"top_k": top_k}
    if "category_boosts" in sig.parameters and boosts:
        kw["category_boosts"] = boosts
    if "exact_tokens" in sig.parameters:
        kw["exact_tokens"] = exact
    return qrag.recall(query, **kw)


def safe_remember(qrag, key: str, content: str, category: str = "general", weight: float = 1.0, exact: bool = True):
    sig = inspect.signature(qrag.remember)
    kw = {"category": category, "auto_save": False}
    if "weight" in sig.parameters:
        kw["weight"] = weight
    if "exact_tokens" in sig.parameters:
        kw["exact_tokens"] = exact
    return qrag.remember(key, content, **kw)


def safe_remember_batch(qrag, itens: list, exact: bool = True):
    sig = inspect.signature(qrag.remember_batch)
    kw = {"auto_save": False}
    if "exact_tokens" in sig.parameters:
        kw["exact_tokens"] = exact
        return qrag.remember_batch(itens, **kw)
    clean = [it[:3] for it in itens]
    return qrag.remember_batch(clean, **kw)


def safe_otimizar(brain, Q: dict, n_vars: int, adaptive: bool = True, top_k: int = 8):
    sig = inspect.signature(brain.otimizar_combinatorio)
    if "adaptive" in sig.parameters and "top_k" in sig.parameters:
        return brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=adaptive, top_k=top_k)
    return brain.otimizar_combinatorio(Q, n_vars=n_vars)


# ==============================================================================
# 0. CARREGADOR DE TAREFAS ARC-AGI-1
# ==============================================================================
def carregar_tarefas(total: int = 400) -> list[tuple[str, dict]]:
    arqs = sorted(CACHE_DIR.glob("*.json"))
    if len(arqs) < total:
        print(f"Baixando tarefas ARC-AGI-1 ({total})...", flush=True)
        with httpx.Client(follow_redirects=True, timeout=90.0) as client:
            rz = client.get("https://github.com/fchollet/ARC-AGI/archive/refs/heads/master.zip")
            rz.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                nomes = [x for x in sorted(zf.namelist()) if "/data/training/" in x and x.endswith(".json")]
                for nm in nomes[:total]:
                    dest = CACHE_DIR / Path(nm).name
                    if not dest.exists():
                        dest.write_bytes(zf.read(nm))
        arqs = sorted(CACHE_DIR.glob("*.json"))
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in arqs[:total]]


# ==============================================================================
# 1. PERCEPCAO E ASSINATURA ESTRUTURAL
# ==============================================================================
def _dom_color(g: np.ndarray) -> int:
    vals = [int(x) for x in g.flatten() if x != 0]
    return Counter(vals).most_common(1)[0][0] if vals else 1


def induzir_contexto(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    ctx = {"fill_color": 1, "out_dom": 1, "color_map": {}}
    out_nz, new_on_zero = [], []
    for gi, go in pares_io:
        out_nz.extend(int(x) for x in go.flatten() if x != 0)
        if gi.shape == go.shape:
            new_on_zero.extend(int(x) for x in go[(gi == 0) & (go != 0)])
    if out_nz:
        ctx["out_dom"] = Counter(out_nz).most_common(1)[0][0]
    if new_on_zero:
        ctx["fill_color"] = Counter(new_on_zero).most_common(1)[0][0]
    else:
        ctx["fill_color"] = ctx["out_dom"]

    if all(gi.shape == go.shape for gi, go in pares_io):
        obs = {}
        for gi, go in pares_io:
            for c_in in np.unique(gi):
                if c_in != 0:
                    obs.setdefault(int(c_in), set()).update(int(x) for x in go[gi == c_in])
        cmap = {c: next(iter(vs)) for c, vs in obs.items() if len(vs) == 1}
        if cmap and any(k != v for k, v in cmap.items()):
            ctx["color_map"] = cmap
    return ctx


def assinatura_task(task: dict) -> str:
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    toks = []
    if all(gi.shape == go.shape for gi, go in pares):
        toks.append("shape_same")
        if all(Counter(gi.flatten().tolist()) == Counter(go.flatten().tolist()) for gi, go in pares):
            toks.append("px_counts_equal")
    elif all(go.size > gi.size for gi, go in pares):
        toks.append("shape_grow")
    else:
        toks.append("shape_shrink")

    in_cols = {int(x) for gi, _ in pares for x in np.unique(gi) if x != 0}
    out_cols = {int(x) for _, go in pares for x in np.unique(go) if x != 0}
    toks.append(f"cols_{min(len(in_cols) + 1, 6)}")
    if in_cols == out_cols:
        toks.append("cols_same")
    elif out_cols - in_cols:
        toks.append("cols_added")

    if any(any(len(set(gi[r, :])) == 1 and gi[r, 0] != 0 for r in range(1, gi.shape[0] - 1)) for gi, _ in pares):
        toks.append("div_h")
    if any(any(len(set(gi[:, c])) == 1 and gi[0, c] != 0 for c in range(1, gi.shape[1] - 1)) for gi, _ in pares):
        toks.append("div_v")
    return " ".join(toks)


# ==============================================================================
# 2. ALGEBRA COMPOSICIONAL: ATOMOS DE CADA ESTAGIO
# ==============================================================================
def _extrair_cc(g: np.ndarray, eight_way: bool = False, por_cor: bool = True) -> list[dict]:
    h, w = g.shape
    vis = np.zeros((h, w), dtype=bool)
    objs = []
    vizs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not eight_way else ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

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
                    for dr, dc in vizs:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] != 0:
                            if not por_cor or g[nr, nc] == cor:
                                vis[nr, nc] = True
                                q.append((nr, nc))
                rs, cs = [p[0] for p in pix], [p[1] for p in pix]
                objs.append({"color": cor, "size": len(pix), "pixels": pix, "bbox": (min(rs), min(cs), max(rs), max(cs))})
    return objs


def _extrair_celulas_grade(g: np.ndarray) -> list[dict]:
    h, w = g.shape
    r_divs = [r for r in range(h) if len(set(g[r, :])) == 1 and g[r, 0] != 0]
    c_divs = [c for c in range(w) if len(set(g[:, c])) == 1 and g[0, c] != 0]
    if not r_divs and not c_divs:
        return []
    pts_r = [-1] + r_divs + [h]
    pts_c = [-1] + c_divs + [w]
    rf = [(pts_r[i] + 1, pts_r[i + 1]) for i in range(len(pts_r) - 1) if pts_r[i + 1] - pts_r[i] > 1]
    cf = [(pts_c[i] + 1, pts_c[i + 1]) for i in range(len(pts_c) - 1) if pts_c[i + 1] - pts_c[i] > 1]
    if not rf or not cf or (len(rf) == 1 and len(cf) == 1):
        return []
    cells = []
    for ri, (r0, r1) in enumerate(rf):
        for ci, (c0, c1) in enumerate(cf):
            sub = g[r0:r1, c0:c1]
            pix = [(r0 + r, c0 + c, int(sub[r, c])) for r in range(r1 - r0) for c in range(c1 - c0) if sub[r, c] != 0]
            cells.append({
                "color": _dom_color(sub) if pix else 0,
                "size": len(pix),
                "pixels": pix,
                "bbox": (r0, c0, r1 - 1, c1 - 1),
                "subgrid": sub.copy(),
                "cell_coord": (ri, ci),
                "grid_shape": (len(rf), len(cf)),
            })
    return cells


def segmentar(g: np.ndarray, seg_nome: str) -> list[dict]:
    if seg_nome == "cc4_cor":
        return _extrair_cc(g, eight_way=False, por_cor=True)
    if seg_nome == "cc8_cor":
        return _extrair_cc(g, eight_way=True, por_cor=True)
    if seg_nome == "cc4_qualquer":
        return _extrair_cc(g, eight_way=False, por_cor=False)
    if seg_nome == "pixels_isolados":
        h, w = g.shape
        return [{"color": int(g[r, c]), "size": 1, "pixels": [(r, c, int(g[r, c]))], "bbox": (r, c, r, c)} for r in range(h) for c in range(w) if g[r, c] != 0]
    if seg_nome == "celulas_grade":
        return _extrair_celulas_grade(g)
    return []


def _tem_furo_bbox(g: np.ndarray, ob: dict) -> bool:
    r0, c0, r1, c1 = ob["bbox"]
    bh, bw = r1 - r0 + 1, c1 - c0 + 1
    if bh < 3 or bw < 3:
        return False
    sub = (g[r0:r1 + 1, c0:c1 + 1] == 0)
    if not np.any(sub):
        return False
    vis = np.zeros((bh, bw), dtype=bool)
    q = deque()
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
    return bool(np.any(sub & (~vis)))


def selecionar(objs: list[dict], sel_nome: str, g: np.ndarray) -> list[dict]:
    if not objs:
        return []
    if sel_nome == "todos":
        return objs
    if sel_nome == "maior":
        mx = max(o["size"] for o in objs)
        return [o for o in objs if o["size"] == mx]
    if sel_nome == "menor":
        mn = min(o["size"] for o in objs)
        return [o for o in objs if o["size"] == mn]
    if sel_nome == "cor_dom":
        c_dom = _dom_color(g)
        return [o for o in objs if o["color"] == c_dom]
    if sel_nome == "cor_rara":
        counts = Counter(int(x) for x in g.flatten() if x != 0)
        c_rar = counts.most_common()[-1][0] if counts else 0
        return [o for o in objs if o["color"] == c_rar]
    if sel_nome == "com_furos":
        return [o for o in objs if _tem_furo_bbox(g, o)]
    if sel_nome == "singletons":
        return [o for o in objs if o["size"] == 1]
    if sel_nome == "nao_singletons":
        return [o for o in objs if o["size"] >= 2]
    return []


def aplicar_acao(g: np.ndarray, sel_objs: list[dict], act_nome: str, ctx: dict) -> np.ndarray:
    out = g.copy()
    h, w = g.shape
    fc = ctx.get("fill_color", 1)

    if act_nome == "recolorir_fill":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = fc
    elif act_nome == "apagar":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = 0
    elif act_nome == "preencher_furos":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            if bh >= 3 and bw >= 3:
                sub = (g[r0:r1 + 1, c0:c1 + 1] == 0)
                vis = np.zeros((bh, bw), dtype=bool)
                q = deque()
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
                furos = sub & (~vis)
                out[r0:r1 + 1, c0:c1 + 1][furos] = fc
    elif act_nome == "preencher_bbox":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]
            sub = out[r0:r1 + 1, c0:c1 + 1]
            sub[sub == 0] = fc
    elif act_nome.startswith("sym_bbox_"):
        mode = act_nome.replace("sym_bbox_", "")
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]
            sub_m = np.zeros((r1 - r0 + 1, c1 - c0 + 1), dtype=bool)
            for r, c, _ in o["pixels"]: sub_m[r - r0, c - c0] = True
            trans = []
            if mode in ("h", "4way"): trans.append(np.fliplr(sub_m))
            if mode in ("v", "4way"): trans.append(np.flipud(sub_m))
            if mode in ("4way", "180"): trans.append(np.rot90(sub_m, 2))
            if mode == "rot90" and sub_m.shape[0] == sub_m.shape[1]:
                trans.extend([np.rot90(sub_m, 1), np.rot90(sub_m, 2), np.rot90(sub_m, 3)])
            fill = np.zeros_like(sub_m)
            for t in trans: fill |= (t & (~sub_m))
            sub_out = out[r0:r1 + 1, c0:c1 + 1]
            fill &= (sub_out == 0)
            sub_out[fill] = o["color"]
    elif act_nome == "gravidade_down":
        for c in range(w):
            nz = [out[r, c] for r in range(h) if out[r, c] != 0]
            for i in range(h): out[i, c] = 0
            for i, v in enumerate(reversed(nz)): out[h - 1 - i, c] = v
    elif act_nome == "gravidade_up":
        for c in range(w):
            nz = [out[r, c] for r in range(h) if out[r, c] != 0]
            for i in range(h): out[i, c] = 0
            for i, v in enumerate(nz): out[i, c] = v
    elif act_nome == "conectar_hv":
        for o in sel_objs:
            pts = [(r, c) for r, c, _ in o["pixels"]]
            for r in set(p[0] for p in pts):
                cs = sorted([c for pr, c in pts if pr == r])
                if len(cs) >= 2:
                    for cm in range(cs[0] + 1, cs[-1]):
                        if out[r, cm] == 0: out[r, cm] = o["color"]
            for c in set(p[1] for p in pts):
                rs = sorted([r for r, pc in pts if pc == c])
                if len(rs) >= 2:
                    for rm in range(rs[0] + 1, rs[-1]):
                        if out[rm, c] == 0: out[rm, c] = o["color"]
    elif act_nome == "conectar_diag":
        for o in sel_objs:
            pts = [(r, c) for r, c, _ in o["pixels"]]
            for i in range(len(pts)):
                r1, c1 = pts[i]
                for j in range(i + 1, len(pts)):
                    r2, c2 = pts[j]
                    dr, dc = r2 - r1, c2 - c1
                    if dr != 0 and abs(dr) == abs(dc):
                        sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                        for step in range(1, abs(dr)):
                            rr, cc = r1 + sr * step, c1 + sc * step
                            if out[rr, cc] == 0: out[rr, cc] = o["color"]
    return out


def aplicar_canvas(g_mutado: np.ndarray, g_orig: np.ndarray, sel_objs: list[dict], can_nome: str) -> np.ndarray:
    if can_nome == "no_lugar":
        return g_mutado.copy()
    if can_nome == "recortar_bbox":
        if not sel_objs:
            return g_mutado.copy()
        r0 = min(o["bbox"][0] for o in sel_objs)
        c0 = min(o["bbox"][1] for o in sel_objs)
        r1 = max(o["bbox"][2] for o in sel_objs)
        c1 = max(o["bbox"][3] for o in sel_objs)
        return g_mutado[r0:r1 + 1, c0:c1 + 1].copy()
    if can_nome == "apenas_selecionados":
        mask = np.zeros(g_mutado.shape, dtype=bool)
        for o in sel_objs:
            for r, c, _ in o["pixels"]: mask[r, c] = True
        out = np.zeros_like(g_mutado)
        out[mask] = g_mutado[mask]
        return out
    if can_nome == "resumo_celulas":
        celulas = [o for o in sel_objs if "cell_coord" in o]
        if not celulas:
            return g_mutado.copy()
        R, C = celulas[0]["grid_shape"]
        out = np.zeros((R, C), dtype=g_mutado.dtype)
        for o in celulas:
            ri, ci = o["cell_coord"]
            out[ri, ci] = o["color"]
        return out
    return g_mutado.copy()


def executar_pipeline(pipeline: tuple, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    seg_nome, sel_nome, act_nome, can_nome = pipeline
    objs = segmentar(g_in, seg_nome)
    sel = selecionar(objs, sel_nome, g_in)
    g_mut = aplicar_acao(g_in, sel, act_nome, ctx)
    g_out = aplicar_canvas(g_mut, g_in, sel, can_nome)
    return g_out


SEGMENTADORES = ["cc4_cor", "cc8_cor", "cc4_qualquer", "pixels_isolados", "celulas_grade"]
SELETORES = ["todos", "maior", "menor", "cor_dom", "cor_rara", "com_furos", "singletons", "nao_singletons"]
ACOES = [
    "recolorir_fill", "apagar", "preencher_furos", "preencher_bbox",
    "sym_bbox_h", "sym_bbox_v", "sym_bbox_4way", "sym_bbox_rot90", "sym_bbox_180",
    "gravidade_down", "gravidade_up", "conectar_hv", "conectar_diag", "noop"
]
CANVAS = ["no_lugar", "recortar_bbox", "apenas_selecionados", "resumo_celulas"]

ESTAGIOS = [SEGMENTADORES, SELETORES, ACOES, CANVAS]
OFFSETS = [0, len(SEGMENTADORES), len(SEGMENTADORES) + len(SELETORES), len(SEGMENTADORES) + len(SELETORES) + len(ACOES)]
N_VARS_QUBO = sum(len(x) for x in ESTAGIOS)  # 31 variaveis


# ==============================================================================
# 3. QUBO DE MONTAGEM E SINTESE VIA MEA ANNEALER
# ==============================================================================
def decodificar_sample(sample: dict) -> tuple:
    escolhidos = []
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        cand = [nomes[k] for k in range(len(nomes)) if sample.get(off + k, 0) == 1]
        escolhidos.append(cand[0] if cand else nomes[0])
    return tuple(escolhidos)


def montar_qubo_algebra(qrag: QuantumFractalMemory1M, bandit: dict, pairs: dict, sig: str) -> dict:
    hits = safe_recall(qrag, sig, top_k=16, boosts={"arc_solved": 1.6, "arc_dream": 0.35}, exact=True)
    bonus_atomos = {}
    for h in hits:
        peso = 1.6 if h.get("category") == "arc_solved" else 0.35
        ress = (float(h.get("quantum_resonance", 0.0)) / 100.0) * peso
        for tag, valor in re.findall(r"\|\|(SEG|SEL|ACT|CAN)=([^|]+)\|\|", str(h.get("content", ""))):
            bonus_atomos[valor] = max(bonus_atomos.get(valor, 0.0), ress)

    Q = {}
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        for k, nm in enumerate(nomes):
            var = off + k
            st = bandit.get(sig, {}).get(nm, {"w": 0.0, "t": 0})
            ucb = (st["w"] + 0.25) / (st["t"] + 1.5)
            e = -1.5 - 2.5 * bonus_atomos.get(nm, 0.0) - 2.0 * ucb
            if "shape_same" in sig and nm in ("recortar_bbox", "resumo_celulas"): e += 3.0
            if "shape_shrink" in sig and nm == "no_lugar": e += 3.0
            if "div_h" in sig and nm == "celulas_grade": e -= 2.5
            Q[(var, var)] = round(e, 4)

    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        for i in range(len(nomes)):
            for j in range(i + 1, len(nomes)):
                Q[(off + i, off + j)] = 35.0

    for s_a in range(len(ESTAGIOS)):
        for s_b in range(s_a + 1, len(ESTAGIOS)):
            off_a, off_b = OFFSETS[s_a], OFFSETS[s_b]
            for i, na in enumerate(ESTAGIOS[s_a]):
                for j, nb in enumerate(ESTAGIOS[s_b]):
                    chave = f"{na}->{nb}"
                    st_p = pairs.get(chave, {"score": 0.0, "tries": 0})
                    afin = (st_p["score"] + 0.1) / (st_p["tries"] + 1.0)
                    if afin > 0.15:
                        Q[(off_a + i, off_b + j)] = round(-3.0 * afin, 4)

    return Q


def avaliar_pipeline(pipeline: tuple, pares_io: list[tuple[np.ndarray, np.ndarray]], ctx: dict) -> tuple[bool, float]:
    exact = 0
    soma_fit = 0.0
    for gi, go in pares_io:
        try:
            pred = executar_pipeline(pipeline, gi, ctx)
        except Exception:
            return False, 0.0
        if pred.shape == go.shape:
            if np.array_equal(pred, go):
                exact += 1
                soma_fit += 1.0
            else:
                nz = (pred != 0) | (go != 0)
                iou = float(np.mean(pred[nz] == go[nz])) if np.any(nz) else 1.0
                soma_fit += 0.25 + 0.20 * float(np.mean(pred == go)) + 0.55 * iou
        else:
            rh = min(pred.shape[0], go.shape[0]) / max(pred.shape[0], go.shape[0])
            rw = min(pred.shape[1], go.shape[1]) / max(pred.shape[1], go.shape[1])
            soma_fit += 0.15 * (rh * rw)
    return exact == len(pares_io), soma_fit / max(1, len(pares_io))


# ==============================================================================
# 4. RESOLVEDOR COMPOSICIONAL CEGO POR TAREFA
# ==============================================================================
def resolver_tarefa_composicional(
    brain: QuantumBrain,
    qrag: QuantumFractalMemory1M,
    mem: dict,
    tid: str,
    task: dict,
    permitir_aprender: bool,
    max_evals: int = 120,
) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto(pares)
    sig = assinatura_task(task)

    candidatos_validos = []
    evals = 0
    testados = set()
    beam = []

    # 0. Macros Compostas aprendidas
    for macro in mem.get("macros", [])[:6]:
        if evals >= max_evals: break
        evals += 1
        pipe = macro["pipeline"]
        ok, fit = avaliar_pipeline(pipe, pares, ctx)
        if ok:
            candidatos_validos.append((1, f"MACRO_COMPOSTA[{'+'.join(pipe)}]", pipe))
            break

    # 1. QUBO Combinatorio de Montagem de Pipeline
    if not candidatos_validos and evals < max_evals:
        Q = montar_qubo_algebra(qrag, mem["bandit"], mem["pairs"], sig)
        for _ in range(4):
            if evals >= max_evals: break
            res_qb = safe_otimizar(brain, Q, n_vars=N_VARS_QUBO, adaptive=True, top_k=8)
            for cand in res_qb.get("candidates", [res_qb]):
                pipe = decodificar_sample(cand["sample"])
                if pipe in testados or evals >= max_evals: continue
                evals += 1
                testados.add(pipe)
                ok, fit = avaliar_pipeline(pipe, pares, ctx)
                beam.append((fit, pipe))
                if ok:
                    candidatos_validos.append((1, f"PIPE_QUBO[{'+'.join(pipe)}]", pipe))
                    break
                brain.pulse(fit > 0.6, severity=0.2 if fit > 0.6 else 0.25)
            if candidatos_validos: break

    # 2. Varredura dos melhores componentes pelo Beam Search
    if not candidatos_validos and evals < max_evals:
        beam.sort(key=lambda x: x[0], reverse=True)
        top_seg = beam[0][1][0] if beam else SEGMENTADORES[0]
        top_can = beam[0][1][3] if beam else ("no_lugar" if "shape_same" in sig else "recortar_bbox")
        for sel in SELETORES:
            for act in ACOES:
                if evals >= max_evals: break
                pipe = (top_seg, sel, act, top_can)
                if pipe in testados: continue
                evals += 1
                testados.add(pipe)
                ok, fit = avaliar_pipeline(pipe, pares, ctx)
                if ok:
                    candidatos_validos.append((2, f"PIPE_BEAM[{'+'.join(pipe)}]", pipe))
                    break
            if candidatos_validos: break

    # 3. Composicao de 2 Passos (Pipeline1 -> Pipeline2)
    if not candidatos_validos and evals < max_evals and beam:
        best_p1 = beam[0][1]
        for p2_act in ACOES[:8]:
            if evals >= max_evals: break
            p2_pipe = (best_p1[0], "todos", p2_act, best_p1[3])
            evals += 1
            ok_seq = True
            for gi, go in pares:
                try:
                    out1 = executar_pipeline(best_p1, gi, ctx)
                    out2 = executar_pipeline(p2_pipe, out1, ctx)
                    if not np.array_equal(out2, go):
                        ok_seq = False; break
                except Exception:
                    ok_seq = False; break
            if ok_seq:
                candidatos_validos.append((3, f"SEQ_2[{best_p1[2]}->{p2_act}]", (best_p1, p2_pipe)))
                break

    candidatos_validos.sort(key=lambda x: x[0])
    palpites = candidatos_validos[:2]

    # APRENDIZADO AUTONOMO COM LEAVE-ONE-OUT
    if permitir_aprender and palpites:
        pipe_escolhido = palpites[0][2]
        passou_loo = True
        if len(pares) >= 3 and isinstance(pipe_escolhido, tuple) and len(pipe_escolhido) == 4:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                ok_sub, _ = avaliar_pipeline(pipe_escolhido, sub_pares, ctx)
                if not ok_sub:
                    passou_loo = False; break

        if passou_loo:
            if isinstance(pipe_escolhido, tuple) and len(pipe_escolhido) == 4:
                seg, sel, act, can = pipe_escolhido
                tags = f"||SEG={seg}|| ||SEL={sel}|| ||ACT={act}|| ||CAN={can}||"
                qrag.deactivate_prefix(f"arc_{tid}")
                safe_remember(qrag, f"arc_{tid}", f"{sig} {tags}", category="arc_solved", weight=1.6, exact=True)
                for atom in pipe_escolhido:
                    b = mem["bandit"].setdefault(sig, {}).setdefault(atom, {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1
                for i in range(len(pipe_escolhido)):
                    for j in range(i + 1, len(pipe_escolhido)):
                        pair_k = f"{pipe_escolhido[i]}->{pipe_escolhido[j]}"
                        st_p = mem["pairs"].setdefault(pair_k, {"score": 0.0, "tries": 0})
                        st_p["score"] += 1.0; st_p["tries"] += 1
                if not any(m.get("pipeline") == pipe_escolhido for m in mem["macros"]):
                    mem["macros"].append({"pipeline": pipe_escolhido, "sig": sig})

    return {"palpites": palpites, "evals": evals}


# ==============================================================================
# 5. DREAMING COMPOSICIONAL (SELF-PLAY EM OBJETOS)
# ==============================================================================
def dreaming_composicional(qrag: QuantumFractalMemory1M, mem: dict, n_sonhos: int = 60) -> int:
    qrag.deactivate_prefix("dream_")
    rng = random.Random(8888 + mem.get("passadas", 0))
    itens = []
    cnt = 0
    for idx in range(n_sonhos):
        h, w = rng.randint(6, 12), rng.randint(6, 12)
        g_in = np.zeros((h, w), dtype=np.int32)
        for _ in range(rng.randint(2, 4)):
            r0, c0 = rng.randint(0, h - 3), rng.randint(0, w - 3)
            bh, bw = rng.randint(1, 3), rng.randint(1, 3)
            g_in[r0:r0 + bh, c0:c0 + bw] = rng.randint(1, 5)

        pipe = (rng.choice(SEGMENTADORES), rng.choice(SELETORES), rng.choice(ACOES), rng.choice(["no_lugar", "recortar_bbox"]))
        ctx_d = {"fill_color": rng.randint(1, 5), "out_dom": rng.randint(1, 5)}
        try:
            g_out = executar_pipeline(pipe, g_in, ctx_d)
        except Exception:
            continue
        if np.array_equal(g_in, g_out) or g_out.size == 0 or not np.any(g_out != 0):
            continue

        sig = assinatura_task({"train": [{"input": g_in.tolist(), "output": g_out.tolist()}]})
        seg, sel, act, can = pipe
        tags = f"||SEG={seg}|| ||SEL={sel}|| ||ACT={act}|| ||CAN={can}||"
        itens.append((f"dream_{mem['passadas']}_{idx}", f"{sig} {tags}", "arc_dream", 0.35))
        for atom in pipe:
            b = mem["bandit"].setdefault(sig, {}).setdefault(atom, {"w": 0.0, "t": 0})
            b["w"] += 0.25; b["t"] += 1
        cnt += 1
    if itens:
        safe_remember_batch(qrag, itens, exact=True)
    return cnt


# ==============================================================================
# 6. SUITE DE AVALIACAO E ABLACAO (ESTUDO DE TRANSFERENCIA REAL)
# ==============================================================================
def executar_suite(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=120) -> dict:
    t0_all = time.perf_counter()
    resolvidas = {}
    falsos_pos = 0

    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | MACROS={len(mem.get('macros', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa_composicional(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites = res["palpites"]

        ok_test = False
        if palpites:
            p_top = palpites[0][2]
            ctx = induzir_contexto([(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]])
            ok_all = True
            for t_item in task["test"]:
                ti = np.array(t_item["input"], dtype=np.int32)
                to = np.array(t_item["output"], dtype=np.int32)
                try:
                    if isinstance(p_top, tuple) and len(p_top) == 2 and isinstance(p_top[0], tuple):
                        pred = executar_pipeline(p_top[1], executar_pipeline(p_top[0], ti, ctx), ctx)
                    else:
                        pred = executar_pipeline(p_top, ti, ctx)
                    if not np.array_equal(pred, to):
                        ok_all = False; break
                except Exception:
                    ok_all = False; break
            ok_test = ok_all
            if ok_test:
                resolvidas[tid] = (res["evals"], ms, palpites[0][1])
            else:
                falsos_pos += 1

        if ok_test:
            print(f"[{idx:03d}/{len(tarefas)}] [ARC/{tid}] OK P@1 | {ms:5.1f} ms | Ev:{res['evals']:3d} | `{palpites[0][1]}`", flush=True)

    if permitir_aprender:
        mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Resolvidas: {len(resolvidas)}/{len(tarefas)} ({len(resolvidas)/len(tarefas)*100:5.1f}%) | FalsosPos: {falsos_pos} | Tempo: {dur:.1f}s", flush=True)
    return {"resolvidas": resolvidas, "sec": dur, "fp": falsos_pos}


def main():
    print("=" * 98)
    print("INICIALIZANDO MOTOR COMPOSICIONAL ARC-AGI-1 (100% ZERO-LLM)")
    print("=" * 98)
    tarefas_400 = carregar_tarefas(400)
    split_treino = tarefas_400[:300]
    split_cego = tarefas_400[300:400]

    brain = QuantumBrain()

    # 1. CONDICAO A: MEA FRIA NO SPLIT CEGO (300..399)
    mem_fria = {"bandit": {}, "pairs": {}, "macros": [], "passadas": 0}
    qrag_fria = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=120)

    # 2. FASE DE TREINO AUTONOMO (000..299) + DREAMING
    mem_tr = {"bandit": {}, "pairs": {}, "macros": [], "passadas": 0}
    qrag_tr = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=120)
    n_sonhos = dreaming_composicional(qrag_tr, mem_tr, n_sonhos=60)
    print(f"\n[DREAMING COMPOSICIONAL] +{n_sonhos} sinteses | Macros Compostas: {len(mem_tr['macros'])} | Q-RAG ativos: {int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    # 3. CONDICAO B: MEA TREINADA NO MESMO SPLIT CEGO (300..399)
    res_treinada = executar_suite(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=120)

    rf, rt = res_fria["resolvidas"], res_treinada["resolvidas"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))

    print("\n" + "=" * 98)
    print("RELATORIO FINAL DE EFICIENCIA E TRANSFERENCIA — SPLIT CEGO (300..399)")
    print("=" * 98)
    print(f"Acertos Totais (Budget 120) : Fria = {len(rf):2d}/100 ({len(rf):.1f}%) | Treinada = {len(rt):2d}/100 ({len(rt):.1f}%)")

    print("\nCurva de Acertos por Orcamento (Anytime Efficiency):")
    for lim in (3, 10, 25, 60, 120):
        cf = sum(1 for ev, _, _ in rf.values() if ev <= lim)
        ct = sum(1 for ev, _, _ in rt.values() if ev <= lim)
        diff = ct - cf
        sinal = f"+{diff}" if diff > 0 else str(diff)
        print(f"  Com ate {lim:3d} avaliacoes : Fria = {cf:2d}/100 | Treinada = {ct:2d}/100 (delta = {sinal})")

    if comuns:
        ev_f = [rf[t][0] for t in comuns]
        ev_t = [rt[t][0] for t in comuns]
        ms_f = [rf[t][1] for t in comuns]
        ms_t = [rt[t][1] for t in comuns]
        venceu_t = sum(1 for t in comuns if rt[t][0] < rf[t][0])
        empate = sum(1 for t in comuns if rt[t][0] == rf[t][0])
        venceu_f = sum(1 for t in comuns if rt[t][0] > rf[t][0])
        econ = (1.0 - (sum(ev_t) / max(1, sum(ev_f)))) * 100.0

        print(f"\nComparacao Pareada nas {len(comuns)} Tarefas Resolvidas por Ambas:")
        print(f"  Avaliacoes (Ev) -> Fria media={np.mean(ev_f):.1f} (mediana={np.median(ev_f):.1f}) | Treinada media={np.mean(ev_t):.1f} (mediana={np.median(ev_t):.1f}) | Economia: {econ:+.1f}%")
        print(f"  Latencia   (ms) -> Fria media={np.mean(ms_f):.1f}ms | Treinada media={np.mean(ms_t):.1f}ms")
        print(f"  Duelo por tarefa -> Treinada gastou menos Ev: {venceu_t} | Empate: {empate} | Fria gastou menos: {venceu_f}")

    novas = sorted(set(rt.keys()) - set(rf.keys()))
    if novas:
        print(f"\nTarefas ineditas resolvidas EXCLUSIVAMENTE pela MEA Treinada ({len(novas)}):")
        for tid in novas:
            ev, ms, prog = rt[tid]
            print(f"  • [ARC/{tid}] {prog} | Ev:{ev} | {ms:.1f}ms")
    print("=" * 98)


if __name__ == "__main__":
    main()