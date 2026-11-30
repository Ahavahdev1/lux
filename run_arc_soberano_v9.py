# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v9 — 100% ZERO-LLM
Translacao & Slide Fisico + Blocos Regulares sem Divisor + Beam pixels_isolados + Depth 3 Garantido
"""

import hashlib
import importlib.util
import inspect
import io
import json
import math
import random
import re
import sys
import time
import zipfile
from collections import Counter, deque
from pathlib import Path

import httpx
import numpy as np
import mea
from mea import QuantumBrain, QuantumFractalMemory1M

PASTA_LOCAL = Path(__file__).resolve().parent
CACHE_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1")
if not CACHE_DIR.exists() or len(list(CACHE_DIR.glob("*.json"))) < 100:
    CACHE_DIR = Path("_datasets_cache/arc_agi_1")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
MAX_GRID = 30


# ==============================================================================
# 0. SHADOW ENGINE AUTOMATICO EM RAM
# ==============================================================================
def _subst_exato(src: str, antigo: str, novo: str, nome: str) -> str:
    cnt = src.count(antigo)
    if cnt != 1: raise RuntimeError(f"Ancora '{nome}' encontrada {cnt}x")
    return src.replace(antigo, novo, 1)


def _subst_bloco(src: str, inicio: str, fim: str, novo: str, nome: str) -> str:
    i0 = src.find(inicio)
    i1 = src.find(fim, i0 + len(inicio)) if i0 != -1 else -1
    if i0 == -1 or i1 == -1: raise RuntimeError(f"Bloco '{nome}' nao encontrado")
    return src[:i0] + novo + src[i1:]


def carregar_motores_soberanos():
    need_qrag = "exact_tokens" not in inspect.signature(QuantumFractalMemory1M.recall).parameters
    need_brain = "top_k" not in inspect.signature(QuantumBrain.otimizar_combinatorio).parameters
    QRAG_Cls, Brain_Cls = QuantumFractalMemory1M, QuantumBrain

    def _comp(mod_name: str, src: str):
        full_name = f"mea.{mod_name}"
        spec = importlib.util.spec_from_loader(full_name, loader=None)
        m = importlib.util.module_from_spec(spec)
        m.__package__ = "mea"; m.__file__ = f"<{full_name}>"
        sys.modules[full_name] = m
        exec(compile(src, m.__file__, "exec"), m.__dict__)
        return m

    if need_qrag:
        src_qrag = (PASTA_LOCAL / "mea" / "qrag_1m.py").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        src_qrag = _subst_exato(
            src_qrag,
            "        return top_idx[:count], count\nelse:",
            """        return top_idx[:count], count

    @njit(fastmath=True, nogil=True, cache=False)
    def _top_pool_numba(buf, active, weights, n_docs, min_needed, pool_k=256):
        top_idx = np.empty(pool_k, dtype=np.int32)
        top_val = np.empty(pool_k, dtype=np.float32)
        count = 0; min_pos = 0; min_val = np.float32(1e30)
        inv_n = np.float32(1e-3) / np.float32(max(1, n_docs))
        for i in range(n_docs):
            if active[i]:
                v = buf[i]
                if v >= min_needed:
                    sc = v * weights[i] + (np.float32(i) * inv_n)
                    if count < pool_k:
                        top_idx[count] = i; top_val[count] = sc
                        if sc < min_val: min_val = sc; min_pos = count
                        count += 1
                    elif sc > min_val:
                        top_idx[min_pos] = i; top_val[min_pos] = sc
                        new_min = top_val[0]; new_pos = 0
                        for j in range(1, pool_k):
                            if top_val[j] < new_min: new_min = top_val[j]; new_pos = j
                        min_val = new_min; min_pos = new_pos
        return top_idx[:count], count
else:""",
            "qrag_numba_pool",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        return c.astype(np.int32), len(c)\n\n\nclass QuantumFractalMemory1M",
            """        return c.astype(np.int32), len(c)

    def _top_pool_numba(buf, active, weights, n_docs, min_needed, pool_k=256):
        c = np.flatnonzero(active[:n_docs] & (buf[:n_docs] >= min_needed))
        if len(c) > pool_k:
            inv_n = np.float32(1e-3 / max(1, n_docs))
            sc = buf[c] * weights[c] + c.astype(np.float32) * inv_n
            c = c[np.argpartition(sc, -pool_k)[-pool_k:]]
        return c.astype(np.int32), len(c)


class QuantumFractalMemory1M""",
            "qrag_fallback_pool",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        self._active = np.ones(self._cap, dtype=np.bool_)\n        self._keys: List[str] = []",
            "        self._active = np.ones(self._cap, dtype=np.bool_)\n        self._weights = np.ones(self._cap, dtype=np.float32)\n        self._keys: List[str] = []",
            "qrag_init_weights",
        )
        src_qrag = _subst_bloco(
            src_qrag,
            "    @classmethod\n    def _extrair_tokens(cls, texto: str) -> set[str]:",
            "    def _garantir_capacidade(self, needed: int):",
            """    @classmethod
    def _extrair_tokens(cls, texto: str, exact_tokens: bool = False) -> set[str]:
        if exact_tokens:
            t = cls._remover_acentos(str(texto)).lower()
            return {w for w in t.translate(_PUNCT_TRANS).split() if len(w) >= 2}
        texto_limpo = cls._remover_acentos(str(texto)).lower()
        t = cls._normalizar_frases(texto_limpo)
        codigos = _HYPHEN_RE.findall(t) if "-" in t else ()
        palavras = t.translate(_PUNCT_TRANS).split()
        cache = cls._TOKEN_CACHE; tokens = set(codigos)
        for w in palavras:
            if w in cache:
                tok = cache[w]
                if tok is not None: tokens.add(tok)
            else:
                if w in cls._STOPWORDS_PT or (len(w) <= 2 and w not in cls._SIGLAS_CURTAS_VALIDAS): tok = None
                else:
                    st_w = cls._stem_pt(w)
                    canon = cls._SINONIMOS_DOMINIO.get(w) or cls._SINONIMOS_DOMINIO.get(st_w) or w
                    tok = cls._stem_pt(canon)
                if len(cache) < 100_000: cache[w] = tok
                if tok is not None: tokens.add(tok)
        return tokens

""",
            "qrag_extrair_tokens",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        self._active = np.resize(self._active, new_cap)\n        self._cap = new_cap",
            """        old_cap = self._cap; self._active = np.resize(self._active, new_cap)
        new_w = np.ones(new_cap, dtype=np.float32); new_w[:old_cap] = self._weights[:old_cap]
        self._weights = new_w; self._cap = new_cap""",
            "qrag_capacidade_weights",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        _top64_numba(b, a, 4, np.float32(0.5))",
            "        _top64_numba(b, a, 4, np.float32(0.5))\n        _top_pool_numba(b, a, np.ones(4, dtype=np.float32), 4, np.float32(0.5), 256)",
            "qrag_warmup",
        )
        idx_rem = src_qrag.find("    def remember(self, key: str, content: Any")
        src_qrag = src_qrag[:idx_rem] + '''    def remember(self, key: str, content: Any, category: str = "general", raw_vector: Optional[Any] = None, auto_save: bool = True, weight: float = 1.0, exact_tokens: bool = False) -> str:
        return self.remember_batch([(key, content, category, weight)], auto_save=auto_save, default_weight=weight, exact_tokens=exact_tokens)[0]

    def remember_batch(self, itens: List[Tuple], auto_save: bool = True, default_weight: float = 1.0, exact_tokens: bool = False) -> List[str]:
        if not itens: return []
        n = len(itens); offsets = np.empty(n + 1, dtype=np.int32); offsets[0] = 0
        flat_hashes, rows, tokens_por_doc, weights_b = [], [], [], []
        with self.lock:
            start_idx = self._n_docs; self._garantir_capacidade(start_idx + n)
            for offset, item in enumerate(itens):
                doc_idx = start_idx + offset; key = str(item[0]); content_str = str(item[1])
                category = str(item[2]) if len(item) > 2 else "general"
                w_doc = float(item[3]) if len(item) > 3 else float(default_weight)
                weights_b.append(w_doc)
                tks = self._extrair_tokens(f"{key.replace('_', ' ')} {category} {content_str}", exact_tokens=exact_tokens)
                tokens_por_doc.append(tks)
                for tk in tks: flat_hashes.append(self._token_hash64(tk))
                offsets[offset + 1] = len(flat_hashes)
                self._keys.append(key); self._contents.append(content_str); self._cats.append(category)
                if self.conn is not None: rows.append((doc_idx, key, content_str, category))
            fh_arr = np.array(flat_hashes, dtype=np.uint64)
            states_b, phases_b, mods_b = _simhash_fractal_csr_numba(offsets, fh_arr, 30)
            self._states[start_idx:start_idx + n] = states_b; self._phases[start_idx:start_idx + n] = phases_b
            self._mods[start_idx:start_idx + n] = mods_b; self._active[start_idx:start_idx + n] = True
            self._weights[start_idx:start_idx + n] = np.array(weights_b, dtype=np.float32)
            inv = self._inverted_index
            for offset, tks in enumerate(tokens_por_doc):
                doc_idx = start_idx + offset
                for tk in tks:
                    arr = inv.get(tk)
                    if arr is None: arr = array("I"); inv[tk] = arr
                    arr.append(doc_idx)
            if self.conn is not None:
                self.conn.executemany("INSERT INTO docs (doc_idx, key, content, category) VALUES (?, ?, ?, ?)", rows)
                if auto_save: self.conn.commit()
            self._n_docs += n
            return [f"qnode_{start_idx + i + 1:06d}" for i in range(n)]

    def recall(self, query: str, top_k: int = 3, query_vector: Optional[List[float]] = None, category_filter: Optional[Any] = None, category_boosts: Optional[Dict[str, float]] = None, exact_tokens: bool = False) -> List[Dict[str, Any]]:
        tokens_query = self._extrair_tokens(query, exact_tokens=exact_tokens)
        if not exact_tokens:
            _q_sw = {"acontece", "acontecem", "funciona", "funcionam", "funcion", "significa", "serve", "servem", "explica", "explique", "fale", "diga", "mostre", "mostra", "ocorre", "ocorrem", "existe", "existem", "faz", "fazem", "quantas", "quantos", "quanta", "quanto", "quant", "usado", "usada", "usados", "usadas", "usad", "usando", "usand", "definido", "definida", "definidos", "definidas", "definid", "utilizado", "utilizada", "utilizad"}
            _filtrados = tokens_query - _q_sw
            if _filtrados: tokens_query = _filtrados
        if not tokens_query or self._n_docs == 0: return []
        n_docs = self._n_docs; entidades_query = set() if exact_tokens else self._extrair_entidades_consulta(query); inv = self._inverted_index
        idf_query, postings = {}, []
        for tk in tokens_query:
            arr = inv.get(tk); df = max(1, len(arr)) if arr is not None else 1
            idf_val = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5)) + 0.5
            idf_query[tk] = idf_val
            if arr is not None and len(arr) > 0: postings.append((idf_val, arr))
        if not postings: return []
        soma_idf = sum(idf_query.values()) or 1.0; buf = self._get_thread_buf(n_docs)
        for idf_val, arr in postings: _accum_idf_numba(buf, np.frombuffer(arr, dtype=np.uint32), np.float32(idf_val))
        cand_idx, n_cand = _top_pool_numba(buf, self._active, self._weights, n_docs, np.float32(soma_idf * 0.24), 256)
        if n_cand == 0: return []
        if n_cand > 16:
            limite = max(32, top_k * 8); inv_n = np.float32(1e-3 / max(1, n_docs))
            cand_scores = buf[cand_idx] * self._weights[cand_idx] + (cand_idx.astype(np.float32) * inv_n)
            cand_idx = cand_idx[np.argsort(-cand_scores)[:limite]]
        q_hashes = np.array([self._token_hash64(tk) for tk in tokens_query], dtype=np.uint64)
        q_st, q_ph = _simhash_fractal_single_numba(q_hashes, 30); q_state_int = int(q_st); q_phase = float(q_ph)
        keys, contents, cats, states, phases, mods, active, weights = self._keys, self._contents, self._cats, self._states, self._phases, self._mods, self._active, self._weights
        scored = []
        for idx_np in cand_idx:
            doc_idx = int(idx_np)
            if not active[doc_idx]: continue
            category = cats[doc_idx]
            if category_filter is not None and category not in category_filter: continue
            key, content = keys[doc_idx], contents[doc_idx]
            t_key = self._extrair_tokens(key.replace("_", " "), exact_tokens=exact_tokens)
            t_doc = self._extrair_tokens(f"{category} {content}", exact_tokens=exact_tokens)
            t_all = t_key | t_doc
            cov_doc = sum(idf_query[tk] for tk in (tokens_query & t_doc)) / soma_idf
            if cov_doc < 0.24: continue
            cov_all = sum(idf_query[tk] for tk in (tokens_query & t_all)) / soma_idf
            bonus_key = (len(tokens_query & t_key) / len(t_key)) * 0.08 if (t_key and cov_doc >= 0.40) else 0.0
            pen_ent = 1.0
            if entidades_query:
                tb = self._remover_acentos(f"{key.replace('_', ' ')} {category} {content}".lower())
                falt = [e for e in entidades_query if self._remover_acentos(e) not in tb and self._stem_pt(self._remover_acentos(e)) not in t_all and self._SINONIMOS_DOMINIO.get(self._remover_acentos(e), "") not in t_all]
                if falt: pen_ent = max(0.35, 1.0 - (0.55 * (len(falt) / len(entidades_query))))
            bits_diff = (q_state_int ^ int(states[doc_idx])).bit_count()
            fid_64 = 1.0 - (bits_diff / 64.0)
            res_fase = (math.cos(abs(q_phase - float(phases[doc_idx]))) + 1.0) / 2.0
            fase_mod = min(1.0, res_fase * float(mods[doc_idx]))
            base = (0.80 * cov_all) + (0.15 * fid_64) + (0.05 * fase_mod)
            if cov_doc < 0.55: base = min(base, (cov_all * 0.90) + bonus_key)
            res = min(1.0, (base + bonus_key) * pen_ent)
            boost = float(category_boosts.get(category, 1.0)) if category_boosts else 1.0
            scored.append((res * boost * float(weights[doc_idx]), res, doc_idx, key, content, category))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"node_id": f"qnode_{doc_idx + 1:06d}", "key": key, "content": content, "category": category, "quantum_resonance": round(res * 100, 2)} for sort_sc, res, doc_idx, key, content, category in scored[:top_k] if res > 0.0]
'''
        src_qrag = src_qrag.replace("cache=True", "cache=False")
        QRAG_Cls = _comp("_arc_ram_qrag_v9", src_qrag).QuantumFractalMemory1M

    if need_brain:
        src_brain = (PASTA_LOCAL / "mea" / "quantum_brain.py").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        src_brain = _subst_bloco(
            src_brain,
            "    def otimizar_combinatorio(",
            "    def simular_emaranhamento_ghz(",
            '''    def otimizar_combinatorio(self, Q: Dict[Tuple[int, int], float], n_vars: Optional[int] = None, adaptive: bool = False, top_k: int = 1) -> Dict[str, Any]:
        if not self.annealer: raise RuntimeError("MEAAnnealerSolver nao disponivel.")
        if not adaptive and top_k <= 1: return self.annealer.solve_qubo(Q, num_variables=n_vars)
        entropia = self.calcular_fator_entropia() if adaptive else 0.0
        temp_din = (3.8 + 4.0 * entropia) if adaptive else None
        noise_din = (0.65 * entropia) if adaptive else 0.0
        return self.annealer.solve_qubo(Q, num_variables=n_vars, theta=self.theta, initial_temp=temp_din, noise_scale=noise_din, top_k=top_k)

''',
            "brain_otimizar_combinatorio",
        )
        Brain_Cls = _comp("_arc_ram_brain_v9", src_brain).QuantumBrain

    return QRAG_Cls, Brain_Cls


# ==============================================================================
# 1. CARREGADOR ARC-AGI-1
# ==============================================================================
def carregar_tarefas(total: int = 400) -> list[tuple[str, dict]]:
    arqs = sorted(CACHE_DIR.glob("*.json"))
    if len(arqs) < total:
        with httpx.Client(follow_redirects=True, timeout=90.0) as client:
            rz = client.get("https://github.com/fchollet/ARC-AGI/archive/refs/heads/master.zip")
            rz.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                nomes = [x for x in sorted(zf.namelist()) if "/data/training/" in x and x.endswith(".json")]
                for nm in nomes[:total]:
                    dest = CACHE_DIR / Path(nm).name
                    if not dest.exists(): dest.write_bytes(zf.read(nm))
        arqs = sorted(CACHE_DIR.glob("*.json"))
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in arqs[:total]]


# ==============================================================================
# 2. PERCEPCAO & INDUTORES GERAIS v9 (SHIFT, SLIDE FISICO, SHRINK-OBJ, CELULAR, DIVISOR)
# ==============================================================================
def _detect_bg(g: np.ndarray) -> int:
    if g.size == 0: return 0
    vals, cnts = np.unique(g, return_counts=True)
    borda = np.concatenate([g[0, :], g[-1, :], g[:, 0], g[:, -1]])
    if 0 in vals:
        c0 = int(cnts[vals == 0][0])
        if np.any(borda == 0) or c0 >= max(1, g.size // 5): return 0
    bv, bc = np.unique(borda, return_counts=True)
    if len(bv) > 0: return int(bv[np.argmax(bc)])
    return int(vals[np.argmax(cnts)])


def _dom_color(g: np.ndarray, bg: int = 0) -> int:
    vals = [int(x) for x in g.flatten() if x != bg]
    if not vals: vals = [int(x) for x in g.flatten() if x != 0]
    return Counter(vals).most_common(1)[0][0] if vals else 1


def _extrair_cc(g: np.ndarray, eight_way: bool = False, por_cor: bool = True, bg: int = None) -> list[dict]:
    if bg is None: bg = _detect_bg(g)
    h, w = g.shape; vis = np.zeros((h, w), dtype=bool); objs = []
    vizs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not eight_way else ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg and not vis[r, c]:
                cor = int(g[r, c]); q = deque([(r, c)]); vis[r, c] = True; pix = []
                while q:
                    cr, cc = q.popleft(); pix.append((cr, cc, int(g[cr, cc])))
                    for dr, dc in vizs:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] != bg:
                            if not por_cor or g[nr, nc] == cor: vis[nr, nc] = True; q.append((nr, nc))
                rs, cs = [p[0] for p in pix], [p[1] for p in pix]
                objs.append({"color": cor, "size": len(pix), "pixels": pix, "bbox": (min(rs), min(cs), max(rs), max(cs)), "n_colors": len({p[2] for p in pix})})
    return objs


def _contar_furos_obj(g: np.ndarray, ob: dict) -> int:
    r0, c0, r1, c1 = ob["bbox"]; bh, bw = r1 - r0 + 1, c1 - c0 + 1
    if bh < 3 or bw < 3: return 0
    sub = np.ones((bh, bw), dtype=bool)
    for r, c, _ in ob["pixels"]: sub[r - r0, c - c0] = False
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
            if 0 <= nr < bh and 0 <= nc < bw and not vis[nr, nc] and sub[nr, nc]: vis[nr, nc] = True; q.append((nr, nc))
    holes_mask = sub & (~vis); n_h = 0
    for r in range(bh):
        for c in range(bw):
            if holes_mask[r, c]:
                n_h += 1; qh = deque([(r, c)]); holes_mask[r, c] = False
                while qh:
                    cr, cc = qh.popleft()
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < bh and 0 <= nc < bw and holes_mask[nr, nc]: holes_mask[nr, nc] = False; qh.append((nr, nc))
    return n_h


def _feat_objeto(g: np.ndarray, ob: dict, feat_name: str, bg: int, all_sizes: list = None) -> tuple:
    r0, c0, r1, c1 = ob["bbox"]; bh, bw = r1 - r0 + 1, c1 - c0 + 1
    if feat_name == "size": return (ob["size"],)
    if feat_name == "n_holes": return (_contar_furos_obj(g, ob),)
    if feat_name == "is_rect": return (ob["size"] == bh * bw and ob["size"] >= 2,)
    if feat_name == "is_max_min":
        if not all_sizes: return (0,)
        mx, mn = max(all_sizes), min(all_sizes)
        return ("max" if ob["size"] == mx else ("min" if ob["size"] == mn else "mid"),)
    if feat_name == "aspect": return ("sq" if bh == bw else ("wide" if bw > bh else "tall"),)
    if feat_name == "bbox_shape": return (bh, bw)
    if feat_name == "sym":
        m = np.zeros((bh, bw), dtype=bool)
        for r, c, _ in ob["pixels"]: m[r - r0, c - c0] = True
        return (bool(np.array_equal(m, np.fliplr(m))), bool(np.array_equal(m, np.flipud(m))))
    if feat_name == "touch_color":
        h, w = g.shape; pset = {(r, c) for r, c, _ in ob["pixels"]}; viz_cols = set()
        for r, c in pset:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w and (nr, nc) not in pset and g[nr, nc] != bg: viz_cols.add(int(g[nr, nc]))
        return tuple(sorted(viz_cols))
    return (ob["color"],)


def _induzir_regras_objetos(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> list[tuple]:
    regras = []
    for eight_way in (False, True):
        por_par, valido, mudou_algo = [], True, False
        for gi, go in pares_io:
            bgi = _detect_bg(gi)
            objs = _extrair_cc(gi, eight_way=eight_way, por_cor=True, bg=bgi)
            if not objs: valido = False; break
            items, szs = [], [o["size"] for o in objs]
            for ob in objs:
                cs_out = {int(go[r, c]) for r, c, _ in ob["pixels"]}
                if len(cs_out) != 1: valido = False; break
                c_out = next(iter(cs_out))
                if c_out != ob["color"]: mudou_algo = True
                items.append((ob, c_out))
            if not valido: break
            por_par.append((gi, bgi, items, szs))
        if not valido or not mudou_algo: continue

        for feat_name in ("n_holes", "is_rect", "size", "is_max_min", "touch_color", "aspect", "bbox_shape", "sym"):
            mapa, ok_feat = {}, True
            for gi, bgi, items, szs in por_par:
                for ob, c_out in items:
                    fv = _feat_objeto(gi, ob, feat_name, bgi, szs)
                    val_out = "KEEP" if c_out == ob["color"] else ("BG" if c_out == bgi else c_out)
                    if fv in mapa and mapa[fv] != val_out: ok_feat = False; break
                    mapa[fv] = val_out
                if not ok_feat: break
            if ok_feat and any(v != "KEEP" for v in mapa.values()):
                regras.append((eight_way, feat_name, mapa))
                if len(regras) >= 3: return regras
    return regras


def _aplicar_shift(g: np.ndarray, dr: int, dc: int, wrap: bool, bg: int) -> np.ndarray:
    h, w = g.shape
    out = np.full_like(g, bg)
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg:
                nr, nc = r + dr, c + dc
                if wrap: out[nr % h, nc % w] = g[r, c]
                elif 0 <= nr < h and 0 <= nc < w: out[nr, nc] = g[r, c]
    return out


def _induzir_shift(pares_io: list[tuple[np.ndarray, np.ndarray]]):
    # Deslocamento rigido constante (dr, dc)
    shifts = set()
    for gi, go in pares_io:
        bgi = _detect_bg(gi)
        yi, xi = np.where(gi != bgi); yo, xo = np.where(go != bgi)
        if len(yi) == 0 or len(yi) != len(yo): return None
        shifts.add((int(round(np.mean(yo) - np.mean(yi))), int(round(np.mean(xo) - np.mean(xi)))))
    if len(shifts) != 1: return None
    dr, dc = next(iter(shifts))
    if (dr, dc) == (0, 0): return None
    for wrap in (False, True):
        if all(np.array_equal(_aplicar_shift(gi, dr, dc, wrap, _detect_bg(gi)), go) for gi, go in pares_io):
            return (dr, dc, wrap)
    return None


def _slide_obj_toward(g: np.ndarray, sel_mode: str, touch: bool, bg: int) -> np.ndarray:
    h, w = g.shape
    objs = _extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if len(objs) < 2: return g.copy()
    if sel_mode == "min_size":
        mn = min(o["size"] for o in objs); c = [o for o in objs if o["size"] == mn]
        mob = c[0] if len(c) == 1 else None
    elif sel_mode == "max_size":
        mx = max(o["size"] for o in objs); c = [o for o in objs if o["size"] == mx]
        mob = c[0] if len(c) == 1 else None
    elif sel_mode == "not_border":
        c = [o for o in objs if o["bbox"][0] > 0 and o["bbox"][1] > 0 and o["bbox"][2] < h - 1 and o["bbox"][3] < w - 1]
        mob = c[0] if len(c) == 1 else None
    elif sel_mode == "rare_color":
        cnt = Counter(int(x) for x in g.flatten() if x != bg)
        rc = cnt.most_common()[-1][0] if cnt else bg
        c = [o for o in objs if o["color"] == rc]
        mob = c[0] if len(c) == 1 else None
    else:
        mob = None
    if mob is None: return g.copy()

    out = g.copy()
    pix = [(r, c, v) for r, c, v in mob["pixels"]]
    for r, c, _ in pix: out[r, c] = bg

    # Descobre qual direcao cardinal atinge outro objeto sem sair do grid
    hits = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        cur = pix; steps = 0; hit = False
        while True:
            nxt = [(r + dr, c + dc, v) for r, c, v in cur]
            if not all(0 <= nr < h and 0 <= nc < w for nr, nc, _ in nxt): break
            if any(out[nr, nc] != bg for nr, nc, _ in nxt):
                hit = True; break
            cur = nxt; steps += 1
        if hit:
            hits.append((steps, dr, dc, cur))
    if not hits: return g.copy()
    hits.sort(key=lambda x: x[0])
    _, dr, dc, final_pix = hits[0]
    if not touch:
        # Volta 0 ou avanca? touch=True significa encostar 1 passo antes da colisao (final_pix)
        pass
    for r, c, v in final_pix: out[r, c] = v
    return out


def _induzir_slide_fisico(pares_io: list[tuple[np.ndarray, np.ndarray]]):
    if len(pares_io) < 2: return None
    for sel_mode in ("min_size", "max_size", "not_border", "rare_color"):
        if all(np.array_equal(_slide_obj_toward(gi, sel_mode, True, _detect_bg(gi)), go) for gi, go in pares_io):
            return sel_mode
    return None


def _crop_obj_subgrid(g: np.ndarray, ob: dict, masked: bool, bg: int) -> np.ndarray:
    r0, c0, r1, c1 = ob["bbox"]
    if not masked: return g[r0:r1 + 1, c0:c1 + 1].copy()
    out = np.full((r1 - r0 + 1, c1 - c0 + 1), bg, dtype=g.dtype)
    for r, c, v in ob["pixels"]: out[r - r0, c - c0] = v
    return out


def _obj_shape_sig(ob: dict) -> tuple:
    r0, c0, r1, c1 = ob["bbox"]
    return tuple(sorted((r - r0, c - c0) for r, c, _ in ob["pixels"]))


def _selecionar_por_regra_shrink(g: np.ndarray, objs: list[dict], rule: str, bg: int):
    if not objs: return None
    if rule == "max_size":
        mx = max(o["size"] for o in objs); c = [o for o in objs if o["size"] == mx]; return c[0] if len(c) == 1 else None
    if rule == "min_size":
        mn = min(o["size"] for o in objs); c = [o for o in objs if o["size"] == mn]; return c[0] if len(c) == 1 else None
    if rule == "most_colors":
        mx = max(o["n_colors"] for o in objs); c = [o for o in objs if o["n_colors"] == mx]; return c[0] if len(c) == 1 else None
    if rule == "max_holes":
        hs = [(_contar_furos_obj(g, o), o) for o in objs]; mx = max(x[0] for x in hs)
        if mx == 0: return None
        c = [o for h_val, o in hs if h_val == mx]; return c[0] if len(c) == 1 else None
    if rule == "unique_color":
        cc = Counter(o["color"] for o in objs); c = [o for o in objs if cc[o["color"]] == 1]; return c[0] if len(c) == 1 else None
    if rule == "unique_shape":
        sc = Counter(_obj_shape_sig(o) for o in objs); c = [o for o in objs if sc[_obj_shape_sig(o)] == 1]; return c[0] if len(c) == 1 else None
    if rule == "sym_4way":
        c = []
        for o in objs:
            r0, c0, r1, c1 = o["bbox"]; m = np.zeros((r1 - r0 + 1, c1 - c0 + 1), dtype=bool)
            for r, col, _ in o["pixels"]: m[r - r0, col - c0] = True
            if np.array_equal(m, np.fliplr(m)) and np.array_equal(m, np.flipud(m)): c.append(o)
        return c[0] if len(c) == 1 else None
    if rule == "not_sym_hv":
        c = []
        for o in objs:
            r0, c0, r1, c1 = o["bbox"]; m = np.zeros((r1 - r0 + 1, c1 - c0 + 1), dtype=bool)
            for r, col, _ in o["pixels"]: m[r - r0, col - c0] = True
            if not (np.array_equal(m, np.fliplr(m)) and np.array_equal(m, np.flipud(m))): c.append(o)
        return c[0] if len(c) == 1 else None
    return None


def _induzir_selecao_objeto_shrink(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> tuple:
    if len(pares_io) < 2: return None
    rules = ("max_holes", "most_colors", "unique_color", "unique_shape", "sym_4way", "not_sym_hv", "max_size", "min_size")
    for eight_way, por_cor, masked in ((False, True, False), (False, False, False), (True, False, False), (False, True, True), (False, False, True)):
        objs_por_par, ok_all = [], True
        for gi, go in pares_io:
            bgi = _detect_bg(gi)
            objs = _extrair_cc(gi, eight_way=eight_way, por_cor=por_cor, bg=bgi)
            if len(objs) < 2 or not any(np.array_equal(_crop_obj_subgrid(gi, o, masked, bgi), go) for o in objs):
                ok_all = False; break
            objs_por_par.append((gi, go, bgi, objs))
        if not ok_all: continue
        for rule in rules:
            if all((sel := _selecionar_por_regra_shrink(gi, objs, rule, bgi)) is not None and np.array_equal(_crop_obj_subgrid(gi, sel, masked, bgi), go) for gi, go, bgi, objs in objs_por_par):
                return (eight_way, por_cor, masked, rule)
    return None


def _pad_and_nbrs(g: np.ndarray, bg: int):
    p = np.pad(g, 1, mode="constant", constant_values=bg)
    n4 = ((p[:-2, 1:-1] != bg).astype(np.int32) + (p[2:, 1:-1] != bg).astype(np.int32) +
          (p[1:-1, :-2] != bg).astype(np.int32) + (p[1:-1, 2:] != bg).astype(np.int32))
    d4 = ((p[:-2, :-2] != bg).astype(np.int32) + (p[:-2, 2:] != bg).astype(np.int32) +
          (p[2:, :-2] != bg).astype(np.int32) + (p[2:, 2:] != bg).astype(np.int32))
    s4 = ((p[:-2, 1:-1] == g).astype(np.int32) + (p[2:, 1:-1] == g).astype(np.int32) +
          (p[1:-1, :-2] == g).astype(np.int32) + (p[1:-1, 2:] == g).astype(np.int32))
    rnz = np.sum(g != bg, axis=1, keepdims=True)
    cnz = np.sum(g != bg, axis=0, keepdims=True)
    return p, n4, d4, s4, rnz, cnz


def _nbr_mode(p: np.ndarray, r: int, c: int, bg: int) -> int:
    vals = [int(p[r + dr, c + dc]) for dr in (0, 1, 2) for dc in (0, 1, 2) if (dr, dc) != (1, 1) and p[r + dr, c + dc] != bg]
    return Counter(vals).most_common(1)[0][0] if vals else bg


def _cell_key(g, p, n4, d4, s4, rnz, cnz, r: int, c: int, bgi: int, mode: str):
    v = int(g[r, c])
    if mode == "bg_n4": return (v == bgi, int(n4[r, c]))
    if mode in ("bg_n4_d4", "bg_n4_d4_rel"): return (v == bgi, int(n4[r, c]), int(d4[r, c]))
    if mode == "bg_rc_cross": return (v == bgi, int(rnz[r, 0] >= 2), int(cnz[0, c] >= 2), int(n4[r, c] > 0))
    if mode == "c_n4_d4": return (v, int(n4[r, c]), int(d4[r, c]))
    return (v, int(n4[r, c]), int(s4[r, c]))


def _induzir_regra_celular(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> tuple:
    if len(pares_io) < 2: return None
    for mode in ("bg_n4", "bg_n4_d4", "bg_n4_d4_rel", "bg_rc_cross", "c_n4_d4", "c_n4_s4"):
        rel = (mode == "bg_n4_d4_rel"); ok_loo = True
        for hold in range(len(pares_io)):
            m_tr, ok_tr = {}, True
            for idx, (gi, go) in enumerate(pares_io):
                if idx == hold: continue
                bgi = _detect_bg(gi); p, n4, d4, s4, rnz, cnz = _pad_and_nbrs(gi, bgi)
                for r in range(gi.shape[0]):
                    for c in range(gi.shape[1]):
                        k = _cell_key(gi, p, n4, d4, s4, rnz, cnz, r, c, bgi, mode); vo = int(go[r, c])
                        val = ("NBR_MODE" if vo == _nbr_mode(p, r, c, bgi) else vo) if (rel and int(gi[r, c]) == bgi and vo != bgi) else vo
                        if k in m_tr and m_tr[k] != val: ok_tr = False; break
                        m_tr[k] = val
                    if not ok_tr: break
                if not ok_tr: break
            if not ok_tr: ok_loo = False; break
            gi_h, go_h = pares_io[hold]; bgi = _detect_bg(gi_h); p, n4, d4, s4, rnz, cnz = _pad_and_nbrs(gi_h, bgi)
            for r in range(gi_h.shape[0]):
                for c in range(gi_h.shape[1]):
                    k = _cell_key(gi_h, p, n4, d4, s4, rnz, cnz, r, c, bgi, mode)
                    pred_raw = m_tr.get(k, int(gi_h[r, c]))
                    pred = _nbr_mode(p, r, c, bgi) if pred_raw == "NBR_MODE" else pred_raw
                    if pred != int(go_h[r, c]): ok_loo = False; break
                if not ok_loo: break
            if not ok_loo: break
        if ok_loo:
            final_map = {}
            for gi, go in pares_io:
                bgi = _detect_bg(gi); p, n4, d4, s4, rnz, cnz = _pad_and_nbrs(gi, bgi)
                for r in range(gi.shape[0]):
                    for c in range(gi.shape[1]):
                        k = _cell_key(gi, p, n4, d4, s4, rnz, cnz, r, c, bgi, mode); vo = int(go[r, c])
                        final_map[k] = ("NBR_MODE" if vo == _nbr_mode(p, r, c, bgi) else vo) if (rel and int(gi[r, c]) == bgi and vo != bgi) else vo
            return (mode, final_map)
    return None


def _split_halves(g: np.ndarray, axis: int, bg: int):
    h, w = g.shape
    if axis == 0:
        d = next((r for r in range(1, h - 1) if len(set(g[r, :])) == 1 and g[r, 0] != bg), None)
        return (g[:d, :], g[d + 1:, :]) if d is not None else ((g[:h // 2, :], g[h // 2:, :]) if h % 2 == 0 else (None, None))
    d = next((c for c in range(1, w - 1) if len(set(g[:, c])) == 1 and g[0, c] != bg), None)
    return (g[:, :d], g[:, d + 1:]) if d is not None else ((g[:, :w // 2], g[:, w // 2:]) if w % 2 == 0 else (None, None))


def _induzir_split_truth_table(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> tuple:
    if len(pares_io) < 2: return None
    for axis in (0, 1):
        for kind in ("bool_rel", "bool", "color"):
            ok_loo = True
            for hold in range(len(pares_io)):
                tt_tr, ok_tr = {}, True
                for idx, (gi, go) in enumerate(pares_io):
                    if idx == hold: continue
                    bg = _detect_bg(gi); a, b = _split_halves(gi, axis, bg)
                    if a is None or b is None or a.shape != b.shape or a.shape != go.shape: ok_tr = False; break
                    od_go = _dom_color(go, bg=bg)
                    for r in range(a.shape[0]):
                        for c in range(a.shape[1]):
                            k = (int(a[r, c] != bg), int(b[r, c] != bg)) if kind.startswith("bool") else (int(a[r, c]), int(b[r, c]))
                            vo = int(go[r, c])
                            val = ("BG" if vo == bg else ("A" if vo == int(a[r, c]) != bg else ("B" if vo == int(b[r, c]) != bg else ("OD" if vo == od_go else vo)))) if kind == "bool_rel" else vo
                            if k in tt_tr and tt_tr[k] != val: ok_tr = False; break
                            tt_tr[k] = val
                        if not ok_tr: break
                    if not ok_tr: break
                if not ok_tr: ok_loo = False; break
                gi_h, go_h = pares_io[hold]; bg = _detect_bg(gi_h); a, b = _split_halves(gi_h, axis, bg)
                if a is None or b is None or a.shape != b.shape or a.shape != go_h.shape: ok_loo = False; break
                od_h = _dom_color(go_h, bg=bg)
                for r in range(a.shape[0]):
                    for c in range(a.shape[1]):
                        k = (int(a[r, c] != bg), int(b[r, c] != bg)) if kind.startswith("bool") else (int(a[r, c]), int(b[r, c]))
                        if k not in tt_tr: ok_loo = False; break
                        rv = tt_tr[k]
                        pred = bg if rv == "BG" else (int(a[r, c]) if rv == "A" else (int(b[r, c]) if rv == "B" else (od_h if rv == "OD" else rv)))
                        if pred != int(go_h[r, c]): ok_loo = False; break
                    if not ok_loo: break
                if not ok_loo: break
            if ok_loo:
                tt_full = {}
                for gi, go in pares_io:
                    bg = _detect_bg(gi); a, b = _split_halves(gi, axis, bg); od_go = _dom_color(go, bg=bg)
                    for r in range(a.shape[0]):
                        for c in range(a.shape[1]):
                            k = (int(a[r, c] != bg), int(b[r, c] != bg)) if kind.startswith("bool") else (int(a[r, c]), int(b[r, c]))
                            vo = int(go[r, c])
                            tt_full[k] = ("BG" if vo == bg else ("A" if vo == int(a[r, c]) != bg else ("B" if vo == int(b[r, c]) != bg else ("OD" if vo == od_go else vo)))) if kind == "bool_rel" else vo
                return (axis, kind, tt_full)
    return None


def _extrair_celulas_grade(g: np.ndarray, bg: int = None) -> tuple[list[dict], tuple[int, int]]:
    if bg is None: bg = _detect_bg(g)
    h, w = g.shape
    r_divs = [r for r in range(1, h - 1) if len(set(g[r, :])) == 1 and g[r, 0] != bg]
    c_divs = [c for c in range(1, w - 1) if len(set(g[:, c])) == 1 and g[0, c] != bg]
    if not r_divs and not c_divs: return [], (0, 0)
    pts_r = [-1] + r_divs + [h]; pts_c = [-1] + c_divs + [w]
    rf = [(pts_r[i] + 1, pts_r[i + 1]) for i in range(len(pts_r) - 1) if pts_r[i + 1] - pts_r[i] > 1]
    cf = [(pts_c[i] + 1, pts_c[i + 1]) for i in range(len(pts_c) - 1) if pts_c[i + 1] - pts_c[i] > 1]
    if not rf or not cf or (len(rf) == 1 and len(cf) == 1): return [], (0, 0)
    cells = []
    for ri, (r0, r1) in enumerate(rf):
        for ci, (c0, c1) in enumerate(cf):
            sub = g[r0:r1, c0:c1]
            pix = [(r0 + r, c0 + c, int(sub[r, c])) for r in range(r1 - r0) for c in range(c1 - c0) if sub[r, c] != bg]
            cells.append({"color": _dom_color(sub, bg=bg) if pix else bg, "size": len(pix), "pixels": pix, "bbox": (r0, c0, r1 - 1, c1 - 1), "subgrid": sub.copy(), "cell_coord": (ri, ci), "grid_shape": (len(rf), len(cf))})
    return cells, (len(rf), len(cf))


def induzir_contexto(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    bgs = [_detect_bg(gi) for gi, _ in pares_io]
    bg = Counter(bgs).most_common(1)[0][0]
    ctx = {"bg": bg, "fill_color": 1, "out_dom": 1, "color_map": {}, "size_palette": [], "obj_rules": [], "shrink_obj_rule": None, "shift_rule": None, "slide_rule": None, "cell_rule": None, "split_tt": None, "occluder_color": None, "scale_factor": (1, 1), "down_factor": (1, 1), "regime": "MIXED", "px_eq": False, "is_erase": False}
    out_nz, new_on_bg, in_cols, out_cols = [], [], set(), set()
    for gi, go in pares_io:
        bgi = _detect_bg(gi)
        in_cols.update(int(x) for x in np.unique(gi) if x != bgi)
        out_cols.update(int(x) for x in np.unique(go) if x != bgi)
        out_nz.extend(int(x) for x in go.flatten() if x != bgi)
        if gi.shape == go.shape: new_on_bg.extend(int(x) for x in go[(gi == bgi) & (go != bgi)])
    if out_nz: ctx["out_dom"] = Counter(out_nz).most_common(1)[0][0]
    ctx["fill_color"] = Counter(new_on_bg).most_common(1)[0][0] if new_on_bg else ctx["out_dom"]

    if all(gi.shape == go.shape for gi, go in pares_io):
        ctx["regime"] = "SAME_SHAPE"
        ctx["px_eq"] = all(Counter(gi.flatten().tolist()) == Counter(go.flatten().tolist()) for gi, go in pares_io)
        ctx["is_erase"] = all(np.sum(go != _detect_bg(gi)) < np.sum(gi != _detect_bg(gi)) for gi, go in pares_io)
    elif all(go.shape[0] >= gi.shape[0] and go.shape[1] >= gi.shape[1] and go.size > gi.size for gi, go in pares_io):
        ratios = {(go.shape[0] // gi.shape[0], go.shape[1] // gi.shape[1]) for gi, go in pares_io if go.shape[0] % gi.shape[0] == 0 and go.shape[1] % gi.shape[1] == 0}
        if len(ratios) == 1 and all(go.shape[0] % gi.shape[0] == 0 and go.shape[1] % gi.shape[1] == 0 for gi, go in pares_io):
            ctx["scale_factor"] = next(iter(ratios)); ctx["regime"] = "GROW_INT"
        elif all(go.shape == (gi.shape[0] * gi.shape[0], gi.shape[1] * gi.shape[1]) for gi, go in pares_io):
            ctx["regime"] = "GROW_SELF"
        else: ctx["regime"] = "GROW_OTHER"
    elif all(go.size <= gi.size for gi, go in pares_io):
        ctx["regime"] = "SHRINK"
        ratios = {(gi.shape[0] // go.shape[0], gi.shape[1] // go.shape[1]) for gi, go in pares_io if gi.shape[0] % go.shape[0] == 0 and gi.shape[1] % go.shape[1] == 0}
        if len(ratios) == 1 and all(gi.shape[0] % go.shape[0] == 0 and gi.shape[1] % go.shape[1] == 0 for gi, go in pares_io):
            ctx["down_factor"] = next(iter(ratios))
        ctx["split_tt"] = _induzir_split_truth_table(pares_io)
        ctx["shrink_obj_rule"] = _induzir_selecao_objeto_shrink(pares_io)

    if ctx["regime"] == "SAME_SHAPE":
        if ctx["px_eq"]:
            ctx["shift_rule"] = _induzir_shift(pares_io)
            ctx["slide_rule"] = _induzir_slide_fisico(pares_io)

        obs = {}
        for gi, go in pares_io:
            bgi = _detect_bg(gi)
            for c_in in np.unique(gi):
                if c_in != bgi: obs.setdefault(int(c_in), set()).update(int(x) for x in go[gi == c_in])
        cmap = {c: next(iter(vs)) for c, vs in obs.items() if len(vs) == 1}
        if cmap and any(k != v for k, v in cmap.items()): ctx["color_map"] = cmap

        gone = in_cols - out_cols
        if len(gone) == 1:
            cand_occ = next(iter(gone))
            if all(np.any(gi == cand_occ) for gi, _ in pares_io): ctx["occluder_color"] = cand_occ

        pal_ranks, ok_pal = {}, True
        for gi, go in pares_io:
            objs = sorted(_extrair_cc(gi, por_cor=True, bg=_detect_bg(gi)), key=lambda o: o["size"], reverse=True)
            for rk, ob in enumerate(objs):
                cols = {int(go[r, c]) for r, c, _ in ob["pixels"]}
                if len(cols) != 1: ok_pal = False; break
                c_out = next(iter(cols))
                if rk in pal_ranks and pal_ranks[rk] != c_out: ok_pal = False; break
                pal_ranks[rk] = c_out
            if not ok_pal: break
        if ok_pal and pal_ranks: ctx["size_palette"] = [pal_ranks[k] for k in sorted(pal_ranks.keys())]

        if all(np.array_equal(gi != _detect_bg(gi), go != _detect_bg(gi)) or np.sum(go != _detect_bg(gi)) <= np.sum(gi != _detect_bg(gi)) for gi, go in pares_io):
            ctx["obj_rules"] = _induzir_regras_objetos(pares_io)
        ctx["cell_rule"] = _induzir_regra_celular(pares_io)
    return ctx


def assinatura_task(pares: list[tuple[np.ndarray, np.ndarray]], ctx: dict) -> str:
    toks = [f"reg_{ctx['regime'].lower()}"]
    if ctx["bg"] != 0: toks.append("bg_nonzero")
    if ctx["color_map"]: toks.append("has_cmap")
    if ctx["obj_rules"]: toks.append("has_obj_rule")
    if ctx["shrink_obj_rule"]: toks.append("has_shrink_obj_rule")
    if ctx["shift_rule"]: toks.append("has_shift_rule")
    if ctx["slide_rule"]: toks.append("has_slide_rule")
    if ctx["cell_rule"]: toks.append("has_cell_rule")
    if ctx["split_tt"]: toks.append("has_split_tt")
    if ctx["occluder_color"] is not None: toks.append("has_occluder")
    if ctx["down_factor"] != (1, 1): toks.append("has_down_factor")
    if ctx["px_eq"]: toks.append("px_counts_equal")
    if ctx["is_erase"]: toks.append("is_erase")
    in_cols = {int(x) for gi, _ in pares for x in np.unique(gi) if x != _detect_bg(gi)}
    out_cols = {int(x) for _, go in pares for x in np.unique(go) if x != _detect_bg(go)}
    toks.append(f"cols_{min(len(in_cols) + 1, 6)}")
    if in_cols == out_cols: toks.append("cols_same")
    elif out_cols - in_cols: toks.append("cols_added")
    if any(any(len(set(gi[r, :])) == 1 and gi[r, 0] != _detect_bg(gi) for r in range(1, gi.shape[0] - 1)) for gi, _ in pares): toks.append("div_h")
    if any(any(len(set(gi[:, c])) == 1 and gi[0, c] != _detect_bg(gi) for c in range(1, gi.shape[1] - 1)) for gi, _ in pares): toks.append("div_v")
    if any(len(_extrair_cc(gi, bg=_detect_bg(gi))) > 3 for gi, _ in pares): toks.append("multi_obj")
    return " ".join(toks)


# ==============================================================================
# 3. PRIMITIVAS GLOBAIS v9
# ==============================================================================
def _op_apply_color_map(g: np.ndarray, ctx: dict) -> np.ndarray:
    cmap = ctx.get("color_map", {})
    if not cmap: return g.copy()
    out = g.copy()
    for k, v in cmap.items(): out[g == k] = v
    return out


def _op_apply_shift_rule(g: np.ndarray, ctx: dict) -> np.ndarray:
    sr = ctx.get("shift_rule")
    if sr is None: return g.copy()
    dr, dc, wrap = sr
    return _aplicar_shift(g, dr, dc, wrap, _detect_bg(g))


def _op_apply_slide_rule(g: np.ndarray, ctx: dict) -> np.ndarray:
    sr = ctx.get("slide_rule")
    if sr is None: return g.copy()
    return _slide_obj_toward(g, sr, True, _detect_bg(g))


def _op_apply_obj_rule(g: np.ndarray, ctx: dict, idx: int = 0) -> np.ndarray:
    rules = ctx.get("obj_rules", [])
    if idx >= len(rules): return g.copy()
    eight_way, feat_name, mapa = rules[idx]; bg = _detect_bg(g); out = g.copy()
    objs = _extrair_cc(g, eight_way=eight_way, por_cor=True, bg=bg); szs = [o["size"] for o in objs]
    for ob in objs:
        fv = _feat_objeto(g, ob, feat_name, bg, szs)
        if fv in mapa:
            rv = mapa[fv]
            if rv == "KEEP": continue
            c_new = bg if rv == "BG" else rv
            for r, c, _ in ob["pixels"]: out[r, c] = c_new
    return out


def _op_apply_shrink_obj_rule(g: np.ndarray, ctx: dict) -> np.ndarray:
    sr = ctx.get("shrink_obj_rule")
    if sr is None: return g.copy()
    eight_way, por_cor, masked, rule = sr
    bg = _detect_bg(g); objs = _extrair_cc(g, eight_way=eight_way, por_cor=por_cor, bg=bg)
    sel = _selecionar_por_regra_shrink(g, objs, rule, bg)
    return _crop_obj_subgrid(g, sel, masked, bg) if sel is not None else g.copy()


def _op_apply_cell_rule(g: np.ndarray, ctx: dict) -> np.ndarray:
    cr = ctx.get("cell_rule")
    if cr is None: return g.copy()
    mode, mapa = cr; bg = _detect_bg(g); p, n4, d4, s4, rnz, cnz = _pad_and_nbrs(g, bg); out = g.copy()
    for r in range(g.shape[0]):
        for c in range(g.shape[1]):
            k = _cell_key(g, p, n4, d4, s4, rnz, cnz, r, c, bg, mode)
            if k in mapa:
                val = mapa[k]; out[r, c] = _nbr_mode(p, r, c, bg) if val == "NBR_MODE" else val
    return out


def _op_split_truth_table(g: np.ndarray, ctx: dict) -> np.ndarray:
    st = ctx.get("split_tt")
    if st is None: return g.copy()
    axis, kind, tt = st; bg = _detect_bg(g); a, b = _split_halves(g, axis, bg)
    if a is None or b is None or a.shape != b.shape: return g.copy()
    od = ctx.get("out_dom") or _dom_color(g, bg=bg); out = np.full_like(a, bg)
    for r in range(a.shape[0]):
        for c in range(a.shape[1]):
            k = (int(a[r, c] != bg), int(b[r, c] != bg)) if kind.startswith("bool") else (int(a[r, c]), int(b[r, c]))
            rv = tt.get(k, bg)
            if kind == "bool_rel":
                out[r, c] = bg if rv == "BG" else (int(a[r, c]) if rv == "A" else (int(b[r, c]) if rv == "B" else (od if rv == "OD" else rv)))
            else: out[r, c] = rv
    return out


def _op_color_by_obj_size(g: np.ndarray, ctx: dict) -> np.ndarray:
    pal = ctx.get("size_palette", [])
    if not pal: return g.copy()
    out = g.copy()
    for rk, ob in enumerate(sorted(_extrair_cc(g, por_cor=True, bg=_detect_bg(g)), key=lambda o: o["size"], reverse=True)):
        if rk < len(pal):
            for r, c, _ in ob["pixels"]: out[r, c] = pal[rk]
    return out


def _op_fill_enclosed(g: np.ndarray, ctx: dict, mode: str = "flat") -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; vis = np.zeros((h, w), dtype=bool); q = deque()
    for r in range(h):
        for c in (0, w - 1):
            if g[r, c] == bg and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    for c in range(w):
        for r in (0, h - 1):
            if g[r, c] == bg and not vis[r, c]: vis[r, c] = True; q.append((r, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] == bg: vis[nr, nc] = True; q.append((nr, nc))
    out = g.copy()
    if mode == "flat":
        out[(g == bg) & (~vis)] = ctx.get("fill_color") or _dom_color(g, bg=bg); return out
    holes = (g == bg) & (~vis); v_h = np.zeros((h, w), dtype=bool)
    for r in range(h):
        for c in range(w):
            if holes[r, c] and not v_h[r, c]:
                comp, b_cols = [], []; qh = deque([(r, c)]); v_h[r, c] = True
                while qh:
                    cr, cc = qh.popleft(); comp.append((cr, cc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w:
                            if holes[nr, nc] and not v_h[nr, nc]: v_h[nr, nc] = True; qh.append((nr, nc))
                            elif g[nr, nc] != bg: b_cols.append(int(g[nr, nc]))
                if mode == "rect":
                    rs = [p[0] for p in comp]; cs = [p[1] for p in comp]
                    if len(comp) != (max(rs) - min(rs) + 1) * (max(cs) - min(cs) + 1): continue
                fc = Counter(b_cols).most_common(1)[0][0] if (mode == "border" and b_cols) else (ctx.get("fill_color") or _dom_color(g, bg=bg))
                for cr, cc in comp: out[cr, cc] = fc
    return out


def _sym_auto_box(sub: np.ndarray, bg: int) -> np.ndarray:
    cands_occ = [bg]
    for ob in _extrair_cc(sub, eight_way=False, por_cor=True, bg=bg):
        if ob["size"] >= 4 and ob["color"] not in cands_occ:
            r0, c0, r1, c1 = ob["bbox"]
            if ob["size"] == (r1 - r0 + 1) * (c1 - c0 + 1): cands_occ.append(ob["color"])
    tfs = [lambda a: np.fliplr(a), lambda a: np.flipud(a), lambda a: np.rot90(a, 2)]
    if sub.shape[0] == sub.shape[1]: tfs.append(lambda a: a.T)
    for occ in cands_occ:
        mask = (sub == occ)
        if not np.any(mask): continue
        for tf in tfs:
            tg = tf(sub); out = sub.copy(); fill = mask & (tg != occ)
            if not np.any(fill): continue
            out[fill] = tg[fill]
            if np.array_equal(out, tf(out)) and not (occ != bg and np.any(out == occ)): return out
        out4 = sub.copy()
        for tf in (np.fliplr, np.flipud, lambda a: np.rot90(a, 2)):
            tg = tf(out4); f4 = (out4 == occ) & (tg != occ); out4[f4] = tg[f4]
        if np.array_equal(out4, np.fliplr(out4)) and np.array_equal(out4, np.flipud(out4)) and not np.array_equal(out4, sub): return out4
    return None


def _op_complete_sym_auto(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); res = _sym_auto_box(g, bg)
    if res is not None: return res
    ys, xs = np.where(g != bg)
    if len(ys) > 0:
        r0, r1, c0, c1 = ys.min(), ys.max(), xs.min(), xs.max()
        if (r1 - r0 + 1, c1 - c0 + 1) != g.shape and (r1 - r0 + 1) >= 3 and (c1 - c0 + 1) >= 3:
            sub_res = _sym_auto_box(g[r0:r1 + 1, c0:c1 + 1], bg)
            if sub_res is not None:
                out = g.copy(); out[r0:r1 + 1, c0:c1 + 1] = sub_res; return out
    return g.copy()


def _op_outline(g: np.ndarray, ctx: dict, eight_way: bool = False) -> np.ndarray:
    bg = _detect_bg(g); fc = ctx.get("fill_color") or _dom_color(g, bg=bg)
    h, w = g.shape; out = g.copy()
    vizs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not eight_way else ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    for r in range(h):
        for c in range(w):
            if g[r, c] == bg and any(0 <= r + dr < h and 0 <= c + dc < w and g[r + dr, c + dc] != bg for dr, dc in vizs):
                out[r, c] = fc
    return out


def _op_interior_only(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; out = np.full_like(g, bg)
    for r in range(1, h - 1):
        for c in range(1, w - 1):
            if g[r, c] != bg and all(g[r + dr, c + dc] != bg for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                out[r, c] = g[r, c]
    return out


def _op_gravity_trail(g: np.ndarray, direction: str) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; out = g.copy()
    dr, dc = {"down": (1, 0), "up": (-1, 0), "right": (0, 1), "left": (0, -1)}[direction]
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg:
                cor = int(g[r, c]); nr, nc = r + dr, c + dc
                while 0 <= nr < h and 0 <= nc < w and out[nr, nc] == bg:
                    out[nr, nc] = cor; nr += dr; nc += dc
    return out


def _op_extend_cross(g: np.ndarray, ctx: dict, mode: str = "hv") -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; out = g.copy()
    for ob in _extrair_cc(g, eight_way=False, por_cor=True, bg=bg):
        if ob["size"] == 1:
            r, c, cor = ob["pixels"][0]
            if mode in ("h", "hv"):
                for cc in range(w):
                    if out[r, cc] == bg: out[r, cc] = cor
            if mode in ("v", "hv"):
                for rr in range(h):
                    if out[rr, c] == bg: out[rr, c] = cor
    return out


def _op_ray_to_obstacle(g: np.ndarray, ctx: dict, order_vh: bool = False) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; out = g.copy()
    dirs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if order_vh else ((0, -1), (0, 1), (-1, 0), (1, 0))
    for dr, dc in dirs:
        for ob in _extrair_cc(g, eight_way=False, por_cor=True, bg=bg):
            if ob["size"] == 1:
                r, c, cor = ob["pixels"][0]; nr, nc = r + dr, c + dc; hit = False; steps = []
                while 0 <= nr < h and 0 <= nc < w:
                    if g[nr, nc] != bg: hit = True; break
                    steps.append((nr, nc)); nr += dr; nc += dc
                if hit:
                    for sr, sc in steps:
                        if out[sr, sc] == bg: out[sr, sc] = cor
    return out


def _op_axis_reflect(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; out = g.copy()
    for r in range(1, h - 1):
        if len(set(g[r, :])) == 1 and g[r, 0] != bg:
            for dr in range(1, min(r + 1, h - r)):
                m1 = (out[r - dr, :] == bg) & (out[r + dr, :] != bg); m2 = (out[r + dr, :] == bg) & (out[r - dr, :] != bg)
                out[r - dr, m1] = out[r + dr, m1]; out[r + dr, m2] = out[r - dr, m2]
            return out
    for c in range(1, w - 1):
        if len(set(g[:, c])) == 1 and g[0, c] != bg:
            for dc in range(1, min(c + 1, w - c)):
                m1 = (out[:, c - dc] == bg) & (out[:, c + dc] != bg); m2 = (out[:, c + dc] == bg) & (out[:, c - dc] != bg)
                out[m1, c - dc] = out[m1, c + dc]; out[m2, c + dc] = out[m2, c - dc]
            return out
    return out


def _op_stamp_template(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape; objs = _extrair_cc(g, eight_way=True, por_cor=False, bg=bg)
    if len(objs) < 2: return g.copy()
    tpl = max(objs, key=lambda o: o["size"])
    if tpl["size"] < 3: return g.copy()
    r0, c0, r1, c1 = tpl["bbox"]; cr, cc = (r0 + r1) // 2, (c0 + c1) // 2
    rel = [(r - cr, c - cc, v) for r, c, v in tpl["pixels"]]; out = g.copy()
    for ob in objs:
        if ob is tpl or ob["size"] > 2: continue
        mr, mc, mcol = ob["pixels"][0]
        for dr, dc, _ in rel:
            nr, nc = mr + dr, mc + dc
            if 0 <= nr < h and 0 <= nc < w and out[nr, nc] == bg: out[nr, nc] = mcol
    return out


def _op_repair_periodic(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); occ = ctx.get("occluder_color")
    mask_miss = (g == bg) if occ is None else ((g == bg) | (g == occ))
    if not np.any(mask_miss): return g.copy()
    h, w = g.shape
    for ph in range(2, max(3, h // 2 + 1)):
        for pw in range(2, max(3, w // 2 + 1)):
            tpl = np.full((ph, pw), -1, dtype=np.int32); ok = True
            for r in range(h):
                for c in range(w):
                    if mask_miss[r, c]: continue
                    v = int(g[r, c])
                    if tpl[r % ph, c % pw] == -1: tpl[r % ph, c % pw] = v
                    elif tpl[r % ph, c % pw] != v: ok = False; break
                if not ok: break
            if ok and not np.any(tpl == -1):
                out = g.copy()
                for r in range(h):
                    for c in range(w):
                        if mask_miss[r, c]: out[r, c] = tpl[r % ph, c % pw]
                return out
    return g.copy()


def _op_complete_sym(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g); occ = ctx.get("occluder_color")
    miss = (g == occ) if occ is not None else (g == bg)
    if not np.any(miss): return g.copy()
    out = g.copy(); cand_grids = []
    if mode in ("h", "4way"): cand_grids.append(np.fliplr(g))
    if mode in ("v", "4way"): cand_grids.append(np.flipud(g))
    if mode in ("180", "4way"): cand_grids.append(np.rot90(g, 2))
    if mode == "diag" and g.shape[0] == g.shape[1]: cand_grids.append(g.T)
    for cg in cand_grids:
        fill = miss & (cg != bg) & ((cg != occ) if occ is not None else True)
        out[fill] = cg[fill]; miss = (out == occ) if occ is not None else (out == bg)
    return out


def _op_connect_hv(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); out = g.copy(); h, w = g.shape
    for r in range(h):
        d = {}
        for c in range(w):
            if g[r, c] != bg: d.setdefault(int(g[r, c]), []).append(c)
        for cor, cs in d.items():
            if len(cs) >= 2:
                for cm in range(cs[0] + 1, cs[-1]):
                    if out[r, cm] == bg: out[r, cm] = cor
    for c in range(w):
        d = {}
        for r in range(h):
            if g[r, c] != bg: d.setdefault(int(g[r, c]), []).append(r)
        for cor, rs in d.items():
            if len(rs) >= 2:
                for rm in range(rs[0] + 1, rs[-1]):
                    if out[rm, c] == bg: out[rm, c] = cor
    return out


def _op_connect_diag(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); out = g.copy(); h, w = g.shape; pts_c = {}
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg: pts_c.setdefault(int(g[r, c]), []).append((r, c))
    for cor, pts in pts_c.items():
        for i in range(len(pts)):
            r1, c1 = pts[i]
            for j in range(i + 1, len(pts)):
                r2, c2 = pts[j]; dr, dc = r2 - r1, c2 - c1
                if dr != 0 and abs(dr) == abs(dc):
                    sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                    for step in range(1, abs(dr)):
                        if out[r1 + sr * step, c1 + sc * step] == bg: out[r1 + sr * step, c1 + sc * step] = cor
    return out


def _op_gravity(g: np.ndarray, direction: str) -> np.ndarray:
    bg = _detect_bg(g); out = np.full_like(g, bg); h, w = g.shape
    if direction in ("down", "up"):
        for c in range(w):
            nz = [g[r, c] for r in range(h) if g[r, c] != bg]
            if direction == "down":
                for i, v in enumerate(reversed(nz)): out[h - 1 - i, c] = v
            else:
                for i, v in enumerate(nz): out[i, c] = v
    else:
        for r in range(h):
            nz = [g[r, c] for c in range(w) if g[r, c] != bg]
            if direction == "right":
                for i, v in enumerate(reversed(nz)): out[r, w - 1 - i] = v
            else:
                for i, v in enumerate(nz): out[r, i] = v
    return out


def _op_rigid_gravity(g: np.ndarray, direction: str) -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape
    dr, dc = {"down": (1, 0), "up": (-1, 0), "right": (0, 1), "left": (0, -1)}[direction]
    out = g.copy(); objs = _extrair_cc(out, eight_way=False, por_cor=True, bg=bg)
    key_fn = {"down": lambda o: -o["bbox"][2], "up": lambda o: o["bbox"][0], "right": lambda o: -o["bbox"][3], "left": lambda o: o["bbox"][1]}[direction]
    objs.sort(key=key_fn)
    for ob in objs:
        pix = [(r, c, v) for r, c, v in ob["pixels"]]
        for r, c, _ in pix: out[r, c] = bg
        while True:
            moved = [(r + dr, c + dc, v) for r, c, v in pix]
            if all(0 <= nr < h and 0 <= nc < w and out[nr, nc] == bg for nr, nc, _ in moved): pix = moved
            else: break
        for r, c, v in pix: out[r, c] = v
    return out


def _op_compress_empty(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    r_keep = [r for r in range(g.shape[0]) if np.any(g[r, :] != bg)]
    c_keep = [c for c in range(g.shape[1]) if np.any(g[:, c] != bg)]
    if not r_keep or not c_keep: return g.copy()
    return g[np.ix_(r_keep, c_keep)].copy()


def _op_crop_least(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); counts = Counter(int(x) for x in g.flatten() if x != bg)
    if not counts: return g.copy()
    ys, xs = np.where(g == counts.most_common()[-1][0])
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def _op_crop_nz(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); ys, xs = np.where(g != bg)
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy() if len(ys) else g.copy()


def _op_crop_frame_interior(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g); objs = _extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    com_furo = [o for o in objs if _contar_furos_obj(g, o) > 0]
    if not com_furo: return g.copy()
    ob = max(com_furo, key=lambda o: o["size"]); r0, c0, r1, c1 = ob["bbox"]
    if r1 - r0 >= 2 and c1 - c0 >= 2: return g[r0 + 1:r1, c0 + 1:c1].copy()
    return g[r0:r1 + 1, c0:c1 + 1].copy()


def _op_crop_obj(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g); objs = _extrair_cc(g, eight_way=False, por_cor=(mode != "most_colors"), bg=bg)
    if not objs: return g.copy()
    if mode == "largest": ob = max(objs, key=lambda o: o["size"])
    elif mode == "smallest": ob = min(objs, key=lambda o: o["size"])
    elif mode == "most_colors": ob = max(objs, key=lambda o: (o["n_colors"], o["size"]))
    else: return g.copy()
    r0, c0, r1, c1 = ob["bbox"]
    return g[r0:r1 + 1, c0:c1 + 1].copy()


def _op_color_rank_bar(g: np.ndarray, ctx: dict, orient: str = "h") -> np.ndarray:
    bg = _detect_bg(g); counts = Counter(int(x) for x in g.flatten() if x != bg)
    if not counts: return g.copy()
    cols = [c for c, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    return np.array([cols], dtype=g.dtype) if orient == "h" else np.array([[c] for c in cols], dtype=g.dtype)


def _op_blocks_regular(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    kh, kw = ctx.get("down_factor", (1, 1))
    if kh * kw < 2 or g.shape[0] % kh != 0 or g.shape[1] % kw != 0: return g.copy()
    bg = _detect_bg(g); bh, bw = g.shape[0] // kh, g.shape[1] // kw
    subs = [g[ri * bh:(ri + 1) * bh, ci * bw:(ci + 1) * bw] for ri in range(kh) for ci in range(kw)]
    if mode == "unique":
        cnt = Counter(tuple(s.flatten().tolist()) for s in subs)
        uniques = [s for s in subs if cnt[tuple(s.flatten().tolist())] == 1]
        return uniques[0].copy() if len(uniques) == 1 else g.copy()
    if mode == "most_nz": return max(subs, key=lambda s: int(np.sum(s != bg))).copy()
    if mode == "least_nz":
        nz = [s for s in subs if np.any(s != bg)]
        return min(nz, key=lambda s: int(np.sum(s != bg))).copy() if nz else g.copy()
    stack = np.stack([(s != bg) for s in subs], axis=0); cnt_nz = np.sum(stack, axis=0)
    if mode == "or": mask = cnt_nz >= 1
    elif mode == "and": mask = cnt_nz == len(subs)
    elif mode == "xor": mask = (cnt_nz % 2) == 1
    elif mode == "overlay":
        out = np.full((bh, bw), bg, dtype=g.dtype)
        for s in subs: m = (s != bg); out[m] = s[m]
        return out
    else: return g.copy()
    out = np.full((bh, bw), bg, dtype=g.dtype); out[mask] = ctx.get("out_dom") or _dom_color(g, bg=bg); return out


def _op_downsample_k(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    kh, kw = ctx.get("down_factor", (1, 1))
    if (kh, kw) == (1, 1) or g.shape[0] % kh != 0 or g.shape[1] % kw != 0: return g.copy()
    bg = _detect_bg(g); oh, ow = g.shape[0] // kh, g.shape[1] // kw
    if mode == "sample_00": return g[::kh, ::kw].copy()
    out = np.full((oh, ow), bg, dtype=g.dtype); fc = ctx.get("out_dom") or _dom_color(g, bg=bg)
    for r in range(oh):
        for c in range(ow):
            blk = g[r * kh:(r + 1) * kh, c * kw:(c + 1) * kw]
            nz = [int(x) for x in blk.flatten() if x != bg]
            if mode == "dom" and nz: out[r, c] = Counter(nz).most_common(1)[0][0]
            elif mode == "majority" and len(nz) * 2 >= blk.size: out[r, c] = Counter(nz).most_common(1)[0][0]
            elif mode == "any" and nz: out[r, c] = fc
            elif mode == "all" and len(nz) == blk.size: out[r, c] = fc
    return out


def _op_upscale_k(g: np.ndarray, ctx: dict) -> np.ndarray:
    kh, kw = ctx.get("scale_factor", (1, 1))
    if (kh, kw) == (1, 1) or g.shape[0] * kh > MAX_GRID or g.shape[1] * kw > MAX_GRID: return g.copy()
    return np.kron(g, np.ones((kh, kw), dtype=g.dtype))


def _op_add_border_1px(g: np.ndarray, ctx: dict) -> np.ndarray:
    if g.shape[0] + 2 > MAX_GRID or g.shape[1] + 2 > MAX_GRID: return g.copy()
    fc = ctx.get("fill_color") or ctx.get("out_dom") or 1
    return np.pad(g, 1, mode="constant", constant_values=fc)


def _op_self_tile(g: np.ndarray, ctx: dict, mode: str = "normal") -> np.ndarray:
    bg = _detect_bg(g); h, w = g.shape
    if h * h > MAX_GRID or w * w > MAX_GRID: return g.copy()
    out = np.full((h * h, w * w), bg, dtype=g.dtype)
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg:
                out[r * h:(r + 1) * h, c * w:(c + 1) * w] = np.where(g != bg, g[r, c], bg) if mode == "recolor" else g
    return out


def _op_tile_mirror_2x2(g: np.ndarray, ctx: dict) -> np.ndarray:
    if g.shape[0] * 2 > MAX_GRID or g.shape[1] * 2 > MAX_GRID: return g.copy()
    return np.vstack([np.hstack([g, np.fliplr(g)]), np.hstack([np.flipud(g), np.rot90(g, 2)])])


def _op_tile_rot_2x2(g: np.ndarray, ctx: dict) -> np.ndarray:
    if g.shape[0] * 2 > MAX_GRID or g.shape[1] * 2 > MAX_GRID or g.shape[0] != g.shape[1]: return g.copy()
    return np.vstack([np.hstack([g, np.rot90(g, 3)]), np.hstack([np.rot90(g, 1), np.rot90(g, 2)])])


def _split_comb(g: np.ndarray, ctx: dict, axis: int, mode: str) -> np.ndarray:
    bg = _detect_bg(g); a, b = _split_halves(g, axis, bg)
    if a is None or b is None or a.shape != b.shape: return g.copy()
    ma, mb = (a != bg), (b != bg)
    m = (ma & mb) if mode == "and" else ((ma | mb) if mode == "or" else (ma ^ mb))
    out = np.full_like(a, bg); out[m] = ctx.get("out_dom") or _dom_color(a, bg=bg); return out


def _grid_cells_op(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g); cells, _ = _extrair_celulas_grade(g, bg=bg)
    if len(cells) < 2: return g.copy()
    subs = [c["subgrid"] for c in cells]
    if len({s.shape for s in subs}) != 1: return g.copy()
    sh, sw = subs[0].shape
    if mode == "unique":
        cnt = Counter(tuple(s.flatten().tolist()) for s in subs)
        uniques = [s for s in subs if cnt[tuple(s.flatten().tolist())] == 1]
        return uniques[0].copy() if len(uniques) == 1 else g.copy()
    if mode == "most_nz": return max(subs, key=lambda s: int(np.sum(s != bg))).copy()
    if mode == "least_nz":
        nz = [s for s in subs if np.any(s != bg)]
        return min(nz, key=lambda s: int(np.sum(s != bg))).copy() if nz else g.copy()
    stack = np.stack([(s != bg) for s in subs], axis=0); cnt_nz = np.sum(stack, axis=0)
    if mode == "or": mask = cnt_nz >= 1
    elif mode == "and": mask = cnt_nz == len(subs)
    elif mode == "xor": mask = (cnt_nz % 2) == 1
    elif mode == "overlay":
        out = np.full((sh, sw), bg, dtype=g.dtype)
        for s in subs: m = (s != bg); out[m] = s[m]
        return out
    else: return g.copy()
    out = np.full((sh, sw), bg, dtype=g.dtype); out[mask] = ctx.get("out_dom") or _dom_color(g, bg=bg); return out


GLOBAL_OPS = {
    "apply_obj_rule_0": (lambda g, c: _op_apply_obj_rule(g, c, 0), "SAME_SHAPE"),
    "apply_obj_rule_1": (lambda g, c: _op_apply_obj_rule(g, c, 1), "SAME_SHAPE"),
    "apply_shrink_obj_rule": (_op_apply_shrink_obj_rule, "SHRINK"),
    "apply_shift_rule": (_op_apply_shift_rule, "SAME_SHAPE"),
    "apply_slide_rule": (_op_apply_slide_rule, "SAME_SHAPE"),
    "apply_cell_rule": (_op_apply_cell_rule, "SAME_SHAPE"),
    "apply_color_map": (_op_apply_color_map, "SAME_SHAPE"),
    "color_by_obj_size": (_op_color_by_obj_size, "SAME_SHAPE"),
    "split_truth_table": (_op_split_truth_table, "SHRINK"),
    "complete_sym_auto": (_op_complete_sym_auto, "SAME_SHAPE"),
    "repair_periodic": (_op_repair_periodic, "SAME_SHAPE"),
    "fill_enclosed": (lambda g, c: _op_fill_enclosed(g, c, "flat"), "SAME_SHAPE"),
    "fill_enclosed_rect": (lambda g, c: _op_fill_enclosed(g, c, "rect"), "SAME_SHAPE"),
    "fill_enclosed_border": (lambda g, c: _op_fill_enclosed(g, c, "border"), "SAME_SHAPE"),
    "outline_4": (lambda g, c: _op_outline(g, c, False), "SAME_SHAPE"),
    "outline_8": (lambda g, c: _op_outline(g, c, True), "SAME_SHAPE"),
    "interior_only": (_op_interior_only, "SAME_SHAPE"),
    "gravity_trail_down": (lambda g, c: _op_gravity_trail(g, "down"), "SAME_SHAPE"),
    "gravity_trail_up": (lambda g, c: _op_gravity_trail(g, "up"), "SAME_SHAPE"),
    "gravity_trail_left": (lambda g, c: _op_gravity_trail(g, "left"), "SAME_SHAPE"),
    "gravity_trail_right": (lambda g, c: _op_gravity_trail(g, "right"), "SAME_SHAPE"),
    "extend_cross_hv": (lambda g, c: _op_extend_cross(g, c, "hv"), "SAME_SHAPE"),
    "ray_to_obstacle": (lambda g, c: _op_ray_to_obstacle(g, c, False), "SAME_SHAPE"),
    "ray_to_obstacle_vh": (lambda g, c: _op_ray_to_obstacle(g, c, True), "SAME_SHAPE"),
    "axis_reflect": (_op_axis_reflect, "SAME_SHAPE"),
    "stamp_template": (_op_stamp_template, "SAME_SHAPE"),
    "complete_sym_h": (lambda g, c: _op_complete_sym(g, c, "h"), "SAME_SHAPE"),
    "complete_sym_v": (lambda g, c: _op_complete_sym(g, c, "v"), "SAME_SHAPE"),
    "complete_sym_4way": (lambda g, c: _op_complete_sym(g, c, "4way"), "SAME_SHAPE"),
    "complete_sym_180": (lambda g, c: _op_complete_sym(g, c, "180"), "SAME_SHAPE"),
    "complete_sym_diag": (lambda g, c: _op_complete_sym(g, c, "diag"), "SAME_SHAPE"),
    "connect_hv": (_op_connect_hv, "SAME_SHAPE"),
    "connect_diag": (_op_connect_diag, "SAME_SHAPE"),
    "rot90": (lambda g, c: np.rot90(g, 1).copy(), "SAME_OR_MIXED"),
    "rot180": (lambda g, c: np.rot90(g, 2).copy(), "SAME_SHAPE"),
    "rot270": (lambda g, c: np.rot90(g, 3).copy(), "SAME_OR_MIXED"),
    "flip_h": (lambda g, c: np.fliplr(g).copy(), "SAME_SHAPE"),
    "flip_v": (lambda g, c: np.flipud(g).copy(), "SAME_SHAPE"),
    "transpose": (lambda g, c: g.T.copy(), "SAME_OR_MIXED"),
    "gravity_down": (lambda g, c: _op_gravity(g, "down"), "SAME_SHAPE"),
    "gravity_up": (lambda g, c: _op_gravity(g, "up"), "SAME_SHAPE"),
    "gravity_left": (lambda g, c: _op_gravity(g, "left"), "SAME_SHAPE"),
    "gravity_right": (lambda g, c: _op_gravity(g, "right"), "SAME_SHAPE"),
    "rigid_grav_down": (lambda g, c: _op_rigid_gravity(g, "down"), "SAME_SHAPE"),
    "rigid_grav_up": (lambda g, c: _op_rigid_gravity(g, "up"), "SAME_SHAPE"),
    "rigid_grav_left": (lambda g, c: _op_rigid_gravity(g, "left"), "SAME_SHAPE"),
    "rigid_grav_right": (lambda g, c: _op_rigid_gravity(g, "right"), "SAME_SHAPE"),
    "crop_nonzero": (_op_crop_nz, "SHRINK"),
    "compress_empty": (_op_compress_empty, "SHRINK"),
    "crop_least_freq": (_op_crop_least, "SHRINK"),
    "crop_frame_interior": (_op_crop_frame_interior, "SHRINK"),
    "crop_largest_obj": (lambda g, c: _op_crop_obj(g, c, "largest"), "SHRINK"),
    "crop_smallest_obj": (lambda g, c: _op_crop_obj(g, c, "smallest"), "SHRINK"),
    "crop_most_colors_obj": (lambda g, c: _op_crop_obj(g, c, "most_colors"), "SHRINK"),
    "color_rank_bar_h": (lambda g, c: _op_color_rank_bar(g, c, "h"), "SHRINK"),
    "color_rank_bar_v": (lambda g, c: _op_color_rank_bar(g, c, "v"), "SHRINK"),
    "blocks_unique": (lambda g, c: _op_blocks_regular(g, c, "unique"), "SHRINK"),
    "blocks_or": (lambda g, c: _op_blocks_regular(g, c, "or"), "SHRINK"),
    "blocks_and": (lambda g, c: _op_blocks_regular(g, c, "and"), "SHRINK"),
    "blocks_xor": (lambda g, c: _op_blocks_regular(g, c, "xor"), "SHRINK"),
    "blocks_overlay": (lambda g, c: _op_blocks_regular(g, c, "overlay"), "SHRINK"),
    "blocks_most_nz": (lambda g, c: _op_blocks_regular(g, c, "most_nz"), "SHRINK"),
    "downsample_majority": (lambda g, c: _op_downsample_k(g, c, "majority"), "SHRINK"),
    "downsample_dom": (lambda g, c: _op_downsample_k(g, c, "dom"), "SHRINK"),
    "downsample_any": (lambda g, c: _op_downsample_k(g, c, "any"), "SHRINK"),
    "downsample_all": (lambda g, c: _op_downsample_k(g, c, "all"), "SHRINK"),
    "downsample_sample00": (lambda g, c: _op_downsample_k(g, c, "sample_00"), "SHRINK"),
    "split_v_and": (lambda g, c: _split_comb(g, c, 0, "and"), "SHRINK"),
    "split_v_or": (lambda g, c: _split_comb(g, c, 0, "or"), "SHRINK"),
    "split_v_xor": (lambda g, c: _split_comb(g, c, 0, "xor"), "SHRINK"),
    "split_h_and": (lambda g, c: _split_comb(g, c, 1, "and"), "SHRINK"),
    "split_h_or": (lambda g, c: _split_comb(g, c, 1, "or"), "SHRINK"),
    "split_h_xor": (lambda g, c: _split_comb(g, c, 1, "xor"), "SHRINK"),
    "grid_cells_unique": (lambda g, c: _grid_cells_op(g, c, "unique"), "SHRINK"),
    "grid_cells_or": (lambda g, c: _grid_cells_op(g, c, "or"), "SHRINK"),
    "grid_cells_and": (lambda g, c: _grid_cells_op(g, c, "and"), "SHRINK"),
    "grid_cells_xor": (lambda g, c: _grid_cells_op(g, c, "xor"), "SHRINK"),
    "grid_cells_overlay": (lambda g, c: _grid_cells_op(g, c, "overlay"), "SHRINK"),
    "grid_cells_most_nz": (lambda g, c: _grid_cells_op(g, c, "most_nz"), "SHRINK"),
    "grid_cells_least_nz": (lambda g, c: _grid_cells_op(g, c, "least_nz"), "SHRINK"),
    "upscale_k": (_op_upscale_k, "GROW_INT"),
    "add_border_1px": (_op_add_border_1px, "GROW_OTHER"),
    "self_tile": (lambda g, c: _op_self_tile(g, c, "normal"), "GROW_SELF"),
    "self_tile_recolor": (lambda g, c: _op_self_tile(g, c, "recolor"), "GROW_SELF"),
    "tile_2x2": (lambda g, c: np.tile(g, (2, 2)) if g.shape[0] * 2 <= MAX_GRID and g.shape[1] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
    "tile_mirror_2x2": (_op_tile_mirror_2x2, "GROW_INT"),
    "tile_rot_2x2": (_op_tile_rot_2x2, "GROW_INT"),
    "mirror_concat_h": (lambda g, c: np.hstack([g, np.fliplr(g)]) if g.shape[1] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
    "mirror_concat_v": (lambda g, c: np.vstack([g, np.flipud(g)]) if g.shape[0] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
}


# ==============================================================================
# 4. ALGEBRA COMPOSICIONAL 4 ESTAGIOS + EXECUCAO
# ==============================================================================
def segmentar(g: np.ndarray, seg_nome: str, bg: int) -> list[dict]:
    if seg_nome == "cc4_cor": return _extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if seg_nome == "cc8_cor": return _extrair_cc(g, eight_way=True, por_cor=True, bg=bg)
    if seg_nome == "cc4_qualquer": return _extrair_cc(g, eight_way=False, por_cor=False, bg=bg)
    if seg_nome == "pixels_isolados":
        h, w = g.shape
        return [{"color": int(g[r, c]), "size": 1, "pixels": [(r, c, int(g[r, c]))], "bbox": (r, c, r, c), "n_colors": 1} for r in range(h) for c in range(w) if g[r, c] != bg]
    if seg_nome == "celulas_grade":
        cells, _ = _extrair_celulas_grade(g, bg=bg); return cells
    return []


def selecionar(objs: list[dict], sel_nome: str, g: np.ndarray, bg: int) -> list[dict]:
    if not objs: return []
    if sel_nome == "todos": return objs
    if sel_nome == "maior": mx = max(o["size"] for o in objs); return [o for o in objs if o["size"] == mx]
    if sel_nome == "menor": mn = min(o["size"] for o in objs); return [o for o in objs if o["size"] == mn]
    if sel_nome == "cor_dom": cd = _dom_color(g, bg=bg); return [o for o in objs if o["color"] == cd]
    if sel_nome == "cor_rara":
        counts = Counter(int(x) for x in g.flatten() if x != bg)
        cr = counts.most_common()[-1][0] if counts else bg
        return [o for o in objs if o["color"] == cr]
    if sel_nome == "com_furos": return [o for o in objs if _contar_furos_obj(g, o) > 0]
    if sel_nome == "singletons": return [o for o in objs if o["size"] == 1]
    if sel_nome == "nao_singletons": return [o for o in objs if o["size"] >= 2]
    return []


def aplicar_acao(g: np.ndarray, sel_objs: list[dict], act_nome: str, ctx: dict, bg: int) -> np.ndarray:
    out = g.copy(); fc = ctx.get("fill_color", 1)
    if act_nome == "recolorir_fill":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = fc
    elif act_nome == "apagar":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = bg
    elif act_nome == "preencher_furos":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]; bh, bw = r1 - r0 + 1, c1 - c0 + 1
            if bh >= 3 and bw >= 3:
                sub = (g[r0:r1 + 1, c0:c1 + 1] == bg); vis = np.zeros((bh, bw), dtype=bool); q = deque()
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
                        if 0 <= nr < bh and 0 <= nc < bw and not vis[nr, nc] and sub[nr, nc]: vis[nr, nc] = True; q.append((nr, nc))
                out[r0:r1 + 1, c0:c1 + 1][sub & (~vis)] = fc
    elif act_nome == "preencher_bbox":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]; sub = out[r0:r1 + 1, c0:c1 + 1]; sub[sub == bg] = fc
    elif act_nome.startswith("sym_bbox_"):
        mode = act_nome.replace("sym_bbox_", "")
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]; sub_m = np.zeros((r1 - r0 + 1, c1 - c0 + 1), dtype=bool)
            for r, c, _ in o["pixels"]: sub_m[r - r0, c - c0] = True
            trans = []
            if mode in ("h", "4way"): trans.append(np.fliplr(sub_m))
            if mode in ("v", "4way"): trans.append(np.flipud(sub_m))
            if mode in ("4way", "180"): trans.append(np.rot90(sub_m, 2))
            if mode == "rot90" and sub_m.shape[0] == sub_m.shape[1]:
                trans.extend([np.rot90(sub_m, 1), np.rot90(sub_m, 2), np.rot90(sub_m, 3)])
            fill = np.zeros_like(sub_m)
            for t in trans: fill |= (t & (~sub_m))
            sub_out = out[r0:r1 + 1, c0:c1 + 1]; fill &= (sub_out == bg); sub_out[fill] = o["color"]
    elif act_nome.startswith("gravidade_"):
        return _op_gravity(out, act_nome.replace("gravidade_", ""))
    elif act_nome == "conectar_hv":
        for o in sel_objs:
            pts = [(r, c) for r, c, _ in o["pixels"]]
            for r in set(p[0] for p in pts):
                cs = sorted([c for pr, c in pts if pr == r])
                if len(cs) >= 2:
                    for cm in range(cs[0] + 1, cs[-1]):
                        if out[r, cm] == bg: out[r, cm] = o["color"]
            for c in set(p[1] for p in pts):
                rs = sorted([r for r, pc in pts if pc == c])
                if len(rs) >= 2:
                    for rm in range(rs[0] + 1, rs[-1]):
                        if out[rm, c] == bg: out[rm, c] = o["color"]
    elif act_nome == "conectar_diag":
        for o in sel_objs:
            pts = [(r, c) for r, c, _ in o["pixels"]]
            for i in range(len(pts)):
                r1, c1 = pts[i]
                for j in range(i + 1, len(pts)):
                    r2, c2 = pts[j]; dr, dc = r2 - r1, c2 - c1
                    if dr != 0 and abs(dr) == abs(dc):
                        sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                        for step in range(1, abs(dr)):
                            rr, cc = r1 + sr * step, c1 + sc * step
                            if out[rr, cc] == bg: out[rr, cc] = o["color"]
    return out


def aplicar_canvas(g_mutado: np.ndarray, sel_objs: list[dict], can_nome: str, bg: int) -> np.ndarray:
    if can_nome == "no_lugar": return g_mutado.copy()
    if can_nome == "recortar_bbox":
        if not sel_objs: return g_mutado.copy()
        r0 = min(o["bbox"][0] for o in sel_objs); c0 = min(o["bbox"][1] for o in sel_objs)
        r1 = max(o["bbox"][2] for o in sel_objs); c1 = max(o["bbox"][3] for o in sel_objs)
        return g_mutado[r0:r1 + 1, c0:c1 + 1].copy()
    if can_nome == "apenas_selecionados":
        mask = np.zeros(g_mutado.shape, dtype=bool)
        for o in sel_objs:
            for r, c, _ in o["pixels"]: mask[r, c] = True
        out = np.full_like(g_mutado, bg); out[mask] = g_mutado[mask]; return out
    if can_nome == "resumo_celulas":
        celulas = [o for o in sel_objs if "cell_coord" in o]
        if not celulas: return g_mutado.copy()
        R, C = celulas[0]["grid_shape"]; out = np.full((R, C), bg, dtype=g_mutado.dtype)
        for o in celulas: ri, ci = o["cell_coord"]; out[ri, ci] = o["color"]
        return out
    return g_mutado.copy()


def executar_prog(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    if isinstance(prog, str): return GLOBAL_OPS[prog][0](g_in, ctx)
    if isinstance(prog, tuple) and len(prog) >= 3 and prog[0] == "SEQ":
        cur = g_in
        for step in prog[1:]: cur = executar_prog(step, cur, ctx)
        return cur
    seg_nome, sel_nome, act_nome, can_nome = prog
    bg = _detect_bg(g_in); objs = segmentar(g_in, seg_nome, bg); sel = selecionar(objs, sel_nome, g_in, bg)
    return aplicar_canvas(aplicar_acao(g_in, sel, act_nome, ctx, bg), sel, can_nome, bg)


def formatar_prog(prog) -> str:
    if isinstance(prog, str): return f"G[{prog}]"
    if isinstance(prog, tuple) and len(prog) >= 3 and prog[0] == "SEQ":
        return "SEQ[" + "->".join(formatar_prog(s) for s in prog[1:]) + "]"
    return f"P[{'+'.join(prog)}]"


SEGMENTADORES = ["cc4_cor", "cc8_cor", "cc4_qualquer", "pixels_isolados", "celulas_grade"]
SELETORES = ["nao_singletons", "todos", "maior", "menor", "cor_dom", "cor_rara", "com_furos", "singletons"]
ACOES = [
    "recolorir_fill", "apagar", "preencher_furos", "preencher_bbox",
    "sym_bbox_h", "sym_bbox_v", "sym_bbox_4way", "sym_bbox_rot90",
    "gravidade_down", "gravidade_up", "gravidade_left", "gravidade_right",
    "conectar_hv", "conectar_diag", "noop"
]
CANVAS = ["no_lugar", "recortar_bbox", "apenas_selecionados", "resumo_celulas"]
ESTAGIOS = [SEGMENTADORES, SELETORES, ACOES, CANVAS]
OFFSETS = [0, len(SEGMENTADORES), len(SEGMENTADORES) + len(SELETORES), len(SEGMENTADORES) + len(SELETORES) + len(ACOES)]
N_VARS_QUBO = sum(len(x) for x in ESTAGIOS)


# ==============================================================================
# 5. RESOLVEDOR v9 (BEAM DIVERSO + DEPTH 2/3 COM RESERVA)
# ==============================================================================
def _hash_grids(grids: list[np.ndarray]) -> bytes:
    h = hashlib.blake2b(digest_size=12)
    for g in grids:
        h.update(f"{g.shape}".encode()); h.update(np.ascontiguousarray(g).tobytes())
    return h.digest()


def _avaliar_preds(preds: list[np.ndarray], pares_io: list[tuple[np.ndarray, np.ndarray]]) -> tuple[bool, float]:
    exact, soma_fit, all_noop = 0, 0.0, True
    for pred, (gi, go) in zip(preds, pares_io):
        if not np.array_equal(pred, gi): all_noop = False
        if pred.shape == go.shape:
            if np.array_equal(pred, go): exact += 1; soma_fit += 1.0
            else:
                changed = (gi != go) if gi.shape == go.shape else np.ones(go.shape, dtype=bool)
                unchanged = ~changed
                acc_chg = float(np.mean(pred[changed] == go[changed])) if np.any(changed) else 1.0
                acc_unc = float(np.mean(pred[unchanged] == go[unchanged])) if np.any(unchanged) else 1.0
                soma_fit += 0.70 * acc_chg + 0.30 * acc_unc
        else:
            rh = min(pred.shape[0], go.shape[0]) / max(1, max(pred.shape[0], go.shape[0]))
            rw = min(pred.shape[1], go.shape[1]) / max(1, max(pred.shape[1], go.shape[1]))
            soma_fit += 0.12 * (rh * rw)
    if all_noop and any(not np.array_equal(gi, go) for gi, go in pares_io): return False, 0.01
    return exact == len(pares_io), soma_fit / max(1, len(pares_io))


def avaliar_prog(prog, pares_io: list[tuple[np.ndarray, np.ndarray]], ctx: dict) -> tuple[bool, float]:
    preds = []
    for gi, _ in pares_io:
        try: preds.append(executar_prog(prog, gi, ctx))
        except Exception: return False, 0.0
    return _avaliar_preds(preds, pares_io)


def ops_globais_para_regime(regime: str) -> list[str]:
    permitidas = []
    for nm, (_, reg_op) in GLOBAL_OPS.items():
        if regime == "SAME_SHAPE" and reg_op in ("SAME_SHAPE", "SAME_OR_MIXED"): permitidas.append(nm)
        elif regime == "SHRINK" and reg_op in ("SHRINK", "SAME_OR_MIXED"): permitidas.append(nm)
        elif regime in ("GROW_INT", "GROW_SELF") and reg_op in ("GROW_INT", "GROW_SELF"): permitidas.append(nm)
        elif regime == "GROW_OTHER" and reg_op == "GROW_OTHER": permitidas.append(nm)
        elif regime == "MIXED": permitidas.append(nm)
    return permitidas


def decodificar_sample(sample: dict, regime: str, sig: str) -> tuple:
    escolhidos = []
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]; cand = [nomes[k] for k in range(len(nomes)) if sample.get(off + k, 0) == 1]
        val = cand[0] if cand else nomes[0]
        if s_idx == 3:
            if regime == "SAME_SHAPE" and val in ("recortar_bbox", "resumo_celulas"): val = "no_lugar"
            elif regime == "SHRINK" and val == "no_lugar": val = "resumo_celulas" if ("div_h" in sig or "div_v" in sig) else "recortar_bbox"
        escolhidos.append(val)
    return tuple(escolhidos)


def _score_bandit_tokens(bandit_tok: dict, sig_toks: set[str], op_name: str) -> float:
    if not bandit_tok: return 0.0
    sc, cnt = 0.0, 0
    for tk in sig_toks:
        st = bandit_tok.get(tk, {}).get(op_name)
        if st: sc += (st["w"] + 0.1) / (st["t"] + 2.0); cnt += 1
    return sc / max(1, cnt)


def montar_qubo_algebra(qrag, bandit_tok: dict, pairs: dict, sig: str, sig_toks: set[str], regime: str, is_erase: bool) -> tuple[dict, dict, dict]:
    hits = qrag.recall(sig, top_k=14, category_boosts={"arc_solved": 1.6, "arc_dream": 0.45}, exact_tokens=True)
    bonus_atomos, bonus_seq = {}, {}
    for h in hits:
        ress_raw = float(h.get("quantum_resonance", 0.0)); cat = h.get("category")
        if cat == "arc_solved" and ress_raw < 70.0: continue
        if cat == "arc_dream" and ress_raw < 75.0: continue
        peso = 1.0 if cat == "arc_solved" else 0.35
        ress = ((ress_raw / 100.0) ** 2) * peso
        txt = str(h.get("content", ""))
        for _, valor in re.findall(r"\|\|(SEG|SEL|ACT|CAN|GLOB|SEQ1|SEQ2|SEQ3)=([^|]+)\|\|", txt):
            bonus_atomos[valor] = bonus_atomos.get(valor, 0.0) + ress
        for _, chain in re.findall(r"\|\|(CHAIN)=([^|]+)\|\|", txt):
            bonus_seq[chain] = bonus_seq.get(chain, 0.0) + ress

    Q = {}
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        for k, nm in enumerate(nomes):
            var = off + k; bt = _score_bandit_tokens(bandit_tok, sig_toks, nm)
            e = -2.0 - 2.0 * min(1.5, bonus_atomos.get(nm, 0.0)) - 2.0 * bt
            if regime == "SAME_SHAPE" and nm in ("recortar_bbox", "resumo_celulas"): e += 25.0
            if regime == "SHRINK" and nm == "no_lugar": e += 25.0
            if is_erase and nm == "apenas_selecionados": e -= 2.5
            if ("div_h" in sig or "div_v" in sig) and nm == "celulas_grade": e -= 2.5
            Q[(var, var)] = round(e, 4)

    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        for i in range(len(nomes)):
            for j in range(i + 1, len(nomes)): Q[(off + i, off + j)] = 35.0

    for s_a in range(len(ESTAGIOS)):
        for s_b in range(s_a + 1, len(ESTAGIOS)):
            off_a, off_b = OFFSETS[s_a], OFFSETS[s_b]
            for i, na in enumerate(ESTAGIOS[s_a]):
                for j, nb in enumerate(ESTAGIOS[s_b]):
                    st_p = pairs.get(f"{na}->{nb}", {"score": 0.0, "tries": 0})
                    afin = (st_p["score"] + 0.1) / (st_p["tries"] + 1.0)
                    if afin > 0.15: Q[(off_a + i, off_b + j)] = round(-3.0 * afin, 4)
    return Q, bonus_atomos, bonus_seq


def resolver_tarefa(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 320) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto(pares); regime = ctx["regime"]
    sig = assinatura_task(pares, ctx); sig_toks = set(sig.split())
    in_hash = _hash_grids([gi for gi, _ in pares])

    candidatos_validos, ev_p1, evals, testados = [], None, 0, set()
    estados_unicos = {}

    def _parar():
        if len(candidatos_validos) >= 2 or evals >= max_evals: return True
        if len(candidatos_validos) == 1:
            if permitir_aprender: return True
            if ev_p1 is not None and (evals - ev_p1) >= 6: return True
        return False

    def _registrar_preds(prog, preds):
        nonlocal evals, ev_p1
        if prog in testados or _parar(): return False, 0.0, None
        evals += 1; testados.add(prog)
        ok, fit = _avaliar_preds(preds, pares)
        if fit > 0.02:
            sh = _hash_grids(preds)
            if sh != in_hash:
                ant = estados_unicos.get(sh)
                if ant is None or fit > ant[0]: estados_unicos[sh] = (fit, prog, preds)
        if ok:
            candidatos_validos.append(prog)
            if ev_p1 is None: ev_p1 = evals
        return ok, fit, preds

    def _registrar_se_ok(prog):
        if prog in testados or _parar(): return False, 0.0, None
        preds = []
        for gi, _ in pares:
            try: preds.append(executar_prog(prog, gi, ctx))
            except Exception: return False, 0.0, None
        return _registrar_preds(prog, preds)

    # 0. Verificadores & Regras Induzidas Deterministicas (Ev=1)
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

    Q, bonus_atomos, bonus_seq = montar_qubo_algebra(qrag, mem["bandit_tok"], mem["pairs"], sig, sig_toks, regime, ctx["is_erase"])

    # 1. Globais rapidas
    if not _parar():
        glob_ops = ops_globais_para_regime(regime)
        def _score_glob(nm):
            prior = 0.0
            if nm == "upscale_k" and ctx["scale_factor"] != (1, 1): prior += 12.0
            if (nm.startswith("downsample") or nm.startswith("blocks_")) and ctx["down_factor"] != (1, 1): prior += 10.0
            if nm == "add_border_1px": prior += 10.0
            if ctx["px_eq"] and nm in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "gravity_down", "gravity_up", "gravity_left", "gravity_right"):
                prior += 4.0
            if ("div_h" in sig or "div_v" in sig) and (nm.startswith("split_") or nm.startswith("grid_cells_")):
                prior += 3.0
            bt = _score_bandit_tokens(mem["bandit_tok"], sig_toks, nm)
            qr = min(1.5, bonus_atomos.get(nm, 0.0))
            return prior + qr * 1.5 + bt * 2.0
        glob_ops.sort(key=_score_glob, reverse=True)
        for gnm in glob_ops:
            if _parar(): break
            if gnm in ("apply_color_map", "color_by_obj_size", "apply_cell_rule", "split_truth_table", "apply_shrink_obj_rule", "apply_shift_rule", "apply_slide_rule", "complete_sym_auto", "repair_periodic") or gnm.startswith("apply_obj_rule"): continue
            if (gnm.startswith("downsample_") or gnm.startswith("blocks_")) and ctx["down_factor"] == (1, 1): continue
            if gnm == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
            if gnm.startswith("color_rank_bar") and not all(go.shape[0] == 1 or go.shape[1] == 1 for _, go in pares): continue
            _registrar_se_ok(gnm)

    # 2. Macros Compostas
    if not _parar():
        macros_cand = []
        for m in mem.get("macros", []):
            if m.get("regime") != regime or isinstance(m["prog"], str): continue
            mt = set(m.get("sig", "").split())
            jacc = len(sig_toks & mt) / max(1, len(sig_toks | mt))
            if jacc >= 0.70: macros_cand.append((jacc, m["prog"]))
        macros_cand.sort(key=lambda x: x[0], reverse=True)
        for _, mprog in macros_cand[:6]:
            if _parar(): break
            _registrar_se_ok(mprog)

    # 3. QUBO Tabu (2x10)
    if not _parar() and regime in ("SAME_SHAPE", "SHRINK", "MIXED"):
        for _ in range(2):
            if _parar(): break
            res_qb = brain.otimizar_combinatorio(Q, n_vars=N_VARS_QUBO, adaptive=True, top_k=10)
            for cand in res_qb.get("candidates", [res_qb]):
                if _parar(): break
                pipe = decodificar_sample(cand["sample"], regime, sig)
                ok, fit, _ = _registrar_se_ok(pipe)
                if not ok:
                    for s_idx, atom in enumerate(pipe):
                        if atom in ESTAGIOS[s_idx]:
                            v = OFFSETS[s_idx] + ESTAGIOS[s_idx].index(atom)
                            Q[(v, v)] = Q.get((v, v), 0.0) + (0.45 if fit < 0.7 else 0.10)
                    brain.pulse(fit > 0.75, severity=0.2 if fit > 0.75 else 0.35)

    # 4. Beam Multi-Segmentador Intercalado (inclui pixels_isolados e cor_rara/cor_dom, teto 54)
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
                        if _parar() or evals_beam >= 54: break
                        prev_ev = evals
                        _registrar_se_ok((seg_n, sel_n, act_n, can_n))
                        evals_beam += (evals - prev_ev)
                    if _parar() or evals_beam >= 54: break
                if _parar() or evals_beam >= 54: break
            if _parar() or evals_beam >= 54: break

    # 5. SINTESE MULTI-PASSO COM DIVERSIDADE + RESERVA DE 60 EVALS PARA DEPTH 3
    if not _parar() and estados_unicos:
        seq_scores = mem.get("seq_pairs", {}).get(regime, {})
        def _rank_trans(p1, op2, f_parent):
            k = f"{p1}->{op2}"
            return f_parent + seq_scores.get(k, 0.0) * 2.5 + bonus_seq.get(k, 0.0) * 2.0 + min(1.0, bonus_atomos.get(str(op2), 0.0)) * 0.6

        if regime == "SAME_SHAPE":
            step2_pool = ["apply_color_map", "apply_obj_rule_0", "apply_cell_rule", "complete_sym_auto", "repair_periodic", "fill_enclosed", "fill_enclosed_border", "complete_sym_h", "complete_sym_v", "gravity_down", "gravity_up", "gravity_left", "gravity_right", "rigid_grav_down", "connect_hv", "connect_diag", "outline_4", "outline_8", "interior_only", "rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose"]
        elif regime == "SHRINK":
            step2_pool = ["rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "apply_color_map", "fill_enclosed", "gravity_down", "gravity_up", "crop_nonzero", "compress_empty", "crop_least_freq", "crop_largest_obj", "split_h_and", "split_v_xor", "grid_cells_overlay", "grid_cells_unique", "complete_sym_h", "complete_sym_v"]
        else:
            step2_pool = ["tile_2x2", "tile_mirror_2x2", "tile_rot_2x2", "upscale_k", "add_border_1px", "self_tile", "self_tile_recolor", "mirror_concat_h", "mirror_concat_v", "apply_color_map", "rot90", "rot180", "flip_h", "flip_v"]

        ordenados = sorted(estados_unicos.values(), key=lambda x: x[0], reverse=True)
        cands_d1 = ordenados[:9]
        # Injeta diversidade estrutural (rot/flip/gravity/erase) se ficaram fora do top-9
        progs_d1 = {x[1] for x in cands_d1}
        for item in ordenados[9:]:
            if len(cands_d1) >= 13: break
            if item[1] in ("rot90", "flip_h", "flip_v", "gravity_down", "apply_color_map") or (isinstance(item[1], tuple) and len(item[1]) == 4 and item[1][2] in ("apagar", "preencher_bbox")):
                if item[1] not in progs_d1:
                    cands_d1.append(item); progs_d1.add(item[1])
        if regime != "SAME_SHAPE":
            for pre_g in ("rot180", "rot90", "flip_h", "flip_v", "transpose", "apply_color_map"):
                if pre_g not in progs_d1:
                    if pre_g == "apply_color_map" and not ctx["color_map"]: continue
                    try:
                        pr = [executar_prog(pre_g, gi, ctx) for gi, _ in pares]
                        cands_d1.append((0.25, pre_g, pr)); progs_d1.add(pre_g)
                    except Exception:
                        pass

        fila_d2 = []
        for f1, p1, preds1 in cands_d1:
            for op2 in step2_pool:
                if p1 == op2: continue
                if op2 == "apply_color_map" and not ctx["color_map"]: continue
                if op2 == "apply_obj_rule_0" and not ctx["obj_rules"]: continue
                if op2 == "apply_cell_rule" and not ctx["cell_rule"]: continue
                if op2 == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
                fila_d2.append((_rank_trans(p1, op2, f1), f1, p1, preds1, op2))
        fila_d2.sort(key=lambda x: x[0], reverse=True)

        estados_d2_melhorados = []
        teto_d2 = max(evals + 20, max_evals - 60)
        for _, f1, p1, preds1, op2 in fila_d2:
            if _parar() or evals >= teto_d2: break
            prog2 = ("SEQ", p1, op2) if not (isinstance(p1, tuple) and p1[0] == "SEQ") else ("SEQ",) + p1[1:] + (op2,)
            if prog2 in testados: continue
            preds2, ok_exec = [], True
            for g1 in preds1:
                try: preds2.append(executar_prog(op2, g1, ctx))
                except Exception: ok_exec = False; break
            if not ok_exec: continue
            ok2, f2, _ = _registrar_preds(prog2, preds2)
            if ok2: break
            if f2 > f1 + 0.02 and _hash_grids(preds2) != _hash_grids(preds1):
                estados_d2_melhorados.append((f2, prog2, preds2, op2))

        if not _parar() and estados_d2_melhorados:
            estados_d2_melhorados.sort(key=lambda x: x[0], reverse=True)
            for f2, prog2, preds2, last_op in estados_d2_melhorados[:5]:
                cands_op3 = sorted(step2_pool, key=lambda op3: _rank_trans(last_op, op3, f2), reverse=True)
                for op3 in cands_op3[:12]:
                    if op3 == last_op or _parar(): break
                    if op3 == "apply_color_map" and not ctx["color_map"]: continue
                    if op3 == "apply_obj_rule_0" and not ctx["obj_rules"]: continue
                    if op3 == "apply_cell_rule" and not ctx["cell_rule"]: continue
                    if op3 == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
                    prog3 = ("SEQ",) + prog2[1:] + (op3,)
                    if prog3 in testados: continue
                    preds3, ok_exec = [], True
                    for g2 in preds2:
                        try: preds3.append(executar_prog(op3, g2, ctx))
                        except Exception: ok_exec = False; break
                    if ok_exec: _registrar_preds(prog3, preds3)

    palpites = candidatos_validos[:2]

    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                ok_sub, _ = avaliar_prog(prog_ok, sub_pares, ctx)
                if not ok_sub: passou_loo = False; break

        if passou_loo:
            qrag.deactivate_prefix(f"arc_{tid}")
            if isinstance(prog_ok, str):
                tags = f"||GLOB={prog_ok}||"; atoms = [prog_ok]
            elif isinstance(prog_ok, tuple) and len(prog_ok) == 4:
                tags = f"||SEG={prog_ok[0]}|| ||SEL={prog_ok[1]}|| ||ACT={prog_ok[2]}|| ||CAN={prog_ok[3]}||"; atoms = list(prog_ok)
            else:
                steps = prog_ok[1:]
                tag_parts = [f"||SEQ{i+1}={s}||" for i, s in enumerate(steps) if isinstance(s, str)]
                chains = [f"||CHAIN={steps[i]}->{steps[i+1]}||" for i in range(len(steps) - 1)]
                tags = " ".join(tag_parts + chains); atoms = [s for s in steps if isinstance(s, str)]
                sp = mem.setdefault("seq_pairs", {}).setdefault(regime, {})
                for i in range(len(steps) - 1):
                    ck = f"{steps[i]}->{steps[i+1]}"; sp[ck] = sp.get(ck, 0.0) + 1.0
            qrag.remember(f"arc_{tid}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)
            for atom in atoms:
                for tk in sig_toks:
                    b = mem["bandit_tok"].setdefault(tk, {}).setdefault(atom, {"w": 0.0, "t": 0})
                    b["w"] += 1.0; b["t"] += 1
            if not any(m["prog"] == prog_ok for m in mem["macros"]):
                mem["macros"].append({"prog": prog_ok, "sig": sig, "regime": regime})

    return {"palpites": palpites, "evals": ev_p1 if ev_p1 is not None else evals, "ctx": ctx}


# ==============================================================================
# 6. DREAMING MULTI-PASSO & SUITE
# ==============================================================================
def dreaming_soberano(qrag, mem: dict, n_sonhos: int = 100) -> int:
    qrag.deactivate_prefix("dream_")
    rng = random.Random(2026 + mem.get("passadas", 0))
    itens, cnt = [], 0
    ops_seq_d = ["fill_enclosed", "outline_4", "gravity_down", "gravity_up", "connect_hv", "rot90", "flip_h", "flip_v"]
    for idx in range(n_sonhos):
        h, w = rng.randint(6, 11), rng.randint(6, 11)
        g_in = np.zeros((h, w), dtype=np.int32)
        for _ in range(rng.randint(2, 4)):
            r0, c0 = rng.randint(0, h - 3), rng.randint(0, w - 3)
            g_in[r0:r0 + rng.randint(1, 3), c0:c0 + rng.randint(1, 3)] = rng.randint(1, 5)
        ctx_d = {"bg": 0, "fill_color": rng.randint(1, 5), "out_dom": rng.randint(1, 5), "color_map": {}, "size_palette": [], "obj_rules": [], "shrink_obj_rule": None, "shift_rule": None, "slide_rule": None, "cell_rule": None, "split_tt": None, "occluder_color": None, "scale_factor": (1, 1), "down_factor": (1, 1), "regime": "SAME_SHAPE", "px_eq": False, "is_erase": False}
        if idx % 2 == 0:
            prog = (rng.choice(SEGMENTADORES), rng.choice(SELETORES), rng.choice(ACOES[:-1]), "no_lugar")
            tags = f"||SEG={prog[0]}|| ||SEL={prog[1]}|| ||ACT={prog[2]}|| ||CAN={prog[3]}||"
        else:
            op1, op2 = rng.sample(ops_seq_d, 2); prog = ("SEQ", op1, op2)
            tags = f"||SEQ1={op1}|| ||SEQ2={op2}|| ||CHAIN={op1}->{op2}||"
        try: g_out = executar_prog(prog, g_in, ctx_d)
        except Exception: continue
        if np.array_equal(g_in, g_out) or g_out.size == 0: continue
        sig = assinatura_task([(g_in, g_out)], ctx_d)
        itens.append((f"dream_{mem['passadas']}_{idx}", f"{sig} {tags}", "arc_dream", 0.35))
        cnt += 1
    if itens: qrag.remember_batch(itens, auto_save=False, exact_tokens=True)
    return cnt


def executar_suite(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=320) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res, fp = {}, {}, 0
    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | MACROS={len(mem.get('macros', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites, ctx = res["palpites"], res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog(prog, ti, ctx)
                        if not np.array_equal(pred, to): return False
                    except Exception: return False
                return True

            ok1 = _testa_palpite(palpites[0])
            ok2 = ok1 or (len(palpites) > 1 and _testa_palpite(palpites[1]))
            if ok1: p1_res[tid] = (res["evals"], ms, formatar_prog(palpites[0]))
            if ok2:
                prog_win = palpites[0] if ok1 else palpites[1]
                p2_res[tid] = (res["evals"], ms, formatar_prog(prog_win))
                tag_p = "P@1" if ok1 else "P@2"
                print(f"[{idx:03d}/{len(tarefas)}] [ARC/{tid}] OK {tag_p} | {ms:5.1f} ms | Ev:{res['evals']:3d} | `{formatar_prog(prog_win)}`", flush=True)
            else:
                fp += 1

    if permitir_aprender: mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Pass@1: {len(p1_res)}/{len(tarefas)} ({len(p1_res)/len(tarefas)*100:5.1f}%) | Pass@2: {len(p2_res)}/{len(tarefas)} ({len(p2_res)/len(tarefas)*100:5.1f}%) | FP: {fp} | Tempo: {dur:.1f}s", flush=True)
    return {"p1": p1_res, "p2": p2_res, "sec": dur, "fp": fp}


def main():
    QRAG_Cls, Brain_Cls = carregar_motores_soberanos()
    print("=" * 98)
    print("MOTOR ARC-AGI-1 SOBERANO v9 (SHIFT + SLIDE FISICO + BLOCOS REGULARES + DEPTH 3)")
    print("=" * 98)
    tarefas_400 = carregar_tarefas(400)
    split_treino, split_cego = tarefas_400[:300], tarefas_400[300:400]
    brain = Brain_Cls()

    mem_fria = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "macros": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=320)

    mem_tr = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "macros": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=320)
    n_sonhos = dreaming_soberano(qrag_tr, mem_tr, n_sonhos=100)
    print(f"\n[DREAMING] +{n_sonhos} sinteses | Macros: {len(mem_tr['macros'])} | Q-RAG ativos: {int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    res_tr = executar_suite(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=320)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))

    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v9 — SPLIT CEGO (300..399)")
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
