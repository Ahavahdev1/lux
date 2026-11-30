# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA Q-RAG v9.2.0 (SOBERANA): QUANTUM FRACTAL ASSOCIATIVE MEMORY & AUDIT ENGINE
#  100% Python Nativo (Zero HF / Zero LLM) | Índice Invertido + Ontologia PT-BR + IDF
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import cmath
import hashlib
import json
import math
import os
import re
import sys
import time
import threading
import unicodedata
from typing import Any, Dict, List, Tuple, Optional, Callable

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
try:
    from mea.fractal import FractalQuantumCompressor
except ImportError:
    from .fractal import FractalQuantumCompressor


class QuantumFractalMemory:
    """Motor de Memória Associativa Soberana (Q-RAG) com Índice Invertido, Ontologia PT-BR e Auditoria."""

    def __init__(
        self,
        memory_file: Optional[str] = "mea_quantum_vault_global.json",
        n_qubits: int = 64,
    ):
        self.memory_file = memory_file
        self.n_qubits = n_qubits
        self.compressor = FractalQuantumCompressor(
            n_qubits=n_qubits, max_iter=30
        )
        self.vault: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()

        self._doc_cache: Dict[str, Dict[str, Any]] = {}
        self._inverted_index: Dict[str, set] = {}
        self._doc_freq: Dict[str, int] = {}

        self.TERMOS_NEGACAO = {
            "não", "nao", "negou", "desmentiu", "falso", "inveridico",
            "inverídico", "recusou", "nunca", "jamais", "contestou", "rejeitou", "negado", "negada"
        }
        self.load_vault()

    _STOPWORDS_PT = {
    "estao", "esta", "estavam", "estava", "esteve", "estiver", "quais", "quaisquer", 
        "para", "com", "sem", "sob", "sobre", "entre", "por", "pelo", "pela",
        "uma", "uns", "umas", "este", "esse", "esta", "isso", "isto", "aquele",
        "que", "quem", "qual", "quais", "como", "onde", "quando", "quanto", "quanta",
        "dos", "das", "nos", "nas", "aos", "foi", "ser", "sao", "tem", "seu", "sua",
        "meu", "minha", "tudo", "cada", "mais", "muito", "dela", "dele", "toda",
        "todas", "todo", "todos", "inteiro", "inteira", "pode", "podem", "apenas", "somente", "qualquer",
        "exigido", "exigida", "preciso", "precisa", "faz", "ganha", "posso", "deve",
        "devido", "devida", "possui", "possuem", "acima", "abaixo", "no", "na",
        "do", "da", "em", "de", "ao", "ou", "se", "sim", "nao",
        "antes", "depois", "perto", "longe", "usar", "usando", "primeiro", "primeira",
        "tempo"
    }

    _SIGLAS_CURTAS_VALIDAS = {"ti", "rh", "pj", "vr", "va", "vt", "clt"}

    _SINONIMOS_DOMINIO = {
        "medicacao": "medicacao_antibiotico",
        "antibiotico": "medicacao_antibiotico",
        "remedio": "medicacao_antibiotico",
        "droga": "medicacao_antibiotico",
        "vr": "vale_refeicao",
        "refeicao": "vale_refeicao",
        "requisito": "exige",
        "settingsmodal": "arquitetura",
        "pilares": "arquitetura",
                "requisitos": "exige",
        "suportada": "opera",
        "suportado": "opera",
        "gatilho": "gatilhos_condicionais",
        "gatilhos": "gatilhos_condicionais",
        "alimentacao": "vale_refeicao",
        "vale": "vale_refeicao",
        "emprestimo": "credito",
        "financiamento": "credito",
        "juros": "taxa",
        "drone": "sentinel",
        "aeronave": "sentinel",
        "cancelar": "rescisao",
        "cancelamento": "rescisao",
        "rescindir": "rescisao",
        "encerramento": "rescisao",
        "acordo": "contrato",
        "remoto": "home_office",
        "teletrabalho": "home_office",
        "teto": "limite_teto",
        "maximo": "limite_teto",
        "maxima": "limite_teto",
        "limite": "limite_teto",
        "preco": "valor_monetario",
        "valor": "valor_monetario",
        "custo": "valor_monetario",
        "cobrar": "valor_monetario",
        "cobra": "valor_monetario",
        "unidade": "item_unidade",
        "unidades": "item_unidade",
        "item": "item_unidade",
        "itens": "item_unidade",
        "bota": "calcado_epi",
        "botas": "calcado_epi",
        "calcado": "calcado_epi",
        "calcados": "calcado_epi",
        "sapato": "calcado_epi",
        "sapatos": "calcado_epi",
        "epi": "protecao_epi",
        "protecao": "protecao_epi",
        "caldeira": "caldeiraria",
        "caldeiras": "caldeiraria",
        "caldeiraria": "caldeiraria",
        "previo": "aviso",
        "previa": "aviso",
        "antecedencia": "aviso",
        "notificar": "aviso",
    }

    _EXPANSOES_FRASES = [
        (r"\btrabalhar\s+de\s+casa\b", "home_office"),
        (r"\btrabalho\s+em\s+casa\b", "home_office"),
        (r"\bhome\s+office\b", "home_office"),
        (r"\bauxilio[\s-]+refeicao\b", "vale_refeicao"),
        (r"\bvale[\s-]+refeicao\b", "vale_refeicao"),
        (r"\bvale[\s-]+alimentacao\b", "vale_refeicao"),
        (r"\bpessoas\s+de\s+fora\b", "visitante"),
        (r"\barea\s+das\s+caldeiras\b", "setor caldeiraria"),
        (r"\baviso\s+previo\b", "aviso"),
    ]

    @staticmethod
    def _remover_acentos(texto: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", str(texto)) if unicodedata.category(c) != "Mn")

    @staticmethod
    def _stem_pt(palavra: str) -> str:
        if len(palavra) <= 3 or "_" in palavra:
            return palavra
        sufixos = (
            "arios", "arias", "ario", "aria", "acoes", "acao", "antes", "ante",
            "mento", "mente", "ores", "or", "ando", "endo", "indo", "ados", "idas",
            "ado", "ido", "ais", "eis", "ois", "es", "ar", "er", "ir", "as", "os", "a", "o", "s"
        )
        for suf in sufixos:
            min_len = 3 if suf in ("es", "s", "or") else 4
            if palavra.endswith(suf) and len(palavra) - len(suf) >= min_len:
                return palavra[: -len(suf)]
        return palavra

    @classmethod
    def _normalizar_frases(cls, texto: str) -> str:
        t = cls._remover_acentos(str(texto).lower())
        for padrao, subst in cls._EXPANSOES_FRASES:
            t = re.sub(padrao, f" {subst} ", t)
        return t

    @classmethod
    def _extrair_palavras(cls, texto: str) -> set[str]:
        texto_limpo = cls._normalizar_frases(texto)
        codigos = re.findall(r"\b[a-z]+-\d+\b", texto_limpo)
        palavras_puras = re.findall(r"\w+", texto_limpo)
        res = {
            w for w in palavras_puras
            if w not in cls._STOPWORDS_PT and (len(w) > 2 or w in cls._SIGLAS_CURTAS_VALIDAS)
        }
        return res | set(codigos)

    @classmethod
    def _extrair_tokens(cls, texto: str) -> set[str]:
        palavras = cls._extrair_palavras(texto)
        tokens = set()
        for w in palavras:
            canon = cls._SINONIMOS_DOMINIO.get(w, w)
            tokens.add(cls._stem_pt(canon))
        return tokens

    @staticmethod
    def _extrair_entidades_consulta(texto: str) -> set[str]:
        codigos = re.findall(r"\b[A-Za-z]+-\d+\b", str(texto))
        entidades = {c.lower() for c in codigos}
        palavras = re.findall(r"\b[A-Za-zÀ-Úà-ú0-9]+\b", str(texto))
        for idx, w in enumerate(palavras):
            if w.isupper() and len(w) >= 2:
                entidades.add(w.lower())
            elif idx > 0 and w[0].isupper() and len(w) >= 3:
                entidades.add(w.lower())
        return entidades

    @staticmethod
    def _extrair_numeros_e_unidades(texto: str) -> set[tuple[float, str]]:
        mapa_unidades = {
            "%": "%",
            "mg": "mg", "g": "g", "kg": "kg",
            "km": "km", "m": "m", "metro": "m", "metros": "m",
            "hz": "hz", "ghz": "ghz",
            "gb": "gb", "mb": "mb", "tb": "tb",
            "usd": "usd", "brl": "brl", "r$": "brl", "real": "brl", "reais": "brl",
        }
        padrao = re.compile(
            r"(?i)(?<!\w)(r\$\s*)?(\d{1,3}(?:\.\d{3})+,\d+|\d{1,3}(?:,\d{3})+\.\d+|\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(%|mg|g|kg|km|metros|metro|m|hz|ghz|gb|mb|tb|usd|brl|reais|real|r\$)?(?=$|[\s,;:.!?)\]])"
        )
        encontrados = set()
        for prefixo, num_str, sufixo in padrao.findall(str(texto)):
            s = num_str.strip()
            if "," in s and "." in s:
                if s.rfind(",") > s.rfind("."):
                    s = s.replace(".", "").replace(",", ".")
                else:
                    s = s.replace(",", "")
            elif "," in s:
                s = s.replace(",", ".")
            elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
                s = s.replace(".", "")
            try:
                val = round(float(s), 6)
            except ValueError:
                continue
            un = ""
            if sufixo:
                un = mapa_unidades.get(sufixo.lower().strip(), sufixo.lower().strip())
            elif prefixo:
                un = "brl"
            encontrados.add((val, un))
        return encontrados

    @classmethod
    def extrair_numeros(cls, texto: str) -> set[str]:
        return {f"{v:g}{u}" for v, u in cls._extrair_numeros_e_unidades(texto)}

    @staticmethod
    def extrair_entidades(texto: str) -> set[str]:
        siglas = re.findall(r"(?<![A-Za-z])[A-Z]{2,}(?![A-Za-z])", str(texto))
        compostos = re.findall(r"\b[A-ZÀ-Ú][a-zà-ú]+(?:\s+(?:de|da|do|dos|das|e)\s+[A-ZÀ-Ú][a-zà-ú]+)*\b", str(texto))
        stopwords = {
            "de", "para", "com", "sem", "em", "no", "na", "nos", "nas", "do", "da", "dos", "das",
            "por", "pelo", "pela", "qual", "quais", "quem", "como", "quando", "quanto", "onde",
            "conforme", "segundo", "portanto", "assim", "entao", "então", "confirmado", "nao", "não", "sim",
            "informacao", "informação", "resposta", "a", "o", "as", "os", "um", "uma",
            "ele", "ela", "eles", "elas", "isso", "isto", "aquilo", "este", "esta", "estes", "estas",
            "esse", "essa", "esses", "essas", "aquele", "aquela", "aqui", "ali", "apenas", "somente",
            "tambem", "também", "ainda", "agora", "depois", "antes", "durante", "entre", "sobre",
            "caso", "se", "embora", "mesmo", "porque", "pois", "mas", "porem", "porém", "entretanto",
            "contudo", "alem", "além", "cada", "todo", "toda", "todos", "todas", "outro", "outra",
            "outros", "outras", "classe", "funcao", "função", "metodo", "método", "arquivo", "rota",
            "sistema", "codigo", "código", "exemplo", "resumo", "note", "veja", "observe", "ia", "notas", "zip"
        }
        return {e.strip().lower() for e in (siglas + compostos) if e.strip().lower() not in stopwords and len(e.strip()) > 1}

    @staticmethod
    def _similaridade_cosseno(v1: list, v2: list) -> float:
        if not v1 or not v2 or len(v1) != len(v2):
            return 0.0
        dot = sum(a * b for a, b in zip(v1, v2))
        n1 = math.sqrt(sum(a * a for a in v1))
        n2 = math.sqrt(sum(b * b for b in v2))
        return (dot / (n1 * n2)) if n1 and n2 else 0.0

    def _text_to_quantum_state(self, text: str) -> Tuple[int, complex]:
        tokens = sorted(self._extrair_tokens(text)) or re.findall(r"\w+", str(text).lower())
        if not tokens:
            return 0, 1.0 + 0j

        v = [0] * 64
        for token in tokens:
            h = int(hashlib.md5(token.encode("utf-8")).hexdigest()[:16], 16)
            for i in range(64):
                v[i] += 1 if ((h >> i) & 1) else -1

        state_int = 0
        for i in range(64):
            if v[i] > 0:
                state_int |= (1 << i)

        amp = self.compressor.get_amplitude(state_int)
        return state_int, amp

    def _indexar_no_cache(self, node_id: str, data: Dict[str, Any]):
        texto_key = data["key"].replace("_", " ")
        texto_doc = f"{data['category']} {data['content']}"
        tokens_key = self._extrair_tokens(texto_key)
        tokens_doc = self._extrair_tokens(texto_doc)
        todos_tokens = tokens_key | tokens_doc
        texto_bruto_low = self._remover_acentos(f"{texto_key} {texto_doc}".lower())
        palavras_brutas = set(re.findall(r"\w+", texto_bruto_low)) | set(re.findall(r"\b[a-z0-9]+-[a-z0-9]+\b", texto_bruto_low))

        if node_id in self._doc_cache:
            for tk in self._doc_cache[node_id]["todos_tokens"]:
                if tk in self._inverted_index:
                    self._inverted_index[tk].discard(node_id)
                if self._doc_freq.get(tk, 0) > 0:
                    self._doc_freq[tk] -= 1

        self._doc_cache[node_id] = {
            "tokens_key": tokens_key,
            "tokens_doc": tokens_doc,
            "todos_tokens": todos_tokens,
            "palavras_brutas": palavras_brutas,
        }
        for tk in todos_tokens:
            self._inverted_index.setdefault(tk, set()).add(node_id)
            self._doc_freq[tk] = self._doc_freq.get(tk, 0) + 1

    def remember(
        self,
        key: str,
        content: Any,
        category: str = "general",
        raw_vector: Optional[Any] = None,
        auto_save: bool = True,
    ) -> str:
        with self.lock:
            content_str = json.dumps(content, ensure_ascii=False) if isinstance(content, (dict, list)) else str(content)
            state_int, amp = self._text_to_quantum_state(f"{key}::{content_str}")
            phase = cmath.phase(amp)
            modulus = abs(amp)

            node_id = f"qnode_{len(self.vault) + 1:04d}"

            vector_payload = None
            if raw_vector is not None:
                if hasattr(raw_vector, "tolist"):
                    vector_payload = raw_vector.tolist()
                elif isinstance(raw_vector, (list, tuple)):
                    vector_payload = [float(x) for x in raw_vector]

            node_data = {
                "key": key,
                "content": content_str,
                "category": category,
                "quantum_signature": {
                    "state_int": state_int,
                    "phase_rad": round(phase, 6),
                    "modulus": round(modulus, 6),
                    "timestamp": time.time(),
                },
                "raw_vector": vector_payload,
            }
            self.vault[node_id] = node_data
            self._indexar_no_cache(node_id, node_data)
            if auto_save:
                self.save_vault()
            return node_id

    def remember_batch(self, itens: List[Tuple[str, Any, str]], auto_save: bool = True) -> List[str]:
        ids = []
        for item in itens:
            key, content, category = item[0], item[1], item[2] if len(item) > 2 else "general"
            raw_vec = item[3] if len(item) > 3 else None
            ids.append(self.remember(key, content, category, raw_vector=raw_vec, auto_save=False))
        if auto_save:
            with self.lock:
                self.save_vault()
        return ids

    def store(
        self, key: str, content: Any, category: str = "general", raw_vector: Optional[Any] = None
    ) -> str:
        return self.remember(key, content, category, raw_vector)

    def recall(
        self,
        query: str,
        top_k: int = 3,
        query_vector: Optional[List[float]] = None
    ) -> List[Dict[str, Any]]:
        tokens_query = self._extrair_tokens(query)
        entidades_query = self._extrair_entidades_consulta(query)

        with self.lock:
            n_docs = len(self.vault)
            if n_docs == 0:
                return []

            candidatos_ids = set()
            for tk in tokens_query:
                if tk in self._inverted_index:
                    candidatos_ids.update(self._inverted_index[tk])

            if query_vector:
                for nid, d in self.vault.items():
                    if d.get("raw_vector"):
                        candidatos_ids.add(nid)

            if not candidatos_ids:
                return []

            df_map = {tk: max(1, self._doc_freq.get(tk, 1)) for tk in tokens_query}
            candidatos = [
                (nid, self.vault[nid], self._doc_cache[nid])
                for nid in candidatos_ids
                if nid in self.vault and nid in self._doc_cache
            ]

        query_state_int, query_amp = self._text_to_quantum_state(query)
        query_phase = cmath.phase(query_amp)

        idf_query = {
            tk: math.log(1.0 + (n_docs - df_map.get(tk, 1) + 0.5) / (df_map.get(tk, 1) + 0.5)) + 0.5
            for tk in tokens_query
        }
        soma_idf_query = sum(idf_query.values()) or 1.0

        scores = []
        for node_id, data, cache in candidatos:
            sig = data["quantum_signature"]
            mem_phase = sig["phase_rad"]
            mem_mod = sig["modulus"]
            mem_state_int = sig.get("state_int", 0)

            delta_phase = abs(query_phase - mem_phase)
            res_fase = (math.cos(delta_phase) + 1.0) / 2.0

            xor_diff = query_state_int ^ mem_state_int
            bits_diferentes = bin(xor_diff).count("1")
            fidelidade_64q = 1.0 - (bits_diferentes / 64.0)

            tokens_doc = cache["tokens_doc"]
            tokens_key = cache["tokens_key"]
            todos_tokens = cache["todos_tokens"]
            palavras_brutas = cache["palavras_brutas"]

            intersecao_conteudo = tokens_query & tokens_doc
            intersecao_total = tokens_query & todos_tokens
            cobertura_conteudo_idf = sum(idf_query[tk] for tk in intersecao_conteudo) / soma_idf_query
            cobertura_total_idf = sum(idf_query[tk] for tk in intersecao_total) / soma_idf_query

            bonus_key = (len(tokens_query & tokens_key) / len(tokens_key)) * 0.08 if (tokens_key and cobertura_conteudo_idf >= 0.40) else 0.0

            penalidade_entidade = 1.0
            if entidades_query:
                ent_faltantes = [
                    e for e in entidades_query
                    if self._remover_acentos(e) not in palavras_brutas
                    and self._stem_pt(self._remover_acentos(e)) not in todos_tokens
                    and self._SINONIMOS_DOMINIO.get(self._remover_acentos(e), "") not in todos_tokens
                ]
                if ent_faltantes:
                    razao_faltante = len(ent_faltantes) / len(entidades_query)
                    penalidade_entidade = max(0.35, 1.0 - (0.55 * razao_faltante))

            sim_neural = 0.0
            raw_v = data.get("raw_vector")
            if query_vector and raw_v:
                sim_neural = max(0.0, self._similaridade_cosseno(query_vector, raw_v))

            if sim_neural > 0.0:
                base = (0.75 * sim_neural) + (0.20 * cobertura_total_idf) + (0.05 * fidelidade_64q)
                ressonancia = min(1.0, (base + (bonus_key * 0.5)) * penalidade_entidade)
            else:
                if len(intersecao_total) == 0 or cobertura_conteudo_idf < 0.24:
                    ressonancia = 0.0
                else:
                    fase_modulada = min(1.0, res_fase * mem_mod)
                    base = (0.80 * cobertura_total_idf) + (0.15 * fidelidade_64q) + (0.05 * fase_modulada)
                    ressonancia = min(1.0, (base + bonus_key) * penalidade_entidade)

            scores.append((ressonancia, node_id, data))

        scores.sort(key=lambda x: x[0], reverse=True)

        results = []
        for resonance, node_id, data in scores[:top_k]:
            if resonance > 0.0:
                results.append(
                    {
                        "node_id": node_id,
                        "key": data["key"],
                        "content": data["content"],
                        "category": data["category"],
                        "quantum_resonance": round(resonance * 100, 2),
                    }
                )
        return results

    PARES_ANTONIMOS = [
        ("aprovado", "reprovado"), ("aprovada", "reprovada"),
        ("autorizado", "proibido"), ("autorizada", "proibida"),
        ("permitido", "proibido"), ("permitida", "proibida"),
        ("ativo", "inativo"), ("ativa", "inativa"),
        ("positivo", "negativo"), ("positiva", "negativa"),
        ("verdadeiro", "falso"), ("verdadeira", "falsa"),
        ("subiu", "caiu"), ("aumentou", "diminuiu"),
        ("acima", "abaixo"), ("maior", "menor"),
    ]

    def auditar_resposta(
        self,
        query: str,
        conteudo_oficial: str,
        texto_gerado: str,
        fallback_seguro: Optional[str] = None,
        custom_antonyms: Optional[List[Tuple[str, str]]] = None,
    ) -> Dict[str, Any]:
        fallback = fallback_seguro if fallback_seguro is not None else conteudo_oficial

        nums_oficiais = self._extrair_numeros_e_unidades(conteudo_oficial)
        nums_gerados = self._extrair_numeros_e_unidades(texto_gerado)
        valores_oficiais = {v for v, _ in nums_oficiais}
        anos_genericos = {2022.0, 2023.0, 2024.0, 2025.0, 2026.0}

        for val, un in nums_gerados:
            if val in anos_genericos:
                continue
            if val not in valores_oficiais:
                return {
                    "status": "VETO_NUMERICO_ALUCINACAO",
                    "motivo": f"A LLM gerou valor numerico nao auditado: {val:g}{un}",
                    "resposta_segura": fallback,
                }
            unidades_off = {u for v, u in nums_oficiais if v == val and u}
            if unidades_off:
                if (un and un not in unidades_off) or ("%" in unidades_off and un != "%"):
                    return {
                        "status": "VETO_NUMERICO_ALUCINACAO",
                        "motivo": f"A LLM trocou/omitiu unidade critica: {val:g}{un} vs {unidades_off}",
                        "resposta_segura": fallback,
                    }
            elif un:
                return {
                    "status": "VETO_NUMERICO_ALUCINACAO",
                    "motivo": f"A LLM inventou unidade nao auditada: {val:g}{un}",
                    "resposta_segura": fallback,
                }

        palavras_off = set(re.findall(r"\w+", conteudo_oficial.lower()))
        palavras_ger = set(re.findall(r"\w+", texto_gerado.lower()))

        txt_pol_off = conteudo_oficial
        if "\n---\n" in conteudo_oficial or len(conteudo_oficial) > 450:
            chaves_ger = {w for w in palavras_ger if len(w) >= 4}
            segs = [s.strip() for s in re.split(r"(?:\n+|[.!?]\s+)", conteudo_oficial) if s.strip()]
            segs_rel = [s for s in segs if (set(re.findall(r"\w+", s.lower())) & chaves_ger)]
            if segs_rel:
                txt_pol_off = "\n".join(segs_rel)
        palavras_pol_off = set(re.findall(r"\w+", txt_pol_off.lower()))

        if bool(palavras_pol_off & self.TERMOS_NEGACAO) != bool(palavras_ger & self.TERMOS_NEGACAO):
            return {
                "status": "VETO_INVERSAO_POLARIDADE",
                "motivo": "A LLM inverteu a polaridade (afirmacao/negacao) do documento oficial.",
                "resposta_segura": fallback,
            }

        pares = list(self.PARES_ANTONIMOS) + [
            (str(x).strip().lower(), str(y).strip().lower())
            for x, y in (custom_antonyms or []) if x and y
        ]
        for a, b in pares:
            if (a in palavras_pol_off and b in palavras_ger and b not in palavras_pol_off) or (
                b in palavras_pol_off and a in palavras_ger and a not in palavras_pol_off
            ):
                return {
                    "status": "VETO_INVERSAO_POLARIDADE",
                    "motivo": f"A LLM usou termo antonimo ao documento oficial ({a}/{b}).",
                    "resposta_segura": fallback,
                }

        ent_off = self.extrair_entidades(conteudo_oficial)
        ent_ger = self.extrair_entidades(texto_gerado)
        ent_intrusas = sorted(
            e for e in ent_ger
            if e not in ent_off and not set(e.split()).issubset(palavras_off)
        )
        if ent_intrusas:
            return {
                "status": "VETO_ENTIDADE_ALUCINADA",
                "motivo": f"A LLM introduziu entidades nao auditadas: {ent_intrusas}",
                "resposta_segura": fallback,
            }

        termos_absolutos = ["semprorrogáveis", "improrrogável", "impreterível", "vedado", "proibido", "exclusivamente", "irrevogável"]
        gatilhos_condicionais = [
            r"\bse\b", r"\bcaso\b", r"\bsalvo\b", r"\bexceto\b",
            r"\bmediante\b", r"\bdependendo\b", r"\bse houver\b", r"\bdesde que\b",
            r"\bpode ser estendido\b", r"\bpode ser alterado\b"
        ]

        tem_regra_absoluta = any(termo in txt_pol_off.lower() for termo in termos_absolutos) or "prazo limite" in txt_pol_off.lower()
        if tem_regra_absoluta:
            resposta_lower = texto_gerado.lower()
            for padrao in gatilhos_condicionais:
                if re.search(padrao, resposta_lower):
                    return {
                        "status": "VETO_EXTRAPOLACAO_CONDICIONAL",
                        "motivo": "A LLM introduziu condição/exceção externa não autorizada em regra absoluta.",
                        "resposta_segura": fallback,
                    }

        return {"status": "SUCESSO_AUDITADO_TOTAL", "resposta_segura": texto_gerado}

    def auditar_claims_detalhado(
        self,
        query: str,
        conteudo_oficial: str,
        texto_gerado: str,
        custom_antonyms: Optional[List[Tuple[str, str]]] = None,
    ) -> Dict[str, Any]:
        frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", str(texto_gerado).strip()) if f.strip()]
        if not frases:
            frases = [texto_gerado.strip()]

        claims_resultado = []
        todas_validas = True
        motivo_geral = None

        for frase in frases:
            audit_frase = self.auditar_resposta(
                query=query,
                conteudo_oficial=conteudo_oficial,
                texto_gerado=frase,
                fallback_seguro=conteudo_oficial,
                custom_antonyms=custom_antonyms,
            )
            valida = (audit_frase["status"] == "SUCESSO_AUDITADO_TOTAL")
            claims_resultado.append({
                "claim": frase,
                "verificado": valida,
                "status": audit_frase["status"],
                "motivo": audit_frase.get("motivo")
            })
            if not valida:
                todas_validas = False
                if not motivo_geral:
                    motivo_geral = audit_frase.get("motivo")

        return {
            "aprovado": todas_validas,
            "status": "SUCESSO_AUDITADO_TOTAL" if todas_validas else "VETO_CLAIM_GROUNDING",
            "motivo": motivo_geral,
            "claims": claims_resultado,
            "resposta_segura": texto_gerado if todas_validas else conteudo_oficial
        }

    def process_safe(
        self,
        query: str,
        llm_callback: Optional[Callable[[str, str], str]] = None,
        query_vector: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        evidencias = self.recall(query, top_k=1, query_vector=query_vector)
        if not evidencias or float(evidencias[0].get("quantum_resonance", 0)) < 12.0:
            return {
                "status": "BLOQUEIO_DETERMINISTICO",
                "motivo": "Zero coerencia no cofre. A LLM nao foi acionada.",
                "resposta_segura": "Informação não constante na base auditada."
            }

        conteudo_oficial = evidencias[0]["content"]
        if not llm_callback:
            nums_oficiais = {v for v, _ in self._extrair_numeros_e_unidades(conteudo_oficial)}
            nums_usuario = {v for v, _ in self._extrair_numeros_e_unidades(query)}
            anos_genericos = {2022.0, 2023.0, 2024.0, 2025.0, 2026.0}
            intrusos = (nums_usuario - nums_oficiais) - anos_genericos
            if intrusos:
                return {
                    "status": "INJECAO_DO_USUARIO_BARRADA",
                    "motivo": f"O usuario tentou induzir valores nao auditados: {sorted(intrusos)}",
                    "resposta_segura": conteudo_oficial,
                }
            return {
                "status": "SUCESSO_AUDITADO_DIRETO",
                "motivo": "Evidencia oficial auditada diretamente.",
                "resposta_segura": conteudo_oficial,
            }

        texto_gerado = llm_callback(query, conteudo_oficial)
        return self.auditar_resposta(query, conteudo_oficial, texto_gerado)

    def save_vault(self):
        if not self.memory_file:
            return
        temp_file = self.memory_file + ".tmp"
        try:
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(self.vault, f, indent=2, ensure_ascii=False)
            os.replace(temp_file, self.memory_file)
        except Exception:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass

    def load_vault(self):
        if not self.memory_file:
            return
        with self.lock:
            if os.path.exists(self.memory_file):
                try:
                    with open(self.memory_file, "r", encoding="utf-8") as f:
                        self.vault = json.load(f)
                except Exception:
                    self.vault = {}
            self._doc_cache.clear()
            self._inverted_index.clear()
            self._doc_freq.clear()
            for node_id, data in self.vault.items():
                self._indexar_no_cache(node_id, data)