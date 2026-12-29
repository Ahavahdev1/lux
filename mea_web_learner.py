# -*- coding: utf-8 -*-
import gzip
import html
import json
import re
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path


USER_AGENT = "MEASoberano/9.0 (Zero-LLM Edge AI; +https://localhost)"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

PT_TO_EN_TERMS = {
    "soma": "sum add",
    "somar": "sum add",
    "subtrair": "subtract",
    "multiplicar": "multiply",
    "dividir": "divide",
    "inverter": "reverse",
    "reverso": "reverse",
    "ordenar": "sort",
    "buscar": "search find",
    "filtrar": "filter",
    "texto": "string",
    "palavra": "string",
    "numero": "number int",
    "numeros": "numbers",
    "arquivo": "file",
    "arquivos": "files",
    "pasta": "directory folder",
    "data": "date",
    "hora": "time",
    "tempo": "time",
    "lista": "slice array list",
    "dicionario": "map dict",
    "mapa": "map",
    "erro": "error",
    "banco": "bank database",
    "juros": "interest",
    "emprestimo": "loan",
    "taxa": "rate fee",
    "funcao": "function",
    "função": "function",
    "ola": "hello",
    "mundo": "world",
}

PT_STOP = {
    "como", "fazer", "usar", "crie", "gere", "monte", "escreva", "qual", "quem",
    "onde", "quando", "por", "que", "o", "a", "os", "as", "um", "uma", "em",
    "no", "na", "de", "do", "da", "para", "com", "sem", "e", "eh", "é", "ao",
    "exemplo", "codigo", "código", "script", "programa", "pesquise", "aprenda",
}


def traduzir_query_tecnica(query: str) -> tuple[str, list[str]]:
    tokens = re.findall(r"[A-Za-zÀ-Úà-ú0-9_+#.-]+", query.lower())
    out = []
    kw_match = []
    for t in tokens:
        if t in PT_TO_EN_TERMS:
            en = PT_TO_EN_TERMS[t]
            out.append(en)
            kw_match.extend(en.split())
        elif t not in PT_STOP:
            out.append(t)
            kw_match.append(t)
    return " ".join(out) or query, kw_match


def _http_get(url: str, timeout: int = 8, ua: str = USER_AGENT) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "gzip, deflate"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if resp.info().get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", errors="ignore")


class _HTMLExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.in_pre = False
        self.in_code = False
        self.text_parts = []
        self.code_blocks = []
        self._cur_code = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style", "nav", "footer", "noscript", "svg"):
            self.skip_depth += 1
        elif t == "pre":
            self.in_pre = True
            self._cur_code = []
        elif t == "code":
            self.in_code = True
            if not self.in_pre:
                self._cur_code = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style", "nav", "footer", "noscript", "svg"):
            self.skip_depth = max(0, self.skip_depth - 1)
        elif t == "pre":
            self.in_pre = False
            blk = html.unescape("".join(self._cur_code)).strip()
            if len(blk.splitlines()) >= 2 or len(blk) >= 20:
                self.code_blocks.append(blk)
            self._cur_code = []
        elif t == "code":
            self.in_code = False
            if not self.in_pre:
                blk = html.unescape("".join(self._cur_code)).strip()
                if "\n" in blk and len(blk) >= 20:
                    self.code_blocks.append(blk)
                self._cur_code = []
        elif t in ("p", "li", "h1", "h2", "h3", "div", "br"):
            self.text_parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        if self.in_pre or self.in_code:
            self._cur_code.append(data)
        else:
            s = " ".join(data.split())
            if s:
                self.text_parts.append(s + " ")


def extrair_texto_e_codigos(html_str: str) -> tuple[str, list[str]]:
    p = _HTMLExtractor()
    p.feed(html_str)
    texto = re.sub(r"\n{2,}", "\n", "".join(p.text_parts)).strip()
    return texto, p.code_blocks


def ranquear_codigos(codigos: list[str], kw_list: list[str], lang: str = "") -> list[str]:
    def _score(c: str) -> float:
        low = c.lower()
        linhas = [l for l in c.splitlines() if l.strip()]
        sc = min(len(linhas), 25) * 1.0
        if "func " in low or "def " in low or "procedure division" in low:
            sc += 12.0
        if "return " in low or "fmt.print" in low or "print(" in low or "console.log" in low:
            sc += 6.0
        if "package main" in low or "func main()" in low:
            sc += 5.0
        if len(linhas) <= 2 and "type " in low:
            sc -= 10.0
        for kw in kw_list:
            if len(kw) >= 3 and kw in low:
                sc += 4.0
        return sc
    return sorted(codigos, key=_score, reverse=True)


def detectar_linguagem_codigo(codigo: str, prompt: str = "") -> str:
    low_p = prompt.lower()
    low_c = codigo.lower()
    if "package " in low_c and ("func " in low_c or "fmt." in low_c):
        return "go"
    if "identification division" in low_c or "procedure division" in low_c:
        return "cobol"
    if "<html" in low_c or "<div" in low_c or "<!doctype html" in low_c:
        return "html"
    if "def " in low_c or ("import " in low_c and "import (" not in low_c and '"' not in low_c.split("import")[1][:15]):
        if "console.log" not in low_c and "function " not in low_c and "func " not in low_c:
            return "python"
    if "console.log" in low_c or "const " in low_c or "=>" in low_c:
        return "ts" if (": string" in low_c or ": number" in low_c or "interface " in low_c) else "js"
    if re.search(r"\b(go|golang)\b", low_p):
        return "go"
    if re.search(r"\b(cobol|gnucobol)\b", low_p):
        return "cobol"
    if re.search(r"\b(ts|typescript)\b", low_p):
        return "ts"
    if re.search(r"\b(js|javascript|node)\b", low_p):
        return "js"
    return "python"


def embrulhar_se_parcial(codigo: str, lang: str) -> str:
    c = codigo.strip()
    if lang == "go" and "package " not in c:
        needs_fmt = "fmt." in c or "func main()" not in c
        imp = 'import "fmt"\n' if needs_fmt and 'import "fmt"' not in c else ""
        if "func " in c and "func main()" not in c:
            m_fn = re.search(r"func\s+([A-Za-z0-9_]+)\s*\(([^)]*)\)", c)
            call_hint = f'fmt.Println("[OK] {m_fn.group(1)} compilado")' if m_fn else 'fmt.Println("[OK] Go snippet")'
            return f"package main\n{imp}\n{c}\n\nfunc main() {{\n    {call_hint}\n}}"
        if "func " not in c:
            return f"package main\n{imp}\nfunc main() {{\n{c}\n}}"
    return c


def buscar_wikipedia(query: str) -> list[dict]:
    resultados = []
    q_clean = re.sub(r"^(o que e|o que é|como funciona|explique|qual|quem|pesquise|aprenda)\s+", "", query.strip(), flags=re.I)
    # Tenta query completa e tambem sem a ultima palavra generica (ex: 'regulation d')
    candidatas = [q_clean]
    if len(q_clean.split()) >= 3:
        candidatas.append(" ".join(q_clean.split()[:-1]))

    for cand_q in candidatas:
        for lang in ("pt", "en"):
            try:
                u = (
                    f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search"
                    f"&srlimit=2&format=json&utf8=1&srsearch={urllib.parse.quote_plus(cand_q)}"
                )
                data = json.loads(_http_get(u, timeout=7, ua=USER_AGENT))
                hits = data.get("query", {}).get("search", [])
                if not hits:
                    continue
                title = hits[0]["title"]
                u_ext = (
                    f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts"
                    f"&exintro=1&explaintext=1&redirects=1&format=json&utf8=1&titles={urllib.parse.quote(title)}"
                )
                edata = json.loads(_http_get(u_ext, timeout=7, ua=USER_AGENT))
                pages = edata.get("query", {}).get("pages", {})
                for pid, pinfo in pages.items():
                    ext = (pinfo.get("extract") or "").strip()
                    kws = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", cand_q)]
                    blob = (title + " " + ext[:400]).lower()
                    hits_kw = sum(1 for k in kws if k in blob)
                    if ext and (not kws or (hits_kw >= 1 and (kws[0] in title.lower() or lang == "en" or hits_kw >= len(kws)))):
                        resultados.append({
                            "fonte": f"wikipedia_{lang}",
                            "titulo": title,
                            "url": f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}",
                            "texto": ext[:1600],
                            "codigos": [],
                        })
                        return resultados
            except Exception as e:
                print(f"    [web-trace] wikipedia_{lang}: {e}")
    return resultados


def buscar_ddg_instant(query: str) -> list[dict]:
    try:
        q_clean, _ = traduzir_query_tecnica(query)
        u = f"https://api.duckduckgo.com/?q={urllib.parse.quote_plus(q_clean)}&format=json&no_html=1&skip_disambig=1"
        data = json.loads(_http_get(u, timeout=7, ua=USER_AGENT))
        txt = (data.get("AbstractText") or "").strip()
        if not txt and data.get("RelatedTopics"):
            for rt in data["RelatedTopics"][:2]:
                if isinstance(rt, dict) and rt.get("Text"):
                    txt += rt["Text"] + "\n"
        if txt.strip():
            return [{
                "fonte": "duckduckgo_ia",
                "titulo": data.get("Heading") or q_clean,
                "url": data.get("AbstractURL") or "https://duckduckgo.com",
                "texto": txt.strip()[:1600],
                "codigos": [],
            }]
    except Exception as e:
        print(f"    [web-trace] ddg_instant: {e}")
    return []


def buscar_stackoverflow(query: str, lang_hint: str = "") -> list[dict]:
    resultados = []
    q_en, kw_list = traduzir_query_tecnica(query)
    q_tokens = [w for w in q_en.lower().split() if w not in ("golang", "python", "cobol", "javascript", "typescript") or w != lang_hint]
    if lang_hint == "go":
        q_tokens = [w for w in q_tokens if w not in ("go", "golang")]
    q_so = " ".join(q_tokens) or q_en
    try:
        tag_param = f"&tagged={urllib.parse.quote_plus(lang_hint)}" if lang_hint in ("go", "python", "cobol", "javascript", "typescript") else ""
        u = (
            "https://api.stackexchange.com/2.3/search/advanced?"
            f"order=desc&sort=votes&pagesize=4&site=stackoverflow&filter=withbody{tag_param}&q={urllib.parse.quote_plus(q_so)}"
        )
        data = json.loads(_http_get(u, timeout=8, ua=BROWSER_UA))
        items = data.get("items", [])
        qids = [str(it["question_id"]) for it in items if it.get("is_answered")][:3]
        if not qids:
            qids = [str(it["question_id"]) for it in items[:3]]
        if not qids:
            return []
        ans_u = (
            f"https://api.stackexchange.com/2.3/questions/{';'.join(qids)}/answers?"
            "order=desc&sort=votes&pagesize=6&site=stackoverflow&filter=withbody"
        )
        ans_data = json.loads(_http_get(ans_u, timeout=8, ua=BROWSER_UA))
        for ans in ans_data.get("items", []):
            texto, codigos = extrair_texto_e_codigos(ans.get("body", ""))
            codigos = ranquear_codigos(codigos, kw_list, lang_hint)
            if codigos or len(texto) > 60:
                resultados.append({
                    "fonte": "stackoverflow",
                    "titulo": f"SO_Q{ans.get('question_id')}_A{ans.get('answer_id')}",
                    "url": f"https://stackoverflow.com/a/{ans.get('answer_id')}",
                    "texto": texto[:1200],
                    "codigos": codigos,
                })
    except Exception as e:
        print(f"    [web-trace] stackoverflow: {e}")
    return resultados


def buscar_duckduckgo_html(query: str, max_pages: int = 2) -> list[dict]:
    resultados = []
    q_en, kw_list = traduzir_query_tecnica(query)
    try:
        u = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote_plus(q_en)}"
        page = _http_get(u, timeout=8, ua=BROWSER_UA)
        urls = re.findall(r'class="result__a"[^>]+href="([^"]+)"', page)
        clean_urls = []
        for raw_u in urls:
            if "uddg=" in raw_u:
                m = re.search(r"uddg=([^&]+)", raw_u)
                if m:
                    raw_u = urllib.parse.unquote(m.group(1))
            if raw_u.startswith("http") and "duckduckgo.com" not in raw_u:
                clean_urls.append(raw_u)
        for target_u in clean_urls[:max_pages]:
            try:
                sub_html = _http_get(target_u, timeout=7, ua=BROWSER_UA)
                texto, codigos = extrair_texto_e_codigos(sub_html)
                codigos = ranquear_codigos(codigos, kw_list)
                if texto or codigos:
                    resultados.append({
                        "fonte": "web",
                        "titulo": target_u.split("//", 1)[-1][:50],
                        "url": target_u,
                        "texto": texto[:1800],
                        "codigos": codigos[:6],
                    })
            except Exception:
                continue
    except Exception as e:
        print(f"    [web-trace] ddg_html: {e}")
    return resultados


def carregar_webdoc(ia, webdoc_dir: Path, max_arquivos: int = 1000) -> tuple[int, int, float]:
    t0 = time.perf_counter()
    if not webdoc_dir.exists():
        return 0, 0, 0.0
    lote, n_arqs = [], 0
    for arq in sorted(webdoc_dir.glob("*.txt"))[:max_arquivos]:
        n_arqs += 1
        conteudo = arq.read_text(encoding="utf-8", errors="ignore")
        blocos = [b.strip() for b in re.split(r"\n=== BLOCO ===\n", conteudo) if b.strip()]
        for idx, blk in enumerate(blocos):
            lote.append((f"webdoc/{arq.stem}#b{idx}", blk, "webdoc"))
    if lote:
        ia.qrag.remember_batch(lote, auto_save=False)
    ms = (time.perf_counter() - t0) * 1000.0
    return n_arqs, len(lote), ms


def salvar_conhecimento_web(ia, webdoc_dir: Path, query: str, docs: list[dict], lang: str = "general") -> Path | None:
    if not docs:
        return None
    webdoc_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", query.lower()).strip("_")[:48] or "web_topic"
    destino = webdoc_dir / f"{lang}_{slug}.txt"

    blocos_txt = [f"QUERY: {query}\nLANG: {lang}\nDATA: {time.strftime('%Y-%m-%d %H:%M:%S')}"]
    lote_qrag = []
    for i, d in enumerate(docs):
        if d.get("texto"):
            bloco_t = f"[FONTE: {d['url']}]\n{d['texto']}"
            blocos_txt.append(bloco_t)
            lote_qrag.append((f"webdoc/{destino.stem}#t{i}", bloco_t, "webdoc"))
            for sent in re.split(r"[.!?]\s+", d["texto"])[:3]:
                if len(sent.split()) >= 4:
                    ia.ensinar(sent, categoria="web_learned")
        for j, c in enumerate(d.get("codigos", [])):
            bloco_c = f"[CODE {lang.upper()} | {d['url']}]\n{c}"
            blocos_txt.append(bloco_c)
            lote_qrag.append((f"webdoc/{destino.stem}#c{i}_{j}", bloco_c, "webdoc"))

    destino.write_text("\n=== BLOCO ===\n".join(blocos_txt), encoding="utf-8")
    if lote_qrag:
        ia.qrag.remember_batch(lote_qrag, auto_save=False)
    return destino
