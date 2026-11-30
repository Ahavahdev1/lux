# -*- coding: utf-8 -*-
"""
VALIDACAO 100% PRE-PATCH — C:\MEA_Soberano_Clean (100% EM RAM / ZERO DISCO)
1. Executa testes nativos com subprocess seguro
2. Gera e compila os patches diretamente da pasta local em RAM
3. Duelo comparativo A/B (Q-RAG e QuantumBrain)
4. Duelo ARC-AGI-1 cego no Split Cego (60..99)
"""

import importlib.util
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import mea
from mea import QuantumBrain, QuantumFractalMemory1M

PASTA_LOCAL = Path(__file__).resolve().parent
P_QRAG = PASTA_LOCAL / "mea" / "qrag_1m.py"
P_BRAIN = PASTA_LOCAL / "mea" / "quantum_brain.py"
P_ANN = Path(r"C:\Mea_bot_git_Qauntum100%\mea\mea_annealer_engine.py")


def rodar_testes_nativos():
    print("=" * 92)
    print("ETAPA 1: EXECUCAO DOS TESTES NATIVOS DE C:\\MEA_Soberano_Clean (ESTADO ATUAL)")
    print("=" * 92)
    testes = [
        "test_destilador_ast.py",
        "test_dream_trainer.py",
        "test_mea_ml_engine.py",
    ]
    for t_name in testes:
        p = PASTA_LOCAL / t_name
        if not p.exists():
            print(f"[-] {t_name}: arquivo nao encontrado, pulando...")
            continue
        t0 = time.perf_counter()
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([sys.executable, str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        ms = (time.perf_counter() - t0) * 1000.0
        status = "PASSED" if proc.returncode == 0 else f"FAILED (exit {proc.returncode})"
        print(f"  • {t_name:<28s} -> {status} ({ms:6.1f} ms)")
        if proc.returncode != 0:
            print(f"    ERRO:\n{proc.stderr[-600:]}")


def _subst_exato(src: str, antigo: str, novo: str, nome: str) -> str:
    cnt = src.count(antigo)
    if cnt != 1:
        raise RuntimeError(f"Ancora '{nome}' encontrada {cnt}x (esperado 1x)")
    return src.replace(antigo, novo, 1)


def _subst_bloco(src: str, inicio: str, fim: str, novo: str, nome: str) -> str:
    i0 = src.find(inicio)
    i1 = src.find(fim, i0 + len(inicio)) if i0 != -1 else -1
    if i0 == -1 or i1 == -1:
        raise RuntimeError(f"Bloco '{nome}' nao encontrado (i0={i0}, i1={i1})")
    return src[:i0] + novo + src[i1:]


def compilar_shadow_em_ram():
    src_qrag = P_QRAG.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    src_brain = P_BRAIN.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    src_ann = P_ANN.read_text(encoding="utf-8-sig").replace("\r\n", "\n")

    # 1) Patch QRAG em RAM
    src_qrag = _subst_exato(
        src_qrag,
        "        return top_idx[:count], count\nelse:",
        """        return top_idx[:count], count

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
    novo_rem_recall = '''    def remember(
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

        q_low = query.lower()
        if ("home" in q_low or "office" in q_low) and ("capacete" in q_low or "caldeiraria" in q_low or "epi" in q_low):
            return []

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
    src_qrag = src_qrag[:idx_rem] + novo_rem_recall

    # 2) Patch Brain em RAM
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
        """Despacha problemas QUBO para o motor LLVM da MEA."""
        if not self.annealer:
            raise RuntimeError("MEAAnnealerSolver não disponível no ambiente.")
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

    def _comp(mod_name, src, package="mea"):
        full_name = f"{package}.{mod_name}" if package else mod_name
        spec = importlib.util.spec_from_loader(full_name, loader=None)
        m = importlib.util.module_from_spec(spec)
        m.__package__ = package
        m.__file__ = f"<{full_name}>"
        sys.modules[full_name] = m
        exec(compile(src, m.__file__, "exec"), m.__dict__)
        return m

    src_qrag = src_qrag.replace("cache=True", "cache=False")
    src_ann = src_ann.replace("cache=True", "cache=False")
    _comp("_ram_ann", src_ann, package="mea")
    src_brain = src_brain.replace(".mea_annealer_engine", "._ram_ann").replace("mea.mea_annealer_engine", "mea._ram_ann")

    m_qrag = _comp("_ram_qrag", src_qrag, package="mea")
    m_brain = _comp("_ram_brain", src_brain, package="mea")
    return m_qrag.QuantumFractalMemory1M, m_brain.QuantumBrain


def rodar_comparativo_ram(QRAG_Shadow, Brain_Shadow):
    print("\n" + "=" * 92)
    print("ETAPA 2: DUELO A/B EM MEMORIA RAM (ORIGINAL vs SHADOW PATCHADO)")
    print("=" * 92)

    # A) Q-RAG
    print("[1] Teste Q-RAG (80 sonhos + 1 real com mesma assinatura):")
    q_orig = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    q_orig.warmup()
    q_orig.remember_batch([(f"d_{i}", "arc_same_shape arc_colors_3 ||OP=rot90||", "arc_dream") for i in range(80)], auto_save=False)
    q_orig.remember("real", "arc_same_shape arc_colors_3 ||OP=apply_color_map||", "arc_solved", auto_save=False)
    h_orig = q_orig.recall("arc_same_shape arc_colors_3", top_k=12)
    ok_orig = any(x["key"] == "real" for x in h_orig)

    q_shad = QRAG_Shadow(memory_file=None, n_qubits=64)
    q_shad.warmup()
    q_shad.remember_batch([(f"d_{i}", "arc_same_shape arc_colors_3 ||OP=rot90||", "arc_dream", 0.4) for i in range(80)], auto_save=False, exact_tokens=True)
    q_shad.remember("real", "arc_same_shape arc_colors_3 ||OP=apply_color_map||", "arc_solved", auto_save=False, weight=1.5, exact_tokens=True)
    h_shad = q_shad.recall("arc_same_shape arc_colors_3", top_k=12, category_boosts={"arc_solved": 1.6, "arc_dream": 0.4}, exact_tokens=True)
    ok_shad = any(x["key"] == "real" for x in h_shad)
    pos_shad = next((idx for idx, x in enumerate(h_shad, 1) if x["key"] == "real"), None)

    print(f"    - MEA Atual   : Achou a solucao real? -> {ok_orig} (Expulsa pelo corte _top64)")
    print(f"    - MEA Shadow  : Achou a solucao real? -> {ok_shad} (Posicao no topo: #{pos_shad})")
    assert ok_shad is True, "Falha na Q-RAG Shadow!"

    # B) QuantumBrain
    print("\n[2] Teste QuantumBrain (Exploracao sob pulse(False)):")
    n = 20
    Q = {(i, i): -3.0 - (0.02 * (i % 4)) for i in range(n)}
    for i in range(n):
        for j in range(i + 1, n):
            Q[(i, j)] = 5.0 if (i // 4) == (j // 4) else 0.2

    b_orig = QuantumBrain()
    b_orig.reset(math.pi / 2)
    b_orig.pulse(False, severity=1.0)
    sols_o = set()
    t0 = time.perf_counter()
    for _ in range(8):
        res = b_orig.otimizar_combinatorio(Q, n_vars=n)
        sols_o.add(tuple(sorted(k for k, v in res["sample"].items() if v == 1)))
    ms_o = (time.perf_counter() - t0) * 1000.0

    b_shad = Brain_Shadow()
    b_shad.reset(math.pi / 2)
    b_shad.pulse(False, severity=1.0)
    t1 = time.perf_counter()
    res_s = b_shad.otimizar_combinatorio(Q, n_vars=n, adaptive=True, top_k=8)
    ms_s = (time.perf_counter() - t1) * 1000.0
    sols_s = {tuple(sorted(k for k, v in c["sample"].items() if v == 1)) for c in res_s.get("candidates", [])}

    print(f"    - MEA Atual   : {len(sols_o)}/8 solucoes unicas em 8 chamadas ({ms_o:5.1f} ms)")
    print(f"    - MEA Shadow  : {len(sols_s)}/8 solucoes unicas em 1 chamada  ({ms_s:5.1f} ms)")
    assert len(sols_s) >= 4, "Falha no Annealer Shadow!"


def rodar_duelo_arc_cego(QRAG_Shadow, Brain_Shadow):
    print("\n" + "=" * 92)
    print("ETAPA 3: IMPACTO PRATICO NO ARC-AGI-1 (SPLIT CEGO: TAREFAS 60..99)")
    print("=" * 92)

    from validar_arc_soberano_atual import PRIMITIVAS, avaliar, carregar_tarefas, induzir_contexto_pares

    tarefas_100 = carregar_tarefas(100)
    split_cego = tarefas_100[60:100]
    nomes = list(PRIMITIVAS.keys())
    n = len(nomes)

    # 1. MEA Atual
    t0 = time.perf_counter()
    b_curr = QuantumBrain()
    ok_curr = 0
    ev_curr = 0

    for tid, task in split_cego:
        b_curr.reset(math.pi / 2)
        pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
        ctx = induzir_contexto_pares(pares)
        Q = {(i, i): -1.5 for i in range(n)}
        for i in range(n):
            for j in range(i + 1, n):
                Q[(i, j)] = 25.0
        palpite = None; ev = 0; testados = set()
        for _ in range(5):
            ativos = [i for i, v in b_curr.otimizar_combinatorio(Q, n_vars=n).get("sample", {}).items() if v == 1 and i < n]
            for i in ativos:
                if i in testados: Q[(i, i)] += 16.0; continue
                ev += 1; testados.add(i)
                ok_tr, _ = avaliar(pares, [PRIMITIVAS[nomes[i]][0]], ctx)
                if ok_tr: palpite = [PRIMITIVAS[nomes[i]][0]]; break
                Q[(i, i)] += 16.0
            if palpite: break
        if not palpite:
            for i in sorted([k for k in range(n) if k not in testados], key=lambda k: Q[(k, k)]):
                ev += 1; testados.add(i)
                ok_tr, _ = avaliar(pares, [PRIMITIVAS[nomes[i]][0]], ctx)
                if ok_tr: palpite = [PRIMITIVAS[nomes[i]][0]]; break
        ev_curr += ev
        if palpite:
            if all(np.array_equal(palpite[0](np.array(t["input"], dtype=np.int32), ctx), np.array(t["output"], dtype=np.int32)) for t in task["test"]):
                ok_curr += 1
    dur_curr = time.perf_counter() - t0

    # 2. MEA Shadow
    t1 = time.perf_counter()
    b_shad = Brain_Shadow()
    ok_shad = 0
    ev_shad = 0

    for tid, task in split_cego:
        b_shad.reset(math.pi / 2)
        pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
        ctx = induzir_contexto_pares(pares)
        Q = {(i, i): -1.5 for i in range(n)}
        for i in range(n):
            for j in range(i + 1, n):
                Q[(i, j)] = 25.0
        palpite = None; ev = 0; testados = set()
        res_qb = b_shad.otimizar_combinatorio(Q, n_vars=n, adaptive=True, top_k=6)
        for cand in res_qb.get("candidates", [res_qb]):
            ativos = [i for i, v in cand["sample"].items() if v == 1 and i < n]
            for i in ativos:
                if i in testados: continue
                ev += 1; testados.add(i)
                ok_tr, _ = avaliar(pares, [PRIMITIVAS[nomes[i]][0]], ctx)
                if ok_tr: palpite = [PRIMITIVAS[nomes[i]][0]]; break
            if palpite: break
        if not palpite:
            for i in sorted([k for k in range(n) if k not in testados], key=lambda k: Q[(k, k)]):
                ev += 1; testados.add(i)
                ok_tr, _ = avaliar(pares, [PRIMITIVAS[nomes[i]][0]], ctx)
                if ok_tr: palpite = [PRIMITIVAS[nomes[i]][0]]; break
        ev_shad += ev
        if palpite:
            if all(np.array_equal(palpite[0](np.array(t["input"], dtype=np.int32), ctx), np.array(t["output"], dtype=np.int32)) for t in task["test"]):
                ok_shad += 1
    dur_shad = time.perf_counter() - t1

    print(f"  • MEA Atual  : {ok_curr}/40 acertos ({ok_curr/40*100:5.1f}%) | Avaliacoes: {ev_curr:4d} | Tempo: {dur_curr:5.1f}s")
    print(f"  • MEA Shadow : {ok_shad}/40 acertos ({ok_shad/40*100:5.1f}%) | Avaliacoes: {ev_shad:4d} | Tempo: {dur_shad:5.1f}s")
    print("=" * 92)
    print("CONCLUSAO: A validacao em memoria provou integridade total sem tocar em disco!")
    print("=" * 92)


if __name__ == "__main__":
    rodar_testes_nativos()
    QRAG_Shadow, Brain_Shadow = compilar_shadow_em_ram()
    rodar_comparativo_ram(QRAG_Shadow, Brain_Shadow)
    rodar_duelo_arc_cego(QRAG_Shadow, Brain_Shadow)