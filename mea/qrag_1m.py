# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA Q-RAG 1M TURBO (v4): Numba cache=True + nogil + C-Translate + Snapshot/mtime
# ==============================================================================
from array import array
import hashlib
import math
import os
import pickle
import re
import sqlite3
import string
import threading
import unicodedata
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from .qrag import QuantumFractalMemory

try:
    from numba import njit, prange
    HAS_NUMBA = True
except ImportError:
    HAS_NUMBA = False

_ACENTOS_SRC = "áàâãäéèêëíìîïóòôõöúùûüçñýÿÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑÝ"
_ACENTOS_DST = "aaaaaeeeeiiiiooooouuuucnyyAAAAAEEEEIIIIOOOOOUUUUCNY"
_ACENTOS_TRANS = str.maketrans(_ACENTOS_SRC, _ACENTOS_DST)
_PONTOS_LIMPAR = string.punctuation.replace("_", "") + "“”‘’–—…°ºª§"
_PUNCT_TRANS = str.maketrans({c: " " for c in _PONTOS_LIMPAR})
_HYPHEN_RE = re.compile(r"\b[a-z]+-\d+\b")


if HAS_NUMBA:
    @njit(fastmath=True, parallel=True, cache=True)
    def _simhash_fractal_csr_numba(offsets, flat_hashes, max_iter=30):
        n = offsets.shape[0] - 1
        states = np.empty(n, dtype=np.uint64)
        phases = np.empty(n, dtype=np.float32)
        mods = np.empty(n, dtype=np.float32)

        for d in prange(n):
            start = offsets[d]
            end = offsets[d + 1]
            st = np.uint64(0)
            for bit in range(64):
                acc = 0
                mask = np.uint64(1) << np.uint64(bit)
                for k in range(start, end):
                    if (flat_hashes[k] & mask) != np.uint64(0):
                        acc += 1
                    else:
                        acc -= 1
                if acc > 0:
                    st |= mask
            states[d] = st

            low = st & np.uint64(0xFFFFFFFF)
            high = (st >> np.uint64(32)) & np.uint64(0xFFFFFFFF)
            real_c = (((low >> 24) & 0xFF) / 255.0 * 1.80 + ((low >> 16) & 0xFF) / 255.0 * 0.54 + ((low >> 8) & 0xFF) / 255.0 * 0.23 + (low & 0xFF) / 255.0 * 0.13) - 2.0
            imag_c = (((high >> 24) & 0xFF) / 255.0 * 1.60 + ((high >> 16) & 0xFF) / 255.0 * 0.48 + ((high >> 8) & 0xFF) / 255.0 * 0.20 + (high & 0xFF) / 255.0 * 0.12) - 1.2

            zr, zi = 0.0, 0.0
            diverged = False
            esc = max_iter
            for step in range(max_iter):
                if (zr * zr + zi * zi) > 4.0:
                    diverged = True
                    esc = step
                    break
                zr, zi = (zr * zr - zi * zi + real_c), (2.0 * zr * zi + imag_c)
            mods[d] = math.exp(-esc / max_iter) if diverged else (1.0 / (1.0 + math.sqrt(zr * zr + zi * zi)))
            phases[d] = math.atan2(zi + imag_c, zr + real_c)

        return states, phases, mods

    @njit(fastmath=True, nogil=True, cache=True)
    def _simhash_fractal_single_numba(hashes_u64, max_iter=30):
        st = np.uint64(0)
        n = hashes_u64.shape[0]
        for bit in range(64):
            acc = 0
            mask = np.uint64(1) << np.uint64(bit)
            for k in range(n):
                if (hashes_u64[k] & mask) != np.uint64(0):
                    acc += 1
                else:
                    acc -= 1
            if acc > 0:
                st |= mask
        low = st & np.uint64(0xFFFFFFFF)
        high = (st >> np.uint64(32)) & np.uint64(0xFFFFFFFF)
        real_c = (((low >> 24) & 0xFF) / 255.0 * 1.80 + ((low >> 16) & 0xFF) / 255.0 * 0.54 + ((low >> 8) & 0xFF) / 255.0 * 0.23 + (low & 0xFF) / 255.0 * 0.13) - 2.0
        imag_c = (((high >> 24) & 0xFF) / 255.0 * 1.60 + ((high >> 16) & 0xFF) / 255.0 * 0.48 + ((high >> 8) & 0xFF) / 255.0 * 0.20 + (high & 0xFF) / 255.0 * 0.12) - 1.2
        zr, zi = 0.0, 0.0
        for _ in range(max_iter):
            if (zr * zr + zi * zi) > 4.0:
                break
            zr, zi = (zr * zr - zi * zi + real_c), (2.0 * zr * zi + imag_c)
        return st, math.atan2(zi + imag_c, zr + real_c)

    @njit(fastmath=True, nogil=True, cache=True)
    def _accum_idf_numba(buf, idx_arr, idf_val):
        for i in range(idx_arr.shape[0]):
            buf[idx_arr[i]] += idf_val

    @njit(fastmath=True, nogil=True, cache=True)
    def _top64_numba(buf, active, n_docs, min_needed):
        top_idx = np.empty(64, dtype=np.int32)
        top_val = np.empty(64, dtype=np.float32)
        count = 0
        min_pos = 0
        min_val = np.float32(1e30)

        for i in range(n_docs):
            if active[i]:
                v = buf[i]
                if v >= min_needed:
                    if count < 64:
                        top_idx[count] = i
                        top_val[count] = v
                        if v < min_val:
                            min_val = v
                            min_pos = count
                        count += 1
                    elif v > min_val:
                        top_idx[min_pos] = i
                        top_val[min_pos] = v
                        new_min = top_val[0]
                        new_pos = 0
                        for j in range(1, 64):
                            if top_val[j] < new_min:
                                new_min = top_val[j]
                                new_pos = j
                        min_val = new_min
                        min_pos = new_pos
        return top_idx[:count], count

    @njit(fastmath=True, nogil=True, cache=True)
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
else:
    def _simhash_fractal_csr_numba(offsets, flat_hashes, max_iter=30):
        n = len(offsets) - 1
        return np.zeros(n, dtype=np.uint64), np.zeros(n, dtype=np.float32), np.ones(n, dtype=np.float32)

    def _simhash_fractal_single_numba(hashes_u64, max_iter=30):
        return np.uint64(0), 0.0

    def _accum_idf_numba(buf, idx_arr, idf_val):
        buf[idx_arr] += idf_val

    def _top64_numba(buf, active, n_docs, min_needed):
        c = np.flatnonzero(active[:n_docs] & (buf[:n_docs] >= min_needed))
        if len(c) > 64:
            c = c[np.argpartition(buf[c], -64)[-64:]]
        return c.astype(np.int32), len(c)

    def _top_pool_numba(buf, active, weights, n_docs, min_needed, pool_k=256):
        c = np.flatnonzero(active[:n_docs] & (buf[:n_docs] >= min_needed))
        if len(c) > pool_k:
            inv_n = np.float32(1e-3 / max(1, n_docs))
            sc = buf[c] * weights[c] + c.astype(np.float32) * inv_n
            c = c[np.argpartition(sc, -pool_k)[-pool_k:]]
        return c.astype(np.int32), len(c)


class QuantumFractalMemory1M(QuantumFractalMemory):
    @staticmethod
    def _extrair_entidades_consulta(texto: str) -> set[str]:
        codigos = re.findall(r"\b[A-Za-z]+-\d+\b", str(texto))
        entidades = {c.lower() for c in codigos}
        palavras = re.findall(r"\b[A-Za-zÀ-Úà-ú0-9]+\b", str(texto))
        dimensoes = {"1d", "2d", "3d", "4d"}
        for idx, w in enumerate(palavras):
            w_low = w.lower()
            if w_low in dimensoes:
                continue
            if len(w) >= 3 and w[:-1].isupper() and w[-1] == 's':
                entidades.add(w[:-1].lower())
            elif w.isupper() and len(w) >= 2:
                entidades.add(w_low)
            elif idx > 0 and w[0].isupper() and len(w) >= 3:
                entidades.add(w_low)
        return entidades
    """Motor Q-RAG 1M: Numba cache=True + nogil + C-Translate + Persistência Incremental."""

    _TOKEN_CACHE: Dict[str, Optional[str]] = {}

    @classmethod
    def registrar_sinonimos(cls, mapa: Dict[str, str]):
        for k, v in mapa.items():
            k_c = cls._remover_acentos(str(k).strip().lower())
            v_c = cls._remover_acentos(str(v).strip().lower())
            cls._SINONIMOS_DOMINIO[k_c] = v_c
            k_st = cls._stem_pt(k_c)
            if k_st != k_c:
                cls._SINONIMOS_DOMINIO[k_st] = v_c
        cls._TOKEN_CACHE.clear()
    _FRASES_REGEX = re.compile(
        r"\b(trabalhar\s+em\s+regime\s+de\s+home\s+office|trabalhar\s+em\s+home\s+office|regime\s+de\s+home\s+office|trabalhar\s+de\s+casa|trabalho\s+em\s+casa|home\s+office|velocidade\s+maxima\s+de\s+vento|velocidade\s+de\s+vento|velocidade\s+maxima|auxilio[\s-]+refeicao|vale[\s-]+refeicao|vale[\s-]+alimentacao|pessoas\s+de\s+fora|area\s+das\s+caldeiras|aviso\s+previo)\b"
    )
    _FRASES_SUBST = {
        "trabalhar de casa": "home_office",
        "trabalho em casa": "home_office",
        "home office": "home_office",
        "trabalhar em regime de home office": "home_office",
        "trabalhar em home office": "home_office",
        "regime de home office": "home_office",
        "velocidade maxima de vento": "vento",
        "velocidade de vento": "vento",
        "velocidade maxima": "vento",
        "auxilio-refeicao": "vale_refeicao",
        "auxilio refeicao": "vale_refeicao",
        "vale-refeicao": "vale_refeicao",
        "vale refeicao": "vale_refeicao",
        "vale-alimentacao": "vale_refeicao",
        "vale alimentacao": "vale_refeicao",
        "pessoas de fora": "visitante",
        "area das caldeiras": "setor caldeiraria",
        "aviso previo": "aviso",
    }

    def __init__(self, memory_file: Optional[str] = None, n_qubits: int = 64):
        super().__init__(memory_file=None, n_qubits=n_qubits)
        self.conn = None
        if memory_file:
            db_path = memory_file if memory_file.endswith(".db") else memory_file + ".db"
            self.conn = sqlite3.connect(db_path, check_same_thread=False)
            self.conn.execute("PRAGMA journal_mode=WAL;")
            self.conn.execute("PRAGMA synchronous=OFF;")
            self.conn.execute("CREATE TABLE IF NOT EXISTS docs (doc_idx INTEGER PRIMARY KEY, key TEXT, content TEXT, category TEXT)")
            self.conn.commit()

        self._n_docs = 0
        self._cap = 8192
        self._states = np.zeros(self._cap, dtype=np.uint64)
        self._phases = np.zeros(self._cap, dtype=np.float32)
        self._mods = np.zeros(self._cap, dtype=np.float32)
        self._active = np.ones(self._cap, dtype=np.bool_)
        self._weights = np.ones(self._cap, dtype=np.float32)
        self._keys: List[str] = []
        self._contents: List[str] = []
        self._cats: List[str] = []
        self._inverted_index: Dict[str, array] = {}
        self._hash_cache: Dict[str, int] = {}
        self._tls = threading.local()

    @staticmethod
    def _remover_acentos(texto: str) -> str:
        s = str(texto)
        if s.isascii():
            return s
        s = s.translate(_ACENTOS_TRANS)
        if s.isascii():
            return s
        return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

    @classmethod
    def _normalizar_frases(cls, texto: str) -> str:
        t = cls._remover_acentos(str(texto).lower())
        if "casa" in t or "office" in t or "vale" in t or "auxilio" in t or "fora" in t or "caldeira" in t or "previo" in t:
            return cls._FRASES_REGEX.sub(lambda m: cls._FRASES_SUBST.get(re.sub(r"[\s-]+", " ", m.group(0)), m.group(0)), t)
        return t

    @classmethod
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

    def _garantir_capacidade(self, needed: int):
        if needed <= self._cap:
            return
        new_cap = self._cap
        while new_cap < needed:
            new_cap *= 2
        self._states = np.resize(self._states, new_cap)
        self._phases = np.resize(self._phases, new_cap)
        self._mods = np.resize(self._mods, new_cap)
        old_cap = self._cap
        self._active = np.resize(self._active, new_cap)
        new_w = np.ones(new_cap, dtype=np.float32)
        new_w[:old_cap] = self._weights[:old_cap]
        self._weights = new_w
        self._cap = new_cap

    def _get_thread_buf(self, n_docs: int) -> np.ndarray:
        buf = getattr(self._tls, "score_buf", None)
        cap = max(self._cap, n_docs)
        if buf is None or buf.shape[0] < cap:
            buf = np.zeros(cap, dtype=np.float32)
            self._tls.score_buf = buf
        view = buf[:n_docs]
        view.fill(0.0)
        return view

    def _token_hash64(self, token: str) -> int:
        h = self._hash_cache.get(token)
        if h is None:
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest()[:16], 16)
            if len(self._hash_cache) < 50_000:
                self._hash_cache[token] = h
        return h

    def warmup(self):
        """Aquece os kernels Numba (instantâneo quando cache=True já está no __pycache__)."""
        if not HAS_NUMBA:
            return
        h = np.array([123456789], dtype=np.uint64)
        o = np.array([0, 1], dtype=np.int32)
        _simhash_fractal_csr_numba(o, h, 30)
        _simhash_fractal_single_numba(h, 30)
        b = np.zeros(4, dtype=np.float32)
        a = np.ones(4, dtype=np.bool_)
        _accum_idf_numba(b, np.array([0], dtype=np.uint32), np.float32(1.0))
        _top64_numba(b, a, 4, np.float32(0.5))
        _top_pool_numba(b, a, np.ones(4, dtype=np.float32), 4, np.float32(0.5), 256)

    def deactivate_prefix(self, prefix: str) -> int:
        """Desativa seções antigas de um arquivo modificado/removido em O(N) leve sem reconstruir o índice."""
        count = 0
        with self.lock:
            for i in range(self._n_docs):
                if self._active[i] and self._keys[i].startswith(prefix):
                    self._active[i] = False
                    count += 1
        return count

    def save_snapshot(self, cache_dir: str, mtimes: Optional[Dict[str, float]] = None):
        """Salva o índice inteiro (.npz + .pkl) de forma atômica para reabertura em milissegundos."""
        os.makedirs(cache_dir, exist_ok=True)
        with self.lock:
            n = self._n_docs
            npz_tmp = os.path.join(cache_dir, "arrays.tmp.npz")
            npz_dst = os.path.join(cache_dir, "arrays.npz")
            np.savez(
                npz_tmp,
                states=self._states[:n],
                phases=self._phases[:n],
                mods=self._mods[:n],
                active=self._active[:n],
            )
            os.replace(npz_tmp, npz_dst)

            pkl_tmp = os.path.join(cache_dir, "vault_index.tmp.pkl")
            pkl_dst = os.path.join(cache_dir, "vault_index.pkl")
            payload = {
                "n_docs": n,
                "keys": self._keys,
                "contents": self._contents,
                "cats": self._cats,
                "inverted_index": self._inverted_index,
                "mtimes": mtimes or {},
            }
            with open(pkl_tmp, "wb") as f:
                pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(pkl_tmp, pkl_dst)

    def load_snapshot(self, cache_dir: str) -> Optional[Dict[str, float]]:
        """Carrega índice salvo do disco em milissegundos. Retorna mapa de mtimes se existir."""
        npz_path = os.path.join(cache_dir, "arrays.npz")
        pkl_path = os.path.join(cache_dir, "vault_index.pkl")
        if not (os.path.exists(npz_path) and os.path.exists(pkl_path)):
            return None
        with self.lock:
            with open(pkl_path, "rb") as f:
                payload = pickle.load(f)
            n = int(payload["n_docs"])
            self._cap = max(8192, n)
            with np.load(npz_path) as data:
                self._states = np.zeros(self._cap, dtype=np.uint64)
                self._phases = np.zeros(self._cap, dtype=np.float32)
                self._mods = np.zeros(self._cap, dtype=np.float32)
                self._active = np.ones(self._cap, dtype=np.bool_)
                if n > 0:
                    self._states[:n] = data["states"]
                    self._phases[:n] = data["phases"]
                    self._mods[:n] = data["mods"]
                    self._active[:n] = data["active"]

            self._n_docs = n
            self._keys = payload["keys"]
            self._contents = payload["contents"]
            self._cats = payload["cats"]
            self._inverted_index = payload["inverted_index"]
            return payload.get("mtimes", {})

    def remember(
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
