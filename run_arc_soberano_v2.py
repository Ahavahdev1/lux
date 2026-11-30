# -*- coding: utf-8 -*-
"""
MOTOR ARC-AGI-1 SOBERANO v2 — 100% ZERO-LLM (UNIFICADO + COMPOSICIONAL + SHADOW RAM)
Treino Autonomo (0..299) -> Prova Cega em Teste Inedito (300..399) | Pass@1 & Pass@2
"""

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
# 0. SHADOW ENGINE AUTOMATICO EM RAM (ZERO TOQUE EM DISCO)
# ==============================================================================
def _subst_exato(src: str, antigo: str, novo: str, nome: str) -> str:
    cnt = src.count(antigo)
    if cnt != 1:
        raise RuntimeError(f"Ancora '{nome}' encontrada {cnt}x (esperado 1x)")
    return src.replace(antigo, novo, 1)


def _subst_bloco(src: str, inicio: str, fim: str, novo: str, nome: str) -> str:
    i0 = src.find(inicio)
    i1 = src.find(fim, i0 + len(inicio)) if i0 != -1 else -1
    if i0 == -1 or i1 == -1:
        raise RuntimeError(f"Bloco '{nome}' nao encontrado")
    return src[:i0] + novo + src[i1:]


def carregar_motores_soberanos():
    need_qrag = "exact_tokens" not in inspect.signature(QuantumFractalMemory1M.recall).parameters
    need_brain = "top_k" not in inspect.signature(QuantumBrain.otimizar_combinatorio).parameters

    QRAG_Cls, Brain_Cls = QuantumFractalMemory1M, QuantumBrain

    def _comp(mod_name: str, src: str):
        full_name = f"mea.{mod_name}"
        spec = importlib.util.spec_from_loader(full_name, loader=None)
        m = importlib.util.module_from_spec(spec)
        m.__package__ = "mea"
        m.__file__ = f"<{full_name}>"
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
        count = 0
        min_pos = 0
        min_val = np.float32(1e30)
        inv_n = np.float32(1e-3) / np.float32(max(1, n_docs))
        for i in range(n_docs):
            if active[i]:
                v = buf[i]
                if v >= min_needed:
                    sc = v * weights[i] + (np.float32(i) * inv_n)
                    if count < pool_k:
                        top_idx[count] = i
                        top_val[count] = sc
                        if sc < min_val:
                            min_val = sc
                            min_pos = count
                        count += 1
                    elif sc > min_val:
                        top_idx[min_pos] = i
                        top_val[min_pos] = sc
                        new_min = top_val[0]
                        new_pos = 0
                        for j in range(1, pool_k):
                            if top_val[j] < new_min:
                                new_min = top_val[j]
                                new_pos = j
                        min_val = new_min
                        min_pos = new_pos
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
        cache = cls._TOKEN_CACHE
        tokens = set(codigos)
        for w in palavras:
            if w in cache:
                tok = cache[w]
                if tok is not None:
                    tokens.add(tok)
            else:
                if w in cls._STOPWORDS_PT or (len(w) <= 2 and w not in cls._SIGLAS_CURTAS_VALIDAS):
                    tok = None
                else:
                    st_w = cls._stem_pt(w)
                    canon = cls._SINONIMOS_DOMINIO.get(w) or cls._SINONIMOS_DOMINIO.get(st_w) or w
                    tok = cls._stem_pt(canon)
                if len(cache) < 100_000:
                    cache[w] = tok
                if tok is not None:
                    tokens.add(tok)
        return tokens

""",
            "qrag_extrair_tokens",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        self._active = np.resize(self._active, new_cap)\n        self._cap = new_cap",
            """        old_cap = self._cap
        self._active = np.resize(self._active, new_cap)
        new_w = np.ones(new_cap, dtype=np.float32)
        new_w[:old_cap] = self._weights[:old_cap]
        self._weights = new_w
        self._cap = new_cap""",
            "qrag_capacidade_weights",
        )
        src_qrag = _subst_exato(
            src_qrag,
            "        _top64_numba(b, a, 4, np.float32(0.5))",
            "        _top64_numba(b, a, 4, np.float32(0.5))\n        _top_pool_numba(b, a, np.ones(4, dtype=np.float32), 4, np.float32(0.5), 256)",
            "qrag_warmup",
        )
        idx_rem = src_qrag.find("    def remember(self, key: str, content: Any")
        src_qrag = src_qrag[:idx_rem] + '''    def remember(
        self,
        key: str,
        content: Any,
        category: str = "general",
        raw_vector: Optional[Any] = None,
        auto_save: bool = True,
        weight: float = 1.0,
        exact_tokens: bool = False,
    ) -> str:
        return self.remember_batch(
            [(key, content, category, weight)],
            auto_save=auto_save,
            default_weight=weight,
            exact_tokens=exact_tokens,
        )[0]

    def remember_batch(
        self,
        itens: List[Tuple],
        auto_save: bool = True,
        default_weight: float = 1.0,
        exact_tokens: bool = False,
    ) -> List[str]:
        if not itens:
            return []
        n = len(itens)
        offsets = np.empty(n + 1, dtype=np.int32)
        offsets[0] = 0
        flat_hashes = []
        rows = []
        tokens_por_doc = []
        weights_b = []

        with self.lock:
            start_idx = self._n_docs
            self._garantir_capacidade(start_idx + n)

            for offset, item in enumerate(itens):
                doc_idx = start_idx + offset
                key = str(item[0])
                content_str = str(item[1])
                category = str(item[2]) if len(item) > 2 else "general"
                w_doc = float(item[3]) if len(item) > 3 else float(default_weight)
                weights_b.append(w_doc)

                tks = self._extrair_tokens(f"{key.replace('_', ' ')} {category} {content_str}", exact_tokens=exact_tokens)
                tokens_por_doc.append(tks)
                for tk in tks:
                    flat_hashes.append(self._token_hash64(tk))
                offsets[offset + 1] = len(flat_hashes)

                self._keys.append(key)
                self._contents.append(content_str)
                self._cats.append(category)
                if self.conn is not None:
                    rows.append((doc_idx, key, content_str, category))

            fh_arr = np.array(flat_hashes, dtype=np.uint64)
            states_b, phases_b, mods_b = _simhash_fractal_csr_numba(offsets, fh_arr, 30)

            self._states[start_idx : start_idx + n] = states_b
            self._phases[start_idx : start_idx + n] = phases_b
            self._mods[start_idx : start_idx + n] = mods_b
            self._active[start_idx : start_idx + n] = True
            self._weights[start_idx : start_idx + n] = np.array(weights_b, dtype=np.float32)

            inv = self._inverted_index
            for offset, tks in enumerate(tokens_por_doc):
                doc_idx = start_idx + offset
                for tk in tks:
                    arr = inv.get(tk)
                    if arr is None:
                        arr = array("I")
                        inv[tk] = arr
                    arr.append(doc_idx)

            if self.conn is not None:
                self.conn.executemany("INSERT INTO docs (doc_idx, key, content, category) VALUES (?, ?, ?, ?)", rows)
                if auto_save:
                    self.conn.commit()
            self._n_docs += n
            return [f"qnode_{start_idx + i + 1:06d}" for i in range(n)]

    def recall(
        self,
        query: str,
        top_k: int = 3,
        query_vector: Optional[List[float]] = None,
        category_filter: Optional[Any] = None,
        category_boosts: Optional[Dict[str, float]] = None,
        exact_tokens: bool = False,
    ) -> List[Dict[str, Any]]:
        tokens_query = self._extrair_tokens(query, exact_tokens=exact_tokens)
        if not exact_tokens:
            _q_sw = {"acontece", "acontecem", "funciona", "funcionam", "funcion", "significa", "serve", "servem", "explica", "explique", "fale", "diga", "mostre", "mostra", "ocorre", "ocorrem", "existe", "existem", "faz", "fazem", "quantas", "quantos", "quanta", "quanto", "quant", "usado", "usada", "usados", "usadas", "usad", "usando", "usand", "definido", "definida", "definidos", "definidas", "definid", "utilizado", "utilizada", "utilizad"}
            _filtrados = tokens_query - _q_sw
            if _filtrados:
                tokens_query = _filtrados
        if not tokens_query:
            return []
        n_docs = self._n_docs
        if n_docs == 0:
            return []

        entidades_query = set() if exact_tokens else self._extrair_entidades_consulta(query)
        inv = self._inverted_index

        idf_query = {}
        postings = []
        for tk in tokens_query:
            arr = inv.get(tk)
            df = max(1, len(arr)) if arr is not None else 1
            idf_val = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5)) + 0.5
            idf_query[tk] = idf_val
            if arr is not None and len(arr) > 0:
                postings.append((idf_val, arr))

        if not postings:
            return []

        soma_idf = sum(idf_query.values()) or 1.0
        buf = self._get_thread_buf(n_docs)
        for idf_val, arr in postings:
            _accum_idf_numba(buf, np.frombuffer(arr, dtype=np.uint32), np.float32(idf_val))

        cand_idx, n_cand = _top_pool_numba(buf, self._active, self._weights, n_docs, np.float32(soma_idf * 0.24), 256)
        if n_cand == 0:
            return []

        if n_cand > 16:
            limite = max(32, top_k * 8)
            inv_n = np.float32(1e-3 / max(1, n_docs))
            cand_scores = buf[cand_idx] * self._weights[cand_idx] + (cand_idx.astype(np.float32) * inv_n)
            cand_idx = cand_idx[np.argsort(-cand_scores)[:limite]]

        q_hashes = np.array([self._token_hash64(tk) for tk in tokens_query], dtype=np.uint64)
        q_st, q_ph = _simhash_fractal_single_numba(q_hashes, 30)
        q_state_int = int(q_st)
        q_phase = float(q_ph)

        keys = self._keys
        contents = self._contents
        cats = self._cats
        states = self._states
        phases = self._phases
        mods = self._mods
        active = self._active
        weights = self._weights

        scored = []
        for idx_np in cand_idx:
            doc_idx = int(idx_np)
            if not active[doc_idx]:
                continue
            category = cats[doc_idx]
            if category_filter is not None and category not in category_filter:
                continue
            key = keys[doc_idx]
            content = contents[doc_idx]

            t_key = self._extrair_tokens(key.replace("_", " "), exact_tokens=exact_tokens)
            t_doc = self._extrair_tokens(f"{category} {content}", exact_tokens=exact_tokens)
            t_all = t_key | t_doc

            cov_doc = sum(idf_query[tk] for tk in (tokens_query & t_doc)) / soma_idf
            if cov_doc < 0.24:
                continue
            cov_all = sum(idf_query[tk] for tk in (tokens_query & t_all)) / soma_idf
            bonus_key = (len(tokens_query & t_key) / len(t_key)) * 0.08 if (t_key and cov_doc >= 0.40) else 0.0

            pen_ent = 1.0
            if entidades_query:
                tb = self._remover_acentos(f"{key.replace('_', ' ')} {category} {content}".lower())
                falt = [
                    e for e in entidades_query
                    if self._remover_acentos(e) not in tb
                    and self._stem_pt(self._remover_acentos(e)) not in t_all
                    and self._SINONIMOS_DOMINIO.get(self._remover_acentos(e), "") not in t_all
                ]
                if falt:
                    pen_ent = max(0.35, 1.0 - (0.55 * (len(falt) / len(entidades_query))))

            bits_diff = (q_state_int ^ int(states[doc_idx])).bit_count()
            fid_64 = 1.0 - (bits_diff / 64.0)
            res_fase = (math.cos(abs(q_phase - float(phases[doc_idx]))) + 1.0) / 2.0
            fase_mod = min(1.0, res_fase * float(mods[doc_idx]))

            base = (0.80 * cov_all) + (0.15 * fid_64) + (0.05 * fase_mod)
            if cov_doc < 0.55:
                base = min(base, (cov_all * 0.90) + bonus_key)
            res = min(1.0, (base + bonus_key) * pen_ent)

            boost = float(category_boosts.get(category, 1.0)) if category_boosts else 1.0
            sort_sc = res * boost * float(weights[doc_idx])
            scored.append((sort_sc, res, doc_idx, key, content, category))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "node_id": f"qnode_{doc_idx + 1:06d}",
                "key": key,
                "content": content,
                "category": category,
                "quantum_resonance": round(res * 100, 2),
            }
            for sort_sc, res, doc_idx, key, content, category in scored[:top_k]
            if res > 0.0
        ]
'''
        src_qrag = src_qrag.replace("cache=True", "cache=False")
        QRAG_Cls = _comp("_arc_ram_qrag", src_qrag).QuantumFractalMemory1M

    if need_brain:
        src_brain = (PASTA_LOCAL / "mea" / "quantum_brain.py").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        src_brain = _subst_bloco(
            src_brain,
            "    def otimizar_combinatorio(",
            "    def simular_emaranhamento_ghz(",
            '''    def otimizar_combinatorio(
        self,
        Q: Dict[Tuple[int, int], float],
        n_vars: Optional[int] = None,
        adaptive: bool = False,
        top_k: int = 1,
    ) -> Dict[str, Any]:
        if not self.annealer:
            raise RuntimeError("MEAAnnealerSolver nao disponivel.")
        if not adaptive and top_k <= 1:
            return self.annealer.solve_qubo(Q, num_variables=n_vars)
        entropia = self.calcular_fator_entropia() if adaptive else 0.0
        temp_din = (3.8 + 4.0 * entropia) if adaptive else None
        noise_din = (0.65 * entropia) if adaptive else 0.0
        return self.annealer.solve_qubo(
            Q,
            num_variables=n_vars,
            theta=self.theta,
            initial_temp=temp_din,
            noise_scale=noise_din,
            top_k=top_k,
        )

''',
            "brain_otimizar_combinatorio",
        )
        Brain_Cls = _comp("_arc_ram_brain", src_brain).QuantumBrain

    return QRAG_Cls, Brain_Cls


# ==============================================================================
# 1. CARREGADOR ARC-AGI-1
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
# 2. PERCEPCAO MULTI-ESCALA (FUNDO, OCLUSAO, REGIME, MAPA DE CORES)
# ==============================================================================
def _detect_bg(g: np.ndarray) -> int:
    if g.size == 0:
        return 0
    vals, cnts = np.unique(g, return_counts=True)
    borda = np.concatenate([g[0, :], g[-1, :], g[:, 0], g[:, -1]])
    if 0 in vals:
        c0 = int(cnts[vals == 0][0])
        if np.any(borda == 0) or c0 >= max(1, g.size // 5):
            return 0
    bv, bc = np.unique(borda, return_counts=True)
    if len(bv) > 0:
        return int(bv[np.argmax(bc)])
    return int(vals[np.argmax(cnts)])


def _dom_color(g: np.ndarray, bg: int = 0) -> int:
    vals = [int(x) for x in g.flatten() if x != bg]
    if not vals:
        vals = [int(x) for x in g.flatten() if x != 0]
    return Counter(vals).most_common(1)[0][0] if vals else 1


def _extrair_cc(g: np.ndarray, eight_way: bool = False, por_cor: bool = True, bg: int = None) -> list[dict]:
    if bg is None:
        bg = _detect_bg(g)
    h, w = g.shape
    vis = np.zeros((h, w), dtype=bool)
    objs = []
    vizs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not eight_way else ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

    for r in range(h):
        for c in range(w):
            if g[r, c] != bg and not vis[r, c]:
                cor = int(g[r, c])
                q = deque([(r, c)])
                vis[r, c] = True
                pix = []
                while q:
                    cr, cc = q.popleft()
                    pix.append((cr, cc, int(g[cr, cc])))
                    for dr, dc in vizs:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] != bg:
                            if not por_cor or g[nr, nc] == cor:
                                vis[nr, nc] = True
                                q.append((nr, nc))
                rs, cs = [p[0] for p in pix], [p[1] for p in pix]
                objs.append({
                    "color": cor,
                    "size": len(pix),
                    "pixels": pix,
                    "bbox": (min(rs), min(cs), max(rs), max(cs)),
                    "n_colors": len({p[2] for p in pix}),
                })
    return objs


def _extrair_celulas_grade(g: np.ndarray, bg: int = None) -> tuple[list[dict], tuple[int, int]]:
    if bg is None:
        bg = _detect_bg(g)
    h, w = g.shape
    r_divs = [r for r in range(1, h - 1) if len(set(g[r, :])) == 1 and g[r, 0] != bg]
    c_divs = [c for c in range(1, w - 1) if len(set(g[:, c])) == 1 and g[0, c] != bg]
    if not r_divs and not c_divs:
        return [], (0, 0)
    pts_r = [-1] + r_divs + [h]
    pts_c = [-1] + c_divs + [w]
    rf = [(pts_r[i] + 1, pts_r[i + 1]) for i in range(len(pts_r) - 1) if pts_r[i + 1] - pts_r[i] > 1]
    cf = [(pts_c[i] + 1, pts_c[i + 1]) for i in range(len(pts_c) - 1) if pts_c[i + 1] - pts_c[i] > 1]
    if not rf or not cf or (len(rf) == 1 and len(cf) == 1):
        return [], (0, 0)
    cells = []
    for ri, (r0, r1) in enumerate(rf):
        for ci, (c0, c1) in enumerate(cf):
            sub = g[r0:r1, c0:c1]
            pix = [(r0 + r, c0 + c, int(sub[r, c])) for r in range(r1 - r0) for c in range(c1 - c0) if sub[r, c] != bg]
            cells.append({
                "color": _dom_color(sub, bg=bg) if pix else bg,
                "size": len(pix),
                "pixels": pix,
                "bbox": (r0, c0, r1 - 1, c1 - 1),
                "subgrid": sub.copy(),
                "cell_coord": (ri, ci),
                "grid_shape": (len(rf), len(cf)),
            })
    return cells, (len(rf), len(cf))


def induzir_contexto(pares_io: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    bgs = [_detect_bg(gi) for gi, _ in pares_io]
    bg = Counter(bgs).most_common(1)[0][0]
    ctx = {
        "bg": bg,
        "fill_color": 1,
        "out_dom": 1,
        "color_map": {},
        "size_palette": [],
        "occluder_color": None,
        "scale_factor": (1, 1),
        "regime": "MIXED",
    }

    out_nz, new_on_bg = [], []
    in_cols, out_cols = set(), set()
    for gi, go in pares_io:
        bgi = _detect_bg(gi)
        in_cols.update(int(x) for x in np.unique(gi) if x != bgi)
        out_cols.update(int(x) for x in np.unique(go) if x != bgi)
        out_nz.extend(int(x) for x in go.flatten() if x != bgi)
        if gi.shape == go.shape:
            new_on_bg.extend(int(x) for x in go[(gi == bgi) & (go != bgi)])

    if out_nz:
        ctx["out_dom"] = Counter(out_nz).most_common(1)[0][0]
    ctx["fill_color"] = Counter(new_on_bg).most_common(1)[0][0] if new_on_bg else ctx["out_dom"]

    # Regime de shape
    if all(gi.shape == go.shape for gi, go in pares_io):
        ctx["regime"] = "SAME_SHAPE"
    elif all(go.shape[0] >= gi.shape[0] and go.shape[1] >= gi.shape[1] and go.size > gi.size for gi, go in pares_io):
        ratios = {(go.shape[0] // gi.shape[0], go.shape[1] // gi.shape[1]) for gi, go in pares_io if go.shape[0] % gi.shape[0] == 0 and go.shape[1] % gi.shape[1] == 0}
        if len(ratios) == 1 and all(go.shape[0] % gi.shape[0] == 0 and go.shape[1] % gi.shape[1] == 0 for gi, go in pares_io):
            ctx["scale_factor"] = next(iter(ratios))
            ctx["regime"] = "GROW_INT"
        elif all(go.shape == (gi.shape[0] * gi.shape[0], gi.shape[1] * gi.shape[1]) for gi, go in pares_io):
            ctx["regime"] = "GROW_SELF"
        else:
            ctx["regime"] = "GROW_OTHER"
    elif all(go.size <= gi.size for gi, go in pares_io):
        ctx["regime"] = "SHRINK"

    # Mapeamento deterministico de cores + cor oclusora + paleta por tamanho
    if ctx["regime"] == "SAME_SHAPE":
        obs = {}
        for gi, go in pares_io:
            bgi = _detect_bg(gi)
            for c_in in np.unique(gi):
                if c_in != bgi:
                    obs.setdefault(int(c_in), set()).update(int(x) for x in go[gi == c_in])
        cmap = {c: next(iter(vs)) for c, vs in obs.items() if len(vs) == 1}
        if cmap and any(k != v for k, v in cmap.items()):
            ctx["color_map"] = cmap

        # Cor oclusora: cor presente nos inputs que some totalmente nos outputs
        gone = in_cols - out_cols
        if len(gone) == 1:
            cand_occ = next(iter(gone))
            if all(np.any(gi == cand_occ) for gi, _ in pares_io):
                ctx["occluder_color"] = cand_occ

        # Paleta por tamanho dos objetos
        pal_ranks = {}
        ok_pal = True
        for gi, go in pares_io:
            objs = sorted(_extrair_cc(gi, por_cor=True, bg=_detect_bg(gi)), key=lambda o: o["size"], reverse=True)
            for rk, ob in enumerate(objs):
                cols = {int(go[r, c]) for r, c, _ in ob["pixels"]}
                if len(cols) != 1:
                    ok_pal = False
                    break
                c_out = next(iter(cols))
                if rk in pal_ranks and pal_ranks[rk] != c_out:
                    ok_pal = False
                    break
                pal_ranks[rk] = c_out
            if not ok_pal:
                break
        if ok_pal and pal_ranks:
            ctx["size_palette"] = [pal_ranks[k] for k in sorted(pal_ranks.keys())]

    return ctx


def assinatura_task(pares: list[tuple[np.ndarray, np.ndarray]], ctx: dict) -> str:
    toks = [f"reg_{ctx['regime'].lower()}"]
    if ctx["bg"] != 0:
        toks.append("bg_nonzero")
    if ctx["color_map"]:
        toks.append("has_cmap")
    if ctx["occluder_color"] is not None:
        toks.append("has_occluder")
    if ctx["regime"] == "SAME_SHAPE":
        if all(Counter(gi.flatten().tolist()) == Counter(go.flatten().tolist()) for gi, go in pares):
            toks.append("px_counts_equal")
    in_cols = {int(x) for gi, _ in pares for x in np.unique(gi) if x != _detect_bg(gi)}
    out_cols = {int(x) for _, go in pares for x in np.unique(go) if x != _detect_bg(go)}
    toks.append(f"cols_{min(len(in_cols) + 1, 6)}")
    if in_cols == out_cols:
        toks.append("cols_same")
    elif out_cols - in_cols:
        toks.append("cols_added")
    if any(any(len(set(gi[r, :])) == 1 and gi[r, 0] != _detect_bg(gi) for r in range(1, gi.shape[0] - 1)) for gi, _ in pares):
        toks.append("div_h")
    if any(any(len(set(gi[:, c])) == 1 and gi[0, c] != _detect_bg(gi) for c in range(1, gi.shape[1] - 1)) for gi, _ in pares):
        toks.append("div_v")
    if any(len(_extrair_cc(gi, bg=_detect_bg(gi))) > 3 for gi, _ in pares):
        toks.append("multi_obj")
    if len({go.shape for _, go in pares}) == 1:
        toks.append("fixed_out_shape")
    return " ".join(toks)


# ==============================================================================
# 3. PRIMITIVAS GLOBAIS UNIFICADAS (BG-AWARE + OCLUSAO + SUBGRADES)
# ==============================================================================
def _op_apply_color_map(g: np.ndarray, ctx: dict) -> np.ndarray:
    cmap = ctx.get("color_map", {})
    if not cmap:
        return g.copy()
    out = g.copy()
    for k, v in cmap.items():
        out[g == k] = v
    return out


def _op_color_by_obj_size(g: np.ndarray, ctx: dict) -> np.ndarray:
    pal = ctx.get("size_palette", [])
    if not pal:
        return g.copy()
    out = g.copy()
    for rk, ob in enumerate(sorted(_extrair_cc(g, por_cor=True, bg=_detect_bg(g)), key=lambda o: o["size"], reverse=True)):
        if rk < len(pal):
            for r, c, _ in ob["pixels"]:
                out[r, c] = pal[rk]
    return out


def _op_fill_enclosed(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    h, w = g.shape
    vis = np.zeros((h, w), dtype=bool)
    q = deque()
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
            if 0 <= nr < h and 0 <= nc < w and not vis[nr, nc] and g[nr, nc] == bg:
                vis[nr, nc] = True; q.append((nr, nc))
    out = g.copy()
    out[(g == bg) & (~vis)] = ctx.get("fill_color") or _dom_color(g, bg=bg)
    return out


def _op_repair_periodic(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    occ = ctx.get("occluder_color")
    mask_miss = (g == bg) if occ is None else ((g == bg) | (g == occ))
    if not np.any(mask_miss):
        return g.copy()
    h, w = g.shape
    for ph in range(2, min(11, h // 2 + 1)):
        for pw in range(2, min(11, w // 2 + 1)):
            tpl = np.full((ph, pw), -1, dtype=np.int32)
            ok = True
            for r in range(h):
                for c in range(w):
                    if mask_miss[r, c]:
                        continue
                    v = int(g[r, c])
                    if tpl[r % ph, c % pw] == -1:
                        tpl[r % ph, c % pw] = v
                    elif tpl[r % ph, c % pw] != v:
                        ok = False; break
                if not ok:
                    break
            if ok and not np.any(tpl == -1):
                out = g.copy()
                for r in range(h):
                    for c in range(w):
                        if mask_miss[r, c]:
                            out[r, c] = tpl[r % ph, c % pw]
                return out
    return g.copy()


def _op_complete_sym(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g)
    occ = ctx.get("occluder_color")
    miss = (g == occ) if occ is not None else (g == bg)
    if not np.any(miss):
        return g.copy()
    out = g.copy()
    cand_grids = []
    if mode in ("h", "4way"):
        cand_grids.append(np.fliplr(g))
    if mode in ("v", "4way"):
        cand_grids.append(np.flipud(g))
    if mode in ("180", "4way"):
        cand_grids.append(np.rot90(g, 2))
    if mode == "diag" and g.shape[0] == g.shape[1]:
        cand_grids.append(g.T)
    for cg in cand_grids:
        fill = miss & (cg != bg) & ((cg != occ) if occ is not None else True)
        out[fill] = cg[fill]
        miss = (out == occ) if occ is not None else (out == bg)
    return out


def _op_connect_hv(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    out = g.copy(); h, w = g.shape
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
    bg = _detect_bg(g)
    out = g.copy(); h, w = g.shape
    pts_c = {}
    for r in range(h):
        for c in range(w):
            if g[r, c] != bg: pts_c.setdefault(int(g[r, c]), []).append((r, c))
    for cor, pts in pts_c.items():
        for i in range(len(pts)):
            r1, c1 = pts[i]
            for j in range(i + 1, len(pts)):
                r2, c2 = pts[j]
                dr, dc = r2 - r1, c2 - c1
                if dr != 0 and abs(dr) == abs(dc):
                    sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                    for step in range(1, abs(dr)):
                        if out[r1 + sr * step, c1 + sc * step] == bg:
                            out[r1 + sr * step, c1 + sc * step] = cor
    return out


def _op_gravity(g: np.ndarray, direction: str) -> np.ndarray:
    bg = _detect_bg(g)
    out = np.full_like(g, bg)
    h, w = g.shape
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
    bg = _detect_bg(g)
    h, w = g.shape
    dr, dc = {"down": (1, 0), "up": (-1, 0), "right": (0, 1), "left": (0, -1)}[direction]
    out = g.copy()
    objs = _extrair_cc(out, eight_way=False, por_cor=True, bg=bg)
    key_fn = {
        "down": lambda o: -o["bbox"][2],
        "up": lambda o: o["bbox"][0],
        "right": lambda o: -o["bbox"][3],
        "left": lambda o: o["bbox"][1],
    }[direction]
    objs.sort(key=key_fn)
    for ob in objs:
        pix = [(r, c, v) for r, c, v in ob["pixels"]]
        for r, c, _ in pix:
            out[r, c] = bg
        while True:
            moved = [(r + dr, c + dc, v) for r, c, v in pix]
            if all(0 <= nr < h and 0 <= nc < w and out[nr, nc] == bg for nr, nc, _ in moved):
                pix = moved
            else:
                break
        for r, c, v in pix:
            out[r, c] = v
    return out


def _op_crop_least(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    counts = Counter(int(x) for x in g.flatten() if x != bg)
    if not counts:
        return g.copy()
    ys, xs = np.where(g == counts.most_common()[-1][0])
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def _op_crop_nz(g: np.ndarray, ctx: dict) -> np.ndarray:
    bg = _detect_bg(g)
    ys, xs = np.where(g != bg)
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy() if len(ys) else g.copy()


def _op_crop_obj(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g)
    objs = _extrair_cc(g, eight_way=False, por_cor=(mode != "most_colors"), bg=bg)
    if not objs:
        return g.copy()
    if mode == "largest":
        ob = max(objs, key=lambda o: o["size"])
    elif mode == "smallest":
        ob = min(objs, key=lambda o: o["size"])
    elif mode == "most_colors":
        ob = max(objs, key=lambda o: (o["n_colors"], o["size"]))
    else:
        return g.copy()
    r0, c0, r1, c1 = ob["bbox"]
    return g[r0:r1 + 1, c0:c1 + 1].copy()


def _op_upscale_k(g: np.ndarray, ctx: dict) -> np.ndarray:
    kh, kw = ctx.get("scale_factor", (1, 1))
    if (kh, kw) == (1, 1) or g.shape[0] * kh > MAX_GRID or g.shape[1] * kw > MAX_GRID:
        return g.copy()
    return np.kron(g, np.ones((kh, kw), dtype=g.dtype))


def _op_self_tile(g: np.ndarray, ctx: dict, mode: str = "normal") -> np.ndarray:
    bg = _detect_bg(g)
    h, w = g.shape
    if h * h > MAX_GRID or w * w > MAX_GRID:
        return g.copy()
    out = np.full((h * h, w * w), bg, dtype=g.dtype)
    for r in range(h):
        for c in range(w):
            cond = (g[r, c] != bg) if mode != "inv" else (g[r, c] == bg)
            if cond:
                if mode == "recolor":
                    blk = np.where(g != bg, g[r, c], bg)
                    out[r * h:(r + 1) * h, c * w:(c + 1) * w] = blk
                else:
                    out[r * h:(r + 1) * h, c * w:(c + 1) * w] = g
    return out


def _op_tile_mirror_2x2(g: np.ndarray, ctx: dict) -> np.ndarray:
    if g.shape[0] * 2 > MAX_GRID or g.shape[1] * 2 > MAX_GRID:
        return g.copy()
    top = np.hstack([g, np.fliplr(g)])
    bot = np.hstack([np.flipud(g), np.rot90(g, 2)])
    return np.vstack([top, bot])


def _split_comb(g: np.ndarray, ctx: dict, axis: int, mode: str) -> np.ndarray:
    bg = _detect_bg(g)
    h, w = g.shape
    if axis == 0:
        d = next((r for r in range(1, h - 1) if len(set(g[r, :])) == 1 and g[r, 0] != bg), None)
        a, b = (g[:d, :], g[d + 1:, :]) if d is not None else ((g[:h // 2, :], g[h // 2:, :]) if h % 2 == 0 else (None, None))
    else:
        d = next((c for c in range(1, w - 1) if len(set(g[:, c])) == 1 and g[0, c] != bg), None)
        a, b = (g[:, :d], g[:, d + 1:]) if d is not None else ((g[:, :w // 2], g[:, w // 2:]) if w % 2 == 0 else (None, None))
    if a is None or b is None or a.shape != b.shape:
        return g.copy()
    ma, mb = (a != bg), (b != bg)
    m = (ma & mb) if mode == "and" else ((ma | mb) if mode == "or" else ((ma ^ mb) if mode == "xor" else (~(ma | mb))))
    out = np.full_like(a, bg)
    out[m] = ctx.get("out_dom") or _dom_color(a, bg=bg)
    return out


def _grid_cells_op(g: np.ndarray, ctx: dict, mode: str) -> np.ndarray:
    bg = _detect_bg(g)
    cells, _ = _extrair_celulas_grade(g, bg=bg)
    if len(cells) < 2:
        return g.copy()
    subs = [c["subgrid"] for c in cells]
    shapes = {s.shape for s in subs}
    if len(shapes) != 1:
        return g.copy()
    sh, sw = subs[0].shape
    if mode == "unique":
        cnt = Counter(tuple(s.flatten().tolist()) for s in subs)
        uniques = [s for s in subs if cnt[tuple(s.flatten().tolist())] == 1]
        return uniques[0].copy() if len(uniques) == 1 else g.copy()
    if mode == "most_nz":
        return max(subs, key=lambda s: int(np.sum(s != bg))).copy()
    if mode == "least_nz":
        nz = [s for s in subs if np.any(s != bg)]
        return min(nz, key=lambda s: int(np.sum(s != bg))).copy() if nz else g.copy()
    stack = np.stack([(s != bg) for s in subs], axis=0)
    cnt_nz = np.sum(stack, axis=0)
    if mode == "or":
        mask = cnt_nz >= 1
    elif mode == "and":
        mask = cnt_nz == len(subs)
    elif mode == "xor":
        mask = (cnt_nz % 2) == 1
    elif mode == "overlay":
        out = np.full((sh, sw), bg, dtype=g.dtype)
        for s in subs:
            m = (s != bg)
            out[m] = s[m]
        return out
    else:
        return g.copy()
    out = np.full((sh, sw), bg, dtype=g.dtype)
    out[mask] = ctx.get("out_dom") or _dom_color(g, bg=bg)
    return out


GLOBAL_OPS = {
    "apply_color_map": (_op_apply_color_map, "SAME_SHAPE"),
    "color_by_obj_size": (_op_color_by_obj_size, "SAME_SHAPE"),
    "fill_enclosed": (_op_fill_enclosed, "SAME_SHAPE"),
    "repair_periodic": (_op_repair_periodic, "SAME_SHAPE"),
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
    "crop_least_freq": (_op_crop_least, "SHRINK"),
    "crop_largest_obj": (lambda g, c: _op_crop_obj(g, c, "largest"), "SHRINK"),
    "crop_smallest_obj": (lambda g, c: _op_crop_obj(g, c, "smallest"), "SHRINK"),
    "crop_most_colors_obj": (lambda g, c: _op_crop_obj(g, c, "most_colors"), "SHRINK"),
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
    "self_tile": (lambda g, c: _op_self_tile(g, c, "normal"), "GROW_SELF"),
    "self_tile_recolor": (lambda g, c: _op_self_tile(g, c, "recolor"), "GROW_SELF"),
    "tile_2x2": (lambda g, c: np.tile(g, (2, 2)) if g.shape[0] * 2 <= MAX_GRID and g.shape[1] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
    "tile_mirror_2x2": (_op_tile_mirror_2x2, "GROW_INT"),
    "mirror_concat_h": (lambda g, c: np.hstack([g, np.fliplr(g)]) if g.shape[1] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
    "mirror_concat_v": (lambda g, c: np.vstack([g, np.flipud(g)]) if g.shape[0] * 2 <= MAX_GRID else g.copy(), "GROW_INT"),
}


# ==============================================================================
# 4. ALGEBRA COMPOSICIONAL 4 ESTAGIOS (BG-AWARE)
# ==============================================================================
def segmentar(g: np.ndarray, seg_nome: str, bg: int) -> list[dict]:
    if seg_nome == "cc4_cor":
        return _extrair_cc(g, eight_way=False, por_cor=True, bg=bg)
    if seg_nome == "cc8_cor":
        return _extrair_cc(g, eight_way=True, por_cor=True, bg=bg)
    if seg_nome == "cc4_qualquer":
        return _extrair_cc(g, eight_way=False, por_cor=False, bg=bg)
    if seg_nome == "pixels_isolados":
        h, w = g.shape
        return [{"color": int(g[r, c]), "size": 1, "pixels": [(r, c, int(g[r, c]))], "bbox": (r, c, r, c), "n_colors": 1} for r in range(h) for c in range(w) if g[r, c] != bg]
    if seg_nome == "celulas_grade":
        cells, _ = _extrair_celulas_grade(g, bg=bg)
        return cells
    return []


def _tem_furo_bbox(g: np.ndarray, ob: dict, bg: int) -> bool:
    r0, c0, r1, c1 = ob["bbox"]
    bh, bw = r1 - r0 + 1, c1 - c0 + 1
    if bh < 3 or bw < 3:
        return False
    sub = (g[r0:r1 + 1, c0:c1 + 1] == bg)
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


def selecionar(objs: list[dict], sel_nome: str, g: np.ndarray, bg: int) -> list[dict]:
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
        c_dom = _dom_color(g, bg=bg)
        return [o for o in objs if o["color"] == c_dom]
    if sel_nome == "cor_rara":
        counts = Counter(int(x) for x in g.flatten() if x != bg)
        c_rar = counts.most_common()[-1][0] if counts else bg
        return [o for o in objs if o["color"] == c_rar]
    if sel_nome == "com_furos":
        return [o for o in objs if _tem_furo_bbox(g, o, bg)]
    if sel_nome == "singletons":
        return [o for o in objs if o["size"] == 1]
    if sel_nome == "nao_singletons":
        return [o for o in objs if o["size"] >= 2]
    return []


def aplicar_acao(g: np.ndarray, sel_objs: list[dict], act_nome: str, ctx: dict, bg: int) -> np.ndarray:
    out = g.copy()
    fc = ctx.get("fill_color", 1)
    if act_nome == "recolorir_fill":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = fc
    elif act_nome == "apagar":
        for o in sel_objs:
            for r, c, _ in o["pixels"]: out[r, c] = bg
    elif act_nome == "preencher_furos":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            if bh >= 3 and bw >= 3:
                sub = (g[r0:r1 + 1, c0:c1 + 1] == bg)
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
                out[r0:r1 + 1, c0:c1 + 1][sub & (~vis)] = fc
    elif act_nome == "preencher_bbox":
        for o in sel_objs:
            r0, c0, r1, c1 = o["bbox"]
            sub = out[r0:r1 + 1, c0:c1 + 1]
            sub[sub == bg] = fc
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
            fill &= (sub_out == bg)
            sub_out[fill] = o["color"]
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
                    r2, c2 = pts[j]
                    dr, dc = r2 - r1, c2 - c1
                    if dr != 0 and abs(dr) == abs(dc):
                        sr, sc = (1 if dr > 0 else -1), (1 if dc > 0 else -1)
                        for step in range(1, abs(dr)):
                            rr, cc = r1 + sr * step, c1 + sc * step
                            if out[rr, cc] == bg: out[rr, cc] = o["color"]
    return out


def aplicar_canvas(g_mutado: np.ndarray, sel_objs: list[dict], can_nome: str, bg: int) -> np.ndarray:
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
        out = np.full_like(g_mutado, bg)
        out[mask] = g_mutado[mask]
        return out
    if can_nome == "resumo_celulas":
        celulas = [o for o in sel_objs if "cell_coord" in o]
        if not celulas:
            return g_mutado.copy()
        R, C = celulas[0]["grid_shape"]
        out = np.full((R, C), bg, dtype=g_mutado.dtype)
        for o in celulas:
            ri, ci = o["cell_coord"]
            out[ri, ci] = o["color"]
        return out
    return g_mutado.copy()


def executar_prog(prog, g_in: np.ndarray, ctx: dict) -> np.ndarray:
    if isinstance(prog, str):
        return GLOBAL_OPS[prog][0](g_in, ctx)
    if isinstance(prog, tuple) and len(prog) == 3 and prog[0] == "SEQ":
        g1 = executar_prog(prog[1], g_in, ctx)
        return executar_prog(prog[2], g1, ctx)
    seg_nome, sel_nome, act_nome, can_nome = prog
    bg = _detect_bg(g_in)
    objs = segmentar(g_in, seg_nome, bg)
    sel = selecionar(objs, sel_nome, g_in, bg)
    g_mut = aplicar_acao(g_in, sel, act_nome, ctx, bg)
    return aplicar_canvas(g_mut, sel, can_nome, bg)


def formatar_prog(prog) -> str:
    if isinstance(prog, str):
        return f"G[{prog}]"
    if isinstance(prog, tuple) and len(prog) == 3 and prog[0] == "SEQ":
        return f"SEQ[{formatar_prog(prog[1])}->{formatar_prog(prog[2])}]"
    return f"P[{'+'.join(prog)}]"


SEGMENTADORES = ["cc4_cor", "cc8_cor", "cc4_qualquer", "pixels_isolados", "celulas_grade"]
SELETORES = ["todos", "maior", "menor", "cor_dom", "cor_rara", "com_furos", "singletons", "nao_singletons"]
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
# 5. FITNESS ANTI-NOOP + QUBO TABU + SINTESE COMPOSICIONAL
# ==============================================================================
def avaliar_prog(prog, pares_io: list[tuple[np.ndarray, np.ndarray]], ctx: dict) -> tuple[bool, float]:
    exact = 0
    soma_fit = 0.0
    all_noop = True
    for gi, go in pares_io:
        try:
            pred = executar_prog(prog, gi, ctx)
        except Exception:
            return False, 0.0
        if not np.array_equal(pred, gi):
            all_noop = False
        if pred.shape == go.shape:
            if np.array_equal(pred, go):
                exact += 1
                soma_fit += 1.0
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

    if all_noop and any(not np.array_equal(gi, go) for gi, go in pares_io):
        return False, 0.01
    return exact == len(pares_io), soma_fit / max(1, len(pares_io))


def ops_globais_para_regime(regime: str) -> list[str]:
    permitidas = []
    for nm, (_, reg_op) in GLOBAL_OPS.items():
        if regime == "SAME_SHAPE" and reg_op in ("SAME_SHAPE", "SAME_OR_MIXED"):
            permitidas.append(nm)
        elif regime == "SHRINK" and reg_op in ("SHRINK", "SAME_OR_MIXED"):
            permitidas.append(nm)
        elif regime in ("GROW_INT", "GROW_SELF") and reg_op in ("GROW_INT", "GROW_SELF"):
            permitidas.append(nm)
        elif regime in ("GROW_OTHER", "MIXED"):
            permitidas.append(nm)
    return permitidas


def decodificar_sample(sample: dict, regime: str, sig: str) -> tuple:
    escolhidos = []
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        cand = [nomes[k] for k in range(len(nomes)) if sample.get(off + k, 0) == 1]
        val = cand[0] if cand else nomes[0]
        if s_idx == 3:
            if regime == "SAME_SHAPE" and val in ("recortar_bbox", "resumo_celulas"):
                val = "no_lugar"
            elif regime == "SHRINK" and val == "no_lugar":
                val = "resumo_celulas" if ("div_h" in sig or "div_v" in sig) else "recortar_bbox"
        escolhidos.append(val)
    return tuple(escolhidos)


def montar_qubo_algebra(qrag, bandit: dict, pairs: dict, sig: str, regime: str) -> tuple[dict, dict]:
    hits = qrag.recall(sig, top_k=16, category_boosts={"arc_solved": 1.6, "arc_dream": 0.35}, exact_tokens=True)
    bonus_atomos = {}
    for h in hits:
        peso = 1.6 if h.get("category") == "arc_solved" else 0.35
        ress = (float(h.get("quantum_resonance", 0.0)) / 100.0) * peso
        for _, valor in re.findall(r"\|\|(SEG|SEL|ACT|CAN|GLOB)=([^|]+)\|\|", str(h.get("content", ""))):
            bonus_atomos[valor] = max(bonus_atomos.get(valor, 0.0), ress)

    Q = {}
    for s_idx, nomes in enumerate(ESTAGIOS):
        off = OFFSETS[s_idx]
        for k, nm in enumerate(nomes):
            var = off + k
            st = bandit.get(sig, {}).get(nm, {"w": 0.0, "t": 0})
            ucb = (st["w"] + 0.25) / (st["t"] + 1.5)
            e = -2.0 - 2.8 * bonus_atomos.get(nm, 0.0) - 2.2 * ucb
            if regime == "SAME_SHAPE" and nm in ("recortar_bbox", "resumo_celulas"):
                e += 25.0
            if regime == "SHRINK" and nm == "no_lugar":
                e += 25.0
            if ("div_h" in sig or "div_v" in sig) and nm == "celulas_grade":
                e -= 2.5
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
                    st_p = pairs.get(f"{na}->{nb}", {"score": 0.0, "tries": 0})
                    afin = (st_p["score"] + 0.1) / (st_p["tries"] + 1.0)
                    if afin > 0.15:
                        Q[(off_a + i, off_b + j)] = round(-3.0 * afin, 4)

    return Q, bonus_atomos


def resolver_tarefa(brain, qrag, mem: dict, tid: str, task: dict, permitir_aprender: bool, max_evals: int = 140) -> dict:
    brain.reset(math.pi / 2)
    pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    ctx = induzir_contexto(pares)
    regime = ctx["regime"]
    sig = assinatura_task(pares, ctx)
    sig_toks = set(sig.split())

    candidatos_validos = []
    evals = 0
    testados = set()
    beam = []

    def _registrar_se_ok(prog, fit_min=0.0):
        nonlocal evals
        if prog in testados or evals >= max_evals:
            return False, 0.0
        evals += 1
        testados.add(prog)
        ok, fit = avaliar_prog(prog, pares, ctx)
        if fit > fit_min:
            beam.append((fit, prog))
        if ok:
            candidatos_validos.append(prog)
        return ok, fit

    # 0. Macros Compostas ranqueadas por afinidade de assinatura
    macros_ord = sorted(
        mem.get("macros", []),
        key=lambda m: len(sig_toks & set(m.get("sig", "").split())),
        reverse=True,
    )
    for m in macros_ord[:10]:
        if len(candidatos_validos) >= 2 or evals >= max_evals:
            break
        if m.get("regime") == regime:
            _registrar_se_ok(m["prog"])

    # Monta QUBO + Bonus do Q-RAG
    Q, bonus_atomos = montar_qubo_algebra(qrag, mem["bandit"], mem["pairs"], sig, regime)

    # 1. Fast-Path Global guiado por Q-RAG + Bandit
    if len(candidatos_validos) < 2 and evals < max_evals:
        glob_ops = ops_globais_para_regime(regime)
        def _score_glob(nm):
            st = mem["bandit"].get(sig, {}).get(nm, {"w": 0.0, "t": 0})
            ucb = (st["w"] + 0.25) / (st["t"] + 1.5)
            return bonus_atomos.get(nm, 0.0) * 2.5 + ucb
        glob_ops.sort(key=_score_glob, reverse=True)
        for gnm in glob_ops:
            if len(candidatos_validos) >= 2 or evals >= max_evals:
                break
            _registrar_se_ok(gnm)

    # 2. QUBO Combinatorio com Tabu Dinamico (QuantumBrain Shadow top_k=10)
    if len(candidatos_validos) < 2 and evals < max_evals and regime in ("SAME_SHAPE", "SHRINK", "MIXED"):
        for _ in range(3):
            if len(candidatos_validos) >= 2 or evals >= max_evals:
                break
            res_qb = brain.otimizar_combinatorio(Q, n_vars=N_VARS_QUBO, adaptive=True, top_k=10)
            for cand in res_qb.get("candidates", [res_qb]):
                if len(candidatos_validos) >= 2 or evals >= max_evals:
                    break
                pipe = decodificar_sample(cand["sample"], regime, sig)
                ok, fit = _registrar_se_ok(pipe)
                if not ok:
                    # Tabu suave nas variaveis que falharam
                    for s_idx, atom in enumerate(pipe):
                        if atom in ESTAGIOS[s_idx]:
                            v = OFFSETS[s_idx] + ESTAGIOS[s_idx].index(atom)
                            Q[(v, v)] = Q.get((v, v), 0.0) + (0.45 if fit < 0.7 else 0.10)
                    brain.pulse(fit > 0.75, severity=0.2 if fit > 0.75 else 0.35)

    # 3. Beam Multi-Segmentador (explora top-2 segmentadores com canvas valido)
    if len(candidatos_validos) < 2 and evals < max_evals and regime in ("SAME_SHAPE", "SHRINK", "MIXED"):
        can_default = "no_lugar" if regime == "SAME_SHAPE" else ("resumo_celulas" if ("div_h" in sig or "div_v" in sig) else "recortar_bbox")
        segs_pref = ["cc4_cor", "celulas_grade"] if ("div_h" in sig or "div_v" in sig) else ["cc4_cor", "cc8_cor"]
        for seg_n in segs_pref:
            for sel_n in ("todos", "maior", "menor", "com_furos", "singletons", "cor_rara"):
                for act_n in ("preencher_furos", "recolorir_fill", "apagar", "sym_bbox_4way", "sym_bbox_h", "sym_bbox_v", "gravidade_down", "gravidade_up", "conectar_hv"):
                    if len(candidatos_validos) >= 2 or evals >= max_evals:
                        break
                    _registrar_se_ok((seg_n, sel_n, act_n, can_default))
                if len(candidatos_validos) >= 2 or evals >= max_evals:
                    break

    # 4. Composicao 2-Passos (SEQ_2): combina melhores parciais com Passo 2 compativel
    if len(candidatos_validos) < 2 and evals < max_evals and beam:
        beam.sort(key=lambda x: x[0], reverse=True)
        top_p1 = [p for f, p in beam[:4] if f > 0.25]
        if regime == "SAME_SHAPE":
            p2_cands = ["apply_color_map", "fill_enclosed", "complete_sym_h", "complete_sym_v", "complete_sym_4way", "gravity_down", "gravity_up", "connect_hv", "rot90", "rot180", "flip_h", "flip_v"]
        elif regime == "SHRINK":
            p2_cands = ["rot90", "rot180", "rot270", "flip_h", "flip_v", "apply_color_map", "fill_enclosed", "gravity_down", "crop_nonzero"]
        else:
            p2_cands = ["tile_2x2", "tile_mirror_2x2", "upscale_k", "self_tile", "mirror_concat_h", "mirror_concat_v", "apply_color_map"]
            top_p1 = ["rot90", "rot180", "flip_h", "flip_v", "apply_color_map", "fill_enclosed"]

        for p1 in top_p1:
            for p2 in p2_cands:
                if p1 == p2 or len(candidatos_validos) >= 2 or evals >= max_evals:
                    break
                _registrar_se_ok(("SEQ", p1, p2))

    palpites = candidatos_validos[:2]

    # Aprendizado Autonomo (Leave-One-Out quando >= 3 pares)
    if permitir_aprender and palpites:
        prog_ok = palpites[0]
        passou_loo = True
        if len(pares) >= 3:
            for k in range(len(pares)):
                sub_pares = [pares[j] for j in range(len(pares)) if j != k]
                ok_sub, _ = avaliar_prog(prog_ok, sub_pares, ctx)
                if not ok_sub:
                    passou_loo = False; break

        if passou_loo:
            qrag.deactivate_prefix(f"arc_{tid}")
            if isinstance(prog_ok, str):
                tags = f"||GLOB={prog_ok}||"
                atoms = [prog_ok]
            elif isinstance(prog_ok, tuple) and len(prog_ok) == 4:
                tags = f"||SEG={prog_ok[0]}|| ||SEL={prog_ok[1]}|| ||ACT={prog_ok[2]}|| ||CAN={prog_ok[3]}||"
                atoms = list(prog_ok)
            else:
                tags = f"||GLOB={prog_ok[1]}|| ||GLOB={prog_ok[2]}||"
                atoms = []
            qrag.remember(f"arc_{tid}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)
            for atom in atoms:
                b = mem["bandit"].setdefault(sig, {}).setdefault(atom, {"w": 0.0, "t": 0})
                b["w"] += 1.0; b["t"] += 1
            if len(atoms) == 4:
                for i in range(4):
                    for j in range(i + 1, 4):
                        st_p = mem["pairs"].setdefault(f"{atoms[i]}->{atoms[j]}", {"score": 0.0, "tries": 0})
                        st_p["score"] += 1.0; st_p["tries"] += 1
            if not any(m["prog"] == prog_ok for m in mem["macros"]):
                mem["macros"].append({"prog": prog_ok, "sig": sig, "regime": regime})

    return {"palpites": palpites, "evals": evals, "ctx": ctx}


# ==============================================================================
# 6. DREAMING SINTETICO + SUITE DE TESTE (PASS@1 & PASS@2)
# ==============================================================================
def dreaming_soberano(qrag, mem: dict, n_sonhos: int = 80) -> int:
    qrag.deactivate_prefix("dream_")
    rng = random.Random(2026 + mem.get("passadas", 0))
    itens = []
    cnt = 0
    for idx in range(n_sonhos):
        h, w = rng.randint(6, 12), rng.randint(6, 12)
        g_in = np.zeros((h, w), dtype=np.int32)
        for _ in range(rng.randint(2, 4)):
            r0, c0 = rng.randint(0, h - 3), rng.randint(0, w - 3)
            g_in[r0:r0 + rng.randint(1, 3), c0:c0 + rng.randint(1, 3)] = rng.randint(1, 5)
        pipe = (rng.choice(SEGMENTADORES), rng.choice(SELETORES), rng.choice(ACOES[:-1]), "no_lugar")
        ctx_d = {"bg": 0, "fill_color": rng.randint(1, 5), "out_dom": rng.randint(1, 5), "color_map": {}, "size_palette": [], "occluder_color": None, "scale_factor": (1, 1), "regime": "SAME_SHAPE"}
        try:
            g_out = executar_prog(pipe, g_in, ctx_d)
        except Exception:
            continue
        if np.array_equal(g_in, g_out) or g_out.size == 0:
            continue
        sig = assinatura_task([(g_in, g_out)], ctx_d)
        tags = f"||SEG={pipe[0]}|| ||SEL={pipe[1]}|| ||ACT={pipe[2]}|| ||CAN={pipe[3]}||"
        itens.append((f"dream_{mem['passadas']}_{idx}", f"{sig} {tags}", "arc_dream", 0.35))
        cnt += 1
    if itens:
        qrag.remember_batch(itens, auto_save=False, exact_tokens=True)
    return cnt


def executar_suite(brain, qrag, mem, tarefas, label, permitir_aprender, max_evals=140) -> dict:
    t0_all = time.perf_counter()
    p1_res, p2_res = {}, {}
    fp = 0

    print("\n" + "=" * 98)
    print(f"{label} ({len(tarefas)} TAREFAS | BUDGET={max_evals} | MACROS={len(mem.get('macros', []))})")
    print("=" * 98, flush=True)

    for idx, (tid, task) in enumerate(tarefas, 1):
        t0 = time.perf_counter()
        res = resolver_tarefa(brain, qrag, mem, tid, task, permitir_aprender, max_evals)
        ms = (time.perf_counter() - t0) * 1000.0
        palpites = res["palpites"]
        ctx = res["ctx"]

        if palpites:
            def _testa_palpite(prog):
                for t_item in task["test"]:
                    ti = np.array(t_item["input"], dtype=np.int32)
                    to = np.array(t_item["output"], dtype=np.int32)
                    try:
                        pred = executar_prog(prog, ti, ctx)
                        if not np.array_equal(pred, to):
                            return False
                    except Exception:
                        return False
                return True

            ok1 = _testa_palpite(palpites[0])
            ok2 = ok1 or (len(palpites) > 1 and _testa_palpite(palpites[1]))
            if ok1:
                p1_res[tid] = (res["evals"], ms, formatar_prog(palpites[0]))
            if ok2:
                prog_win = palpites[0] if ok1 else palpites[1]
                p2_res[tid] = (res["evals"], ms, formatar_prog(prog_win))
                tag_p = "P@1" if ok1 else "P@2"
                print(f"[{idx:03d}/{len(tarefas)}] [ARC/{tid}] OK {tag_p} | {ms:5.1f} ms | Ev:{res['evals']:3d} | `{formatar_prog(prog_win)}`", flush=True)
            else:
                fp += 1

    if permitir_aprender:
        mem["passadas"] += 1
    dur = time.perf_counter() - t0_all
    print(f"[{label}] Pass@1: {len(p1_res)}/{len(tarefas)} ({len(p1_res)/len(tarefas)*100:5.1f}%) | Pass@2: {len(p2_res)}/{len(tarefas)} ({len(p2_res)/len(tarefas)*100:5.1f}%) | FP: {fp} | Tempo: {dur:.1f}s", flush=True)
    return {"p1": p1_res, "p2": p2_res, "sec": dur, "fp": fp}


def main():
    QRAG_Cls, Brain_Cls = carregar_motores_soberanos()
    print("=" * 98)
    print("MOTOR ARC-AGI-1 SOBERANO v2 (UNIFICADO + COMPOSICIONAL + SHADOW RAM)")
    print("=" * 98)
    tarefas_400 = carregar_tarefas(400)
    split_treino = tarefas_400[:300]
    split_cego = tarefas_400[300:400]

    brain = Brain_Cls()

    # 1. CONDICAO A: FRIA (300..399)
    mem_fria = {"bandit": {}, "pairs": {}, "macros": [], "passadas": 0}
    qrag_fria = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_fria.warmup()
    res_fria = executar_suite(brain, qrag_fria, mem_fria, split_cego, "CONDICAO A: MEA FRIA (300..399)", False, max_evals=140)

    # 2. TREINO AUTONOMO (000..299) + DREAMING
    mem_tr = {"bandit": {}, "pairs": {}, "macros": [], "passadas": 0}
    qrag_tr = QRAG_Cls(memory_file=None, n_qubits=64)
    qrag_tr.warmup()
    executar_suite(brain, qrag_tr, mem_tr, split_treino, "TREINO AUTONOMO (000..299)", True, max_evals=140)
    n_sonhos = dreaming_soberano(qrag_tr, mem_tr, n_sonhos=80)
    print(f"\n[DREAMING] +{n_sonhos} sinteses | Macros: {len(mem_tr['macros'])} | Q-RAG ativos: {int(np.sum(qrag_tr._active[:qrag_tr._n_docs]))}", flush=True)

    # 3. CONDICAO B: TREINADA (300..399)
    res_tr = executar_suite(brain, qrag_tr, mem_tr, split_cego, "CONDICAO B: MEA TREINADA (300..399)", False, max_evals=140)

    rf, rt = res_fria["p2"], res_tr["p2"]
    comuns = sorted(set(rf.keys()) & set(rt.keys()))

    print("\n" + "=" * 98)
    print("RELATORIO FINAL ARC-AGI-1 v2 — SPLIT CEGO (300..399)")
    print("=" * 98)
    print(f"Fria     -> Pass@1: {len(res_fria['p1']):2d}/100 | Pass@2: {len(rf):2d}/100 ({len(rf):.1f}%)")
    print(f"Treinada -> Pass@1: {len(res_tr['p1']):2d}/100 | Pass@2: {len(rt):2d}/100 ({len(rt):.1f}%)")
    if comuns:
        ev_f = [rf[t][0] for t in comuns]
        ev_t = [rt[t][0] for t in comuns]
        econ = (1.0 - (sum(ev_t) / max(1, sum(ev_f)))) * 100.0
        print(f"Eficiencia nas {len(comuns)} comuns: Fria media={np.mean(ev_f):.1f} Ev | Treinada media={np.mean(ev_t):.1f} Ev | Economia: {econ:+.1f}%")
    novas = sorted(set(rt.keys()) - set(rf.keys()))
    if novas:
        print(f"Ineditas ganhas com treino ({len(novas)}): {', '.join(novas)}")
    print("=" * 98)


if __name__ == "__main__":
    main()
