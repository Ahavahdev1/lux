# -*- coding: utf-8 -*-
"""
MEA Polyglot Vault v10 (Zero-LLM, zero if/else de roteamento por linguagem).
Modulo isolado: nao modifica Chat_MEA_v8.py / Chat_MEA_v9.py.
"""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from mea_vault_cobol import carregar_vault_cbs_cofre
from sandbox_qrag_borda import HybridEdgeAI

# ---------------------------------------------------------------------------
# 1. ESPECIFICACAO DECLARATIVA (somente runtimes reais [OK] + COBOL->Go)
# ---------------------------------------------------------------------------
LANG_SPECS: Dict[str, dict] = {
    "python": {
        "ext": ".py",
        "runtime": ["python"],
        "categories": {"python_lib", "python_ref", "webdoc_python"},
        "boosts": {"python_lib": 1.25, "webdoc_python": 1.35, "python_ref": 0.60},
        "proto": (
            "python py def import pytest pip venv pandas numpy json.loads dict list "
            "comprehension dataclass asyncio flask fastapi django __init__ print len range open arquivo"
        ),
        "wiki_ctx": "programacao",
    },
    "js": {
        "ext": ".js",
        "runtime": ["node"],
        "categories": {"js_doc", "frontend_doc", "webdoc_js"},
        "boosts": {"js_doc": 1.25, "webdoc_js": 1.35, "frontend_doc": 1.0},
        "proto": (
            "javascript js node nodejs npm const let function arrow promise async await fetch "
            "array.map array.filter console.log dom document.querySelector es2024 require"
        ),
        "wiki_ctx": "javascript",
    },
    "ts": {
        "ext": ".ts",
        "runtime": ["tsc", "node"],
        "categories": {"ts_doc", "frontend_doc", "webdoc_ts"},
        "boosts": {"ts_doc": 1.25, "webdoc_ts": 1.35, "frontend_doc": 1.0},
        "proto": (
            "typescript ts tsc interface type generic readonly union enum keyof pick omit "
            "string number boolean tsconfig.json nestjs angular react tsx tipagem estatica"
        ),
        "wiki_ctx": "typescript",
    },
    "go": {
        "ext": ".go",
        "runtime": ["go", "run"],
        "categories": {"go_doc", "webdoc_go"},
        "boosts": {"go_doc": 1.35, "webdoc_go": 1.20},
        "proto": (
            "go golang package main func fmt.println goroutine channel chan select defer "
            "struct slice make error nil go.mod go.sum gin fiber concorrencia "
            "api rest microservico servidor http concorrente rede backend baixa latencia"
        ),
        "wiki_ctx": "golang",
    },
    "rust": {
        "ext": ".rs",
        "runtime": ["rustc"],
        "categories": {"rust_doc", "webdoc_rust"},
        "boosts": {"rust_doc": 1.25, "webdoc_rust": 1.35},
        "proto": (
            "rust rs cargo crate fn let mut ownership borrow lifetime match option result "
            "vec string tokio impl trait struct enum unwrap memoria segura "
            "gerencia memoria manual baixa latencia concorrente servidor http sistemas alto desempenho"
        ),
        "wiki_ctx": "rust linguagem",
    },
    "java": {
        "ext": ".java",
        "runtime": ["javac", "java"],
        "categories": {"java_doc", "webdoc_java"},
        "boosts": {"java_doc": 1.25, "webdoc_java": 1.35},
        "proto": (
            "java jdk jvm javac public class static void main system.out.println hashmap "
            "arraylist stream optional spring boot maven gradle extends implements exception"
        ),
        "wiki_ctx": "java linguagem",
    },
    "php": {
        "ext": ".php",
        "runtime": ["php"],
        "categories": {"php_doc", "webdoc_php"},
        "boosts": {"php_doc": 1.25, "webdoc_php": 1.35},
        "proto": (
            "php composer laravel symfony echo array mysqli pdo $_GET $_POST $_SERVER "
            "namespace class function artisan blade wordpress servidor web"
        ),
        "wiki_ctx": "php",
    },
    "sql": {
        "ext": ".sql",
        "runtime": ["sqlite3"],
        "categories": {"sql_doc", "webdoc_sql"},
        "boosts": {"sql_doc": 1.25, "webdoc_sql": 1.35},
        "proto": (
            "sql sqlite sqlite3 postgres mysql select from where inner join left join group by "
            "having order by insert update delete create table primary key foreign key index"
        ),
        "wiki_ctx": "sql",
    },
    "cobol": {
        "ext": ".cob",
        "runtime": ["transpile_go"],
        "categories": {"vault_cbs", "cobol_doc", "webdoc_cobol"},
        "boosts": {"vault_cbs": 1.20, "cobol_doc": 1.25, "webdoc_cobol": 1.30},
        "proto": (
            "cobol copybook cpy identification division data division working-storage section "
            "procedure division pic 9 perform move display comp-3 cics vsam ims jcl mainframe"
        ),
        "wiki_ctx": "bancario",
    },
}

# Expande siglas curtas (2 letras) antes do tokenizador do QFM1M
SHORT_LANG_ALIASES = {
    "go": "golang",
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "rs": "rust",
}

STOP_CMD = {
    "exemplo", "converter", "migrar", "executar", "usar", "definir", "entender",
    "iterar", "tratar", "consulta", "ler", "para", "com", "dentro", "dois",
    "numeros", "no", "na", "do", "da", "dos", "das", "de", "e", "em", "um",
    "uma", "como", "fazer", "crie", "gere", "monte", "escreva", "qual", "que",
    "por", "sobre", "codigo", "script", "programa", "funcao",
}

CODE_NOISE = {
    "division", "section", "working", "storage", "procedure", "identification",
    "environment", "configuration", "linkage", "program", "perform", "display",
    "move", "value", "values", "compute", "accept", "stop", "exit", "call",
    "using", "from", "into", "with", "when", "then", "else", "end", "data",
    "file", "copy", "read", "write", "rewrite", "open", "close", "select",
    "assign", "status", "string", "unstring", "delimited", "size", "space",
    "spaces", "zero", "zeros", "true", "false", "until", "varying", "after",
    "thru", "through", "giving", "remainder", "rounded", "invalid", "next",
    "sentence", "paragraph", "author", "date", "written", "compiled", "comp",
    "redefines", "occurs", "times", "indexed", "binary", "packed", "decimal",
    "numeric", "also", "other", "evaluate", "goback", "initialize", "inspect",
    "tallying", "replacing", "leading", "trailing", "all", "not", "and", "for",
    "the", "this", "that", "here", "does", "have", "been", "will", "your",
    "input", "output", "extend", "sequential", "random", "dynamic", "access",
    "mode", "record", "records", "keys", "organization", "line", "lines",
}

_ACENTOS = str.maketrans("áàâãäéèêëíìîïóòôõöúùûüçñ", "aaaaaeeeeiiiiooooouuuucn")
USER_AGENT = "MEASoberano/10.0 (Zero-LLM Edge AI; +https://localhost)"


def _norm_pt(s: str) -> str:
    return s.lower().translate(_ACENTOS)


def _ngrams(s: str, n: int = 3) -> set:
    if len(s) < n:
        return {s}
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def _score_cognato(pt: str, en: str) -> float:
    a, b = _norm_pt(pt), en.lower()
    if a == b:
        return 1.0
    sm = SequenceMatcher(None, a, b).ratio()
    ga, gb = _ngrams(a, 3), _ngrams(b, 3)
    jac = len(ga & gb) / max(1, len(ga | gb))
    pref = 0
    for ca, cb in zip(a, b):
        if ca == cb:
            pref += 1
        else:
            break
    p_ratio = pref / max(1, min(len(a), len(b)))
    return 0.45 * sm + 0.35 * jac + 0.20 * p_ratio



def _strip_license_header(txt: str) -> str:
    """Remove bloco de licenca/copyright no topo de arquivos fonte (ex: MIT License)."""
    s = txt.lstrip()
    if s.startswith("/*"):
        m = re.match(r"/\*.*?\*/\s*", s, flags=re.S)
        if m and any(k in m.group(0).lower() for k in ("license", "copyright", "permission is hereby", "apache")):
            return s[m.end():].lstrip()
    return txt

def _chunk_text(txt: str, max_chars: int = 1800, max_blocos: int = 60, is_code: bool = False) -> List[str]:
    txt = txt.strip()
    if not txt:
        return []
    if is_code:
        if len(txt) <= max_chars:
            return [txt]
        partes = [txt[i:i + max_chars].strip() for i in range(0, len(txt), max_chars - 150)]
        return [p for p in partes[:max_blocos] if len(p) >= 20]
    blocos = [b.strip() for b in re.split(r"\n(?=#{1,3}\s)|\n\s*\n\s*\n|\n={3,}\n", txt) if len(b.strip()) >= 40]
    if not blocos and len(txt) >= 40:
        blocos = [txt[:max_chars]]
    return [b[:max_chars] for b in blocos[:max_blocos]]


def _wiki_langlink_pt_en(termo: str, contexto: str = "", timeout: int = 6) -> List[str]:
    """Consulta pt.wikipedia langlinks PT->EN (termo puro primeiro, contexto como fallback)."""
    candidatos = [termo]
    if contexto:
        candidatos.append(f"{termo} {contexto}".strip())
    encontrados: List[str] = []
    for q in candidatos:
        try:
            us = (
                "https://pt.wikipedia.org/w/api.php?action=query&list=search&srlimit=1"
                "&format=json&utf8=1&srsearch=" + urllib.parse.quote_plus(q)
            )
            req = urllib.request.Request(us, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                sd = json.loads(r.read().decode("utf-8", errors="ignore"))
            hits = sd.get("query", {}).get("search", [])
            if not hits:
                continue
            pt_title = hits[0]["title"]
            ul = (
                "https://pt.wikipedia.org/w/api.php?action=query&redirects=1"
                "&prop=langlinks&lllang=en&format=json&utf8=1&titles="
                + urllib.parse.quote(pt_title)
            )
            req2 = urllib.request.Request(ul, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req2, timeout=timeout) as r2:
                ld = json.loads(r2.read().decode("utf-8", errors="ignore"))
            for pid, pinfo in ld.get("query", {}).get("pages", {}).items():
                if pid == "-1":
                    continue
                lls = pinfo.get("langlinks", [])
                if not lls:
                    continue
                raw_en = lls[0].get("*", "")
                if "disambiguation" in raw_en.lower():
                    continue
                clean_en = re.sub(r"\s*\([^)]*\)", "", raw_en).strip().lower()
                if clean_en and clean_en not in encontrados:
                    encontrados.append(clean_en)
        except Exception:
            continue
    return encontrados


# ---------------------------------------------------------------------------
# 2. MOTOR POLIGLOTA v10
# ---------------------------------------------------------------------------
class PolyglotVaultV10:
    def __init__(
        self,
        ia: Optional[HybridEdgeAI] = None,
        cofre_dir: Path = Path("meu_cofre_mea"),
        vault_cbs_dir: Path = Path("bankPoC/cobol-banking-system"),
        cache_dir: Optional[Path] = None,
    ):
        self.ia = ia if ia is not None else HybridEdgeAI()
        self.cofre_dir = Path(cofre_dir)
        self.vault_cbs_dir = Path(vault_cbs_dir)
        self.cache_dir = Path(cache_dir) if cache_dir else self.cofre_dir / ".mea_cache" / "polyglot_v10"
        self.snap_dir = self.cache_dir / "qrag_snap"
        self.meta_file = self.cache_dir / "polyglot_meta.json"
        self.syn_file = self.cache_dir / "synonym_cache.json"
        self.episodio_file = self.cache_dir / "hebbian_pt_en.json"
        self.miss_file = self.cache_dir / "synonym_miss.json"

        self.vocab_por_lang: Dict[str, Dict[str, int]] = {}
        self.sinonimos: Dict[str, Dict[str, str]] = {}   # lang -> {pt_norm: en_tok}
        self.hebbiano: Dict[str, Dict[str, int]] = {}     # lang -> {"pt|en": count}
        self.miss_cache: Dict[str, List[str]] = {}
        self._carregar_estado_sinonimos()

        # Roteador ressonante balanceado (leve, ~25 ms, zero if/else de linguagem)
        self.router_ia = HybridEdgeAI()
        lote_proto = [
            (f"proto/{lang}", spec["proto"], f"proto_{lang}")
            for lang, spec in LANG_SPECS.items()
        ]
        self.router_ia.qrag.remember_batch(lote_proto, auto_save=False)

    # --- Persistencia de sinonimos e co-ocorrencia certificada ---
    def _carregar_estado_sinonimos(self):
        if self.syn_file.exists():
            try:
                self.sinonimos = json.loads(self.syn_file.read_text(encoding="utf-8"))
            except Exception:
                self.sinonimos = {}
        if self.episodio_file.exists():
            try:
                self.hebbiano = json.loads(self.episodio_file.read_text(encoding="utf-8"))
            except Exception:
                self.hebbiano = {}
        if self.miss_file.exists():
            try:
                self.miss_cache = json.loads(self.miss_file.read_text(encoding="utf-8"))
            except Exception:
                self.miss_cache = {}
        # Sincroniza todos os sinonimos validados com o metodo nativo do QFM1M
        mapa_global: Dict[str, str] = {}
        for _, m in self.sinonimos.items():
            mapa_global.update(m)
        if mapa_global:
            self.ia.qrag.registrar_sinonimos(mapa_global)

    def _salvar_estado_sinonimos(self):
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.syn_file.write_text(json.dumps(self.sinonimos, ensure_ascii=False, indent=2), encoding="utf-8")
        self.episodio_file.write_text(json.dumps(self.hebbiano, ensure_ascii=False, indent=2), encoding="utf-8")
        self.miss_file.write_text(json.dumps(self.miss_cache, ensure_ascii=False, indent=2), encoding="utf-8")

    # --- Fingerprint dos cofres p/ invalidar snapshot so quando mudar arquivo ---
    def _calcular_fingerprint(self) -> str:
        h = hashlib.sha256()
        h.update(b"polyglot_v10_schema_1")
        for base in (self.cofre_dir, self.vault_cbs_dir):
            if not base.exists():
                continue
            for arq in sorted(base.rglob("*")):
                if not arq.is_file():
                    continue
                if ".mea_cache" in arq.parts:
                    continue
                st = arq.stat()
                h.update(f"{arq.as_posix()}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8"))
        return h.hexdigest()

    def _registrar_vocab(self, lang: str, texto: str):
        cnt = self.vocab_por_lang.setdefault(lang, {})
        for tok in re.findall(r"[A-Za-z]{4,}", texto.lower()):
            if tok not in CODE_NOISE:
                cnt[tok] = cnt.get(tok, 0) + 1

    # --- Carga unificada com categorias isoladas + snapshot ---
    def carregar_cofres(self, forcar_reindex: bool = False, max_por_pasta: int = 1000) -> dict:
        t0 = time.perf_counter()
        fp = self._calcular_fingerprint()

        if (
            not forcar_reindex
            and self.snap_dir.exists() and any(self.snap_dir.iterdir())
            and self.meta_file.exists()
        ):
            try:
                meta = json.loads(self.meta_file.read_text(encoding="utf-8"))
                if meta.get("fingerprint") == fp:
                    self.ia.qrag.load_snapshot(str(self.snap_dir))
                    self.ia.qrag.warmup()
                    self.vocab_por_lang = meta.get("vocab_por_lang", {})
                    return {
                        "modo": "snapshot",
                        "ms": round((time.perf_counter() - t0) * 1000, 1),
                        "blocos": meta.get("blocos", 0),
                        "categorias": meta.get("categorias", {}),
                    }
            except Exception:
                pass

        # Reindexacao completa com separacao de categorias
        lote_total: List[Tuple[str, str, str]] = []
        cats_count: Counter = Counter()

        def add_bloco(key: str, txt: str, cat: str, lang_vocab: Optional[str] = None):
            lote_total.append((key, txt, cat))
            cats_count[cat] += 1
            if lang_vocab:
                self._registrar_vocab(lang_vocab, txt)

        # A) PythonDoc (library/tutorial/howto/reference != using/whatsnew/glossary)
        py_dir = self.cofre_dir / "pythonDoc"
        py_noise_dirs = {"using", "whatsnew", "glossary", "installing", "distributing", "c-api", "extending"}
        if py_dir.exists():
            arqs = sorted(py_dir.rglob("*.txt"))[:max_por_pasta]
            for arq in arqs:
                rel = arq.relative_to(py_dir).as_posix()
                parts = {p.lower() for p in arq.relative_to(py_dir).parts}
                eh_ref = bool(parts & py_noise_dirs) or arq.stem.lower() == "glossary"
                cat = "python_ref" if eh_ref else "python_lib"
                txt = arq.read_text(encoding="utf-8", errors="ignore")
                for i, b in enumerate(_chunk_text(txt, max_chars=1800, max_blocos=45), 1):
                    add_bloco(f"python/{rel}#b{i}", b, cat, "python")

        # B) FrontendDoc (separa js_doc / ts_doc / html_doc)
        fe_dir = self.cofre_dir / "frontendDoc"
        if fe_dir.exists():
            for arq in sorted(fe_dir.rglob("*"))[:max_por_pasta]:
                if not arq.is_file() or arq.suffix.lower() not in {".md", ".txt", ".js", ".jsx", ".ts", ".tsx", ".html", ".css"}:
                    continue
                rel = arq.relative_to(fe_dir).as_posix()
                low = rel.lower()
                if "typescript" in low or arq.suffix.lower() in {".ts", ".tsx"}:
                    cat, lv = "ts_doc", "ts"
                elif "javascript" in low or arq.suffix.lower() in {".js", ".jsx"}:
                    cat, lv = "js_doc", "js"
                else:
                    cat, lv = "frontend_doc", "js"
                txt = arq.read_text(encoding="utf-8", errors="ignore")
                is_code = arq.suffix.lower() not in {".md", ".txt"}
                for i, b in enumerate(_chunk_text(txt, is_code=is_code), 1):
                    add_bloco(f"frontend/{rel}#b{i}", b, cat, lv)

        # C) WebDoc (separa por prefixo {lang}_*.txt -> webdoc_{lang})
        wd_dir = self.cofre_dir / "webDoc"
        if wd_dir.exists():
            for arq in sorted(wd_dir.glob("*.txt"))[:max_por_pasta]:
                pref = arq.stem.split("_", 1)[0].lower()
                lang_w = pref if pref in LANG_SPECS else "geral"
                cat = f"webdoc_{lang_w}"
                txt = arq.read_text(encoding="utf-8", errors="ignore")
                blocos = [b.strip() for b in re.split(r"\n=== BLOCO ===\n", txt) if b.strip()]
                for i, b in enumerate(blocos):
                    add_bloco(f"webdoc/{arq.stem}#b{i}", b[:1800], cat, lang_w if lang_w in LANG_SPECS else None)

        # D) Cofres poliglotas futuros (meu_cofre_mea/{lang}Doc)
        for lang in ("go", "rust", "java", "php", "sql", "cobol", "js", "ts"):
            ldir = self.cofre_dir / f"{lang}Doc"
            if not ldir.exists():
                continue
            for arq in sorted(ldir.rglob("*"))[:max_por_pasta]:
                if not arq.is_file():
                    continue
                rel = arq.relative_to(ldir).as_posix()
                txt = arq.read_text(encoding="utf-8", errors="ignore")
                is_code = arq.suffix.lower() not in {".md", ".txt"}
                if is_code:
                    txt = _strip_license_header(txt)
                mc = 3500 if is_code else 2200
                for i, b in enumerate(_chunk_text(txt, max_chars=mc, is_code=is_code), 1):
                    add_bloco(f"{lang}/{rel}#b{i}", b, f"{lang}_doc", lang)

        # E) meu_cofre_mea/geral/*.cpy (18 copybooks COBOL antes ignorados!)
        geral_dir = self.cofre_dir / "geral"
        if geral_dir.exists():
            for arq in sorted(geral_dir.rglob("*")):
                if not arq.is_file():
                    continue
                if arq.suffix.lower() in {".cpy", ".cob", ".cbl"}:
                    txt = arq.read_text(encoding="utf-8", errors="ignore")
                    for i, b in enumerate(_chunk_text(txt, is_code=True), 1):
                        add_bloco(f"cobol_geral/{arq.name}#b{i}", b, "cobol_doc", "cobol")

        # F) Pastas corporativas (.md) isoladas em kb_<pasta> (nao poluem codigo)
        ignorar = {".mea_cache", "pythonDoc", "frontendDoc", "webDoc", "geral"} | {f"{l}Doc" for l in LANG_SPECS}
        if self.cofre_dir.exists():
            for sub in sorted(self.cofre_dir.iterdir()):
                if not sub.is_dir() or sub.name in ignorar:
                    continue
                cat_kb = f"kb_{_norm_pt(sub.name)}"
                for arq in sorted(sub.rglob("*.md"))[:max_por_pasta]:
                    txt = arq.read_text(encoding="utf-8", errors="ignore")
                    for i, b in enumerate(_chunk_text(txt), 1):
                        add_bloco(f"{cat_kb}/{arq.name}#b{i}", b, cat_kb)

        if lote_total:
            self.ia.qrag.remember_batch(lote_total, auto_save=False)

        # G) VaultCBS (usa loader existente) + extracao de vocabulario COBOL
        if self.vault_cbs_dir.exists():
            _, n_cbs, _ = carregar_vault_cbs_cofre(self.ia, self.vault_cbs_dir, max_arquivos=max_por_pasta)
            cats_count["vault_cbs"] += n_cbs
            for arq in list(self.vault_cbs_dir.rglob("*.cob")) + list(self.vault_cbs_dir.rglob("*.cpy")):
                self._registrar_vocab("cobol", arq.read_text(encoding="utf-8", errors="ignore"))

        # Mantem somente tokens uteis no vocabulario persistido (compacto)
        vocab_compacto = {
            lg: dict(Counter(cnt).most_common(4000))
            for lg, cnt in self.vocab_por_lang.items()
        }
        self.vocab_por_lang = vocab_compacto

        # Salva snapshot nativo do QFM1M + metadados
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.snap_dir.mkdir(parents=True, exist_ok=True)
        self.ia.qrag.save_snapshot(str(self.snap_dir))
        self.ia.qrag.warmup()

        total_blocos = sum(cats_count.values())
        self.meta_file.write_text(
            json.dumps(
                {
                    "fingerprint": fp,
                    "blocos": total_blocos,
                    "categorias": dict(cats_count),
                    "vocab_por_lang": self.vocab_por_lang,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return {
            "modo": "reindex",
            "ms": round((time.perf_counter() - t0) * 1000, 1),
            "blocos": total_blocos,
            "categorias": dict(cats_count),
        }

    # --- Estagio 1: Roteador Ressonante Balanceado (zero if/else de linguagem) ---
    def _limpar_para_rotear(self, prompt: str) -> str:
        out = []
        for t in re.findall(r"[A-Za-zÀ-Úà-ú0-9_.$+#-]+", prompt.lower()):
            tn = _norm_pt(t)
            if tn in STOP_CMD:
                continue
            out.append(SHORT_LANG_ALIASES.get(tn, t))
        return " ".join(out) or prompt

    def rotear_linguagem(self, prompt: str, top_k: int = 2) -> List[Tuple[str, float]]:
        ql = self._limpar_para_rotear(prompt)
        hits = self.router_ia.qrag.recall(ql, top_k=35)
        res = []
        for h in hits:
            k = h.get("key", "")
            if k.startswith("proto/"):
                res.append((k.split("/", 1)[1], round(float(h.get("quantum_resonance", 0.0)), 1)))
        return res[:top_k]

    # --- Auto-aprendizado de sinonimos PT->EN com trava no_vault ---
    def _token_no_vault(self, token_en: str, lang: str) -> bool:
        vocab = self.vocab_por_lang.get(lang, {})
        if not vocab:
            return False
        t = token_en.lower()
        return t in vocab or any(t == v or (len(t) >= 5 and v.startswith(t)) for v in vocab)

    def expandir_query(self, prompt: str, lang: str, usar_web: bool = False) -> Tuple[str, Dict[str, str]]:
        vocab = self.vocab_por_lang.get(lang, {})
        sin_lang = self.sinonimos.setdefault(lang, {})
        novos: Dict[str, str] = {}
        partes_out: List[str] = []

        for raw_t in re.findall(r"[A-Za-zÀ-Úà-ú0-9_.$+#-]+", prompt.lower()):
            tn = _norm_pt(raw_t)
            partes_out.append(raw_t)
            if tn in STOP_CMD or len(tn) < 4 or tn in vocab:
                continue

            # 1) Cache persistido O(1)
            if tn in sin_lang:
                partes_out.append(sin_lang[tn])
                continue

            # 2) Cognato offline (trava len >= 6 + cache negativo '{lang}:cog')
            cog_misses = self.miss_cache.setdefault(f"{lang}:cog", [])
            melhor_en, melhor_sc = "", 0.0
            cog_sujo = False
            if len(tn) >= 6 and vocab and tn not in cog_misses:
                for en_tok in vocab:
                    if en_tok == tn or len(en_tok) < 5:
                        continue
                    sc = _score_cognato(tn, en_tok)
                    if sc > melhor_sc:
                        melhor_sc, melhor_en = sc, en_tok
                if melhor_sc >= 0.65:
                    sin_lang[tn] = melhor_en
                    novos[tn] = melhor_en
                    partes_out.append(melhor_en)
                    continue
                cog_misses.append(tn)
                cog_sujo = True
            if cog_sujo:
                self._salvar_estado_sinonimos()

            # 3) Wikipedia langlinks PT->EN (so promove se existir no vocab do cofre + cache negativo!)
            if usar_web:
                misses = self.miss_cache.setdefault(lang, [])
                if tn in misses:
                    continue
                ctx = LANG_SPECS.get(lang, {}).get("wiki_ctx", "")
                cands_en = _wiki_langlink_pt_en(raw_t, contexto=ctx)
                generic_drop = {"bank", "banking", "finance", "financial"} if tn != "banco" else set()
                achou = False
                for en_phrase in cands_en:
                    validos = [
                        t for t in re.findall(r"[a-z]{4,}", en_phrase)
                        if t not in generic_drop and self._token_no_vault(t, lang)
                    ]
                    if validos:
                        val = " ".join(validos[:2])
                        sin_lang[tn] = val
                        novos[tn] = val
                        partes_out.append(val)
                        achou = True
                        break
                if not achou:
                    misses.append(tn)
                    self._salvar_estado_sinonimos()

        if novos:
            self._salvar_estado_sinonimos()
            self.ia.qrag.registrar_sinonimos(novos)

        return " ".join(partes_out), novos

    # --- Hook Hebbiano: SO promove pares de episodios certificados no sandbox ---
    def registrar_episodio_verificado(self, prompt: str, codigo_certificado: str, lang: str, min_hits: int = 2) -> Dict[str, str]:
        pt_toks = {
            _norm_pt(t) for t in re.findall(r"[A-Za-zÀ-Úà-ú]{4,}", prompt.lower())
            if _norm_pt(t) not in STOP_CMD
        }
        vocab = self.vocab_por_lang.get(lang, {})
        en_toks = {
            t for t in re.findall(r"[A-Za-z]{4,}", codigo_certificado.lower())
            if t not in CODE_NOISE and (not vocab or t in vocab)
        }
        heb = self.hebbiano.setdefault(lang, {})
        promovidos: Dict[str, str] = {}
        sin_lang = self.sinonimos.setdefault(lang, {})
        for pt in pt_toks:
            for en in en_toks:
                if pt == en:
                    continue
                chave = f"{pt}|{en}"
                heb[chave] = heb.get(chave, 0) + 1
                if heb[chave] >= min_hits and pt not in sin_lang:
                    sin_lang[pt] = en
                    promovidos[pt] = en
        if promovidos or (pt_toks and en_toks):
            self._salvar_estado_sinonimos()
        if promovidos:
            self.ia.qrag.registrar_sinonimos(promovidos)
        return promovidos

    # --- Estagio 2: Busca isolada por categoria + boost ---
    def buscar(self, prompt: str, lang: Optional[str] = None, top_k: int = 5, usar_web: bool = False) -> dict:
        t0 = time.perf_counter()
        rota = [(lang, 100.0)] if (lang and lang in LANG_SPECS) else self.rotear_linguagem(prompt, top_k=2)
        lang_alvo = rota[0][0] if rota else "python"
        spec = LANG_SPECS.get(lang_alvo, LANG_SPECS["python"])

        q_exp, novos = self.expandir_query(prompt, lang_alvo, usar_web=usar_web)
        hits = self.ia.qrag.recall(
            q_exp,
            top_k=top_k,
            category_filter=spec["categories"],
            category_boosts=spec["boosts"],
        )
        return {
            "rota": rota,
            "lang": lang_alvo,
            "query_expandida": q_exp,
            "sinonimos_novos": novos,
            "hits": hits,
            "ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    def obter_runtime(self, lang: str) -> dict:
        return LANG_SPECS.get(lang, LANG_SPECS["python"])


# ---------------------------------------------------------------------------
# AUTO-TESTE EMPIRICO COMPLETO
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 95)
    print("AUTO-TESTE EMPIRICO — mea_polyglot_v10.py (ISOLADO, NAO TOCA NA v9)")
    print("=" * 95)

    pv = PolyglotVaultV10()
    info1 = pv.carregar_cofres(forcar_reindex=True)
    print(f"Boot 1 ({info1['modo']:<8}): {info1['blocos']} blocos em {info1['ms']} ms")
    print(f"  Categorias: {info1['categorias']}")

    pv2 = PolyglotVaultV10()
    info2 = pv2.carregar_cofres(forcar_reindex=False)
    print(f"Boot 2 ({info2['modo']:<8}): {info2['blocos']} blocos em {info2['ms']} ms (ganho: {info1['ms']/max(info2['ms'],0.1):.1f}x!)")

    CASOS = [
        ("direta",    {"python"},        "exemplo python ler arquivo json"),
        ("direta",    {"js"},            "exemplo javascript filtrar array"),
        ("direta",    {"ts"},            "exemplo typescript interface usuario"),
        ("direta",    {"go"},            "exemplo golang somar dois numeros"),
        ("direta",    {"rust"},          "exemplo rust ler arquivo"),
        ("direta",    {"java"},          "exemplo java hashmap iterar"),
        ("direta",    {"php"},           "exemplo php conectar banco pdo"),
        ("direta",    {"sql"},           "exemplo sql group by contagem"),
        ("direta",    {"cobol"},         "exemplo cobol calcular juros conta"),
        ("implicita", {"python"},        "usar pandas e list comprehension para filtrar dados"),
        ("implicita", {"js"},            "usar console.log e async await com fetch"),
        ("implicita", {"ts"},            "definir interface com generic e readonly para usuario"),
        ("implicita", {"go"},            "usar goroutine com channel e defer no main"),
        ("implicita", {"rust"},          "entender ownership borrow checker e lifetime no cargo"),
        ("implicita", {"java"},          "iterar arraylist e hashmap com stream no spring boot"),
        ("implicita", {"php"},           "tratar formulario $_POST e consulta mysqli no laravel"),
        ("implicita", {"sql"},           "consulta select inner join group by com create table"),
        ("implicita", {"cobol"},         "ler copybook working-storage pic 9 na procedure division"),
        ("mista",     {"cobol", "go"},   "converter cobol para go"),
        ("mista",     {"sql", "python"}, "executar select join dentro do python"),
        ("mista",     {"ts", "js"},      "migrar javascript node para typescript"),
    ]
    ok1, ok2, tot_m = 0, 0, 0
    for cat, esp, q in CASOS:
        rota = pv2.rotear_linguagem(q, top_k=2)
        l1 = rota[0][0] if rota else "?"
        l2 = rota[1][0] if len(rota) > 1 else "-"
        ok1 += int(l1 in esp)
        if cat == "mista":
            tot_m += 1
            ok2 += int(esp.issubset({l1, l2}))
            print(f"  [MISTA] '{q}' -> {rota}")
    print(f"\nRoteador Ressonante v10: {ok1}/{len(CASOS)} | Mistas Top-2: {ok2}/{tot_m}")

    print("\n--- BUSCA ISOLADA + SINONIMOS AUTO-APRENDIDOS (OFFLINE, usar_web=False) ---")
    TESTES = [
        ("python", "exemplo python ler arquivo json"),
        ("js",     "exemplo javascript filtrar array"),
        ("ts",     "exemplo typescript interface usuario"),
        ("go",     "fibonacci em go"),
        ("java",   "exemplo java hashmap iterar"),
        ("cobol",  "emprestimo taxa transacao deposito limite validar"),
        ("cobol",  "deposito saque pagamento"),
        ("cobol",  "calcular juros conta"),
    ]
    for lg, q in TESTES:
        r = pv2.buscar(q, lang=lg, top_k=2, usar_web=False)
        top = r["hits"][0] if r["hits"] else {}
        print(f"  [{lg:<6}] {r['ms']:5.2f}ms | syn={r['sinonimos_novos']} | top={top.get('key', '-'):<44} ({top.get('quantum_resonance', 0.0):4.1f})")

    print("\n--- TESTE COM WIKIPEDIA LANGLINKS (usar_web=True) + TRAVA no_vault ---")
    for q in ("calcular juros conta", "saldo cliente transferencia", "validar cartao limite", "deposito saque pagamento"):
        r = pv2.buscar(q, lang="cobol", top_k=2, usar_web=True)
        top = r["hits"][0] if r["hits"] else {}
        print(f"  [cobol ] {r['ms']:6.1f}ms | syn={r['sinonimos_novos']} | top={top.get('key', '-'):<38} ({top.get('quantum_resonance', 0.0):4.1f})")

    print("\n--- REPETICAO EM CACHE (0 ms DE WEB!) ---")
    for q in ("calcular juros conta", "saldo cliente transferencia"):
        r = pv2.buscar(q, lang="cobol", top_k=2, usar_web=True)
        top = r["hits"][0] if r["hits"] else {}
        print(f"  [CACHE ] {r['ms']:5.2f}ms | top={top.get('key', '-'):<38} ({top.get('quantum_resonance', 0.0):4.1f})")
