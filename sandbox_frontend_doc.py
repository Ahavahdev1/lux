# -*- coding: utf-8 -*-
import re
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI

_REGEX_FENCE_FE = re.compile(
    r"```(ts|typescript|tsx|jsx|js|javascript|html|css)\s*\n(.*?)```",
    flags=re.IGNORECASE | re.DOTALL,
)

_REGEX_FE_LINE = re.compile(
    r"(?m)^\s*(?:const\s+\w+|let\s+\w+|function\s+\w+|interface\s+\w+|type\s+\w+|export\s+|<!DOCTYPE|<html|<div|<section|body\s*\{|\.[a-zA-Z_-]+\s*\{)"
)

_MAPA_LANG_FE = {
    "ts": "ts",
    "typescript": "ts",
    "tsx": "tsx",
    "jsx": "jsx",
    "js": "js",
    "javascript": "js",
    "html": "html",
    "css": "css",
}


def extrair_snippet_frontend(texto: str, chave_doc: str = "") -> tuple[str, str]:
    m = _REGEX_FENCE_FE.search(texto)
    if m:
        lang_raw = m.group(1).lower()
        cod = m.group(2).strip()
        return cod, _MAPA_LANG_FE.get(lang_raw, "js")

    low_k = chave_doc.lower()
    for ext, lang in ((".tsx", "tsx"), (".ts", "ts"), (".jsx", "jsx"), (".html", "html"), (".css", "css"), (".js", "js")):
        if ext in low_k:
            return texto.strip(), lang

    if "<!doctype" in texto.lower() or "<html" in texto.lower():
        return texto.strip(), "html"
    if _REGEX_FE_LINE.search(texto):
        if "interface " in texto or ": number" in texto or ": string" in texto:
            return texto.strip(), "ts"
        if "{" in texto and ":" in texto and ";" in texto and "console.log" not in texto and "const " not in texto:
            return texto.strip(), "css"
        return texto.strip(), "js"
    return "", ""


def carregar_frontend_doc(ia: HybridEdgeAI, pasta: Path, max_arquivos: int = 1000):
    t0 = time.perf_counter()
    lote = []
    exts = ("*.md", "*.txt", "*.ts", "*.tsx", "*.js", "*.jsx", "*.html", "*.css")
    arquivos = []
    for ext in exts:
        arquivos.extend(pasta.rglob(ext))
    arquivos = sorted(set(arquivos))[:max_arquivos]

    for arq in arquivos:
        try:
            rel = arq.relative_to(pasta).as_posix()
            txt = arq.read_text(encoding="utf-8", errors="ignore")
            # Para .md/.txt divide por secoes '##' ou blocos em branco; para codigo puro mantem inteiro se curto
            if arq.suffix.lower() in (".md", ".txt"):
                blocos = [b.strip() for b in re.split(r"\n(?=#{1,3}\s)|\n\s*\n\s*\n", txt) if len(b.strip()) >= 40]
            else:
                blocos = [txt.strip()] if len(txt.strip()) >= 20 else []
            for idx, b in enumerate(blocos[:60], 1):
                lote.append((f"frontend/{rel} :: Bloco {idx}", b[:1800], "frontend_doc"))
        except Exception:
            pass

    if lote:
        ia.qrag.remember_batch(lote, auto_save=False)
        stop = {
            "that", "this", "with", "from", "have", "will", "para", "como",
            "mais", "pode", "sobre", "entre", "uma", "usar", "exemplo",
        }
        for _, conteudo, _ in lote[:1200]:
            palavras = re.findall(r"\b[a-zA-Z_]{3,}\b", conteudo.lower())
            tks = [p for p in palavras[:20] if p not in stop]
            for idx_t, tk in enumerate(tks):
                if tk not in ia.dicionario:
                    ia._registrar(tk, "logica", "m")
                if idx_t + 1 < len(tks):
                    nx = tks[idx_t + 1]
                    if tk != nx:
                        ia.sinapses.setdefault(tk, {})
                        ia.sinapses[tk][nx] = min(3.0, ia.sinapses[tk].get(nx, 0.0) + 0.15)

    ms = round((time.perf_counter() - t0) * 1000, 1)
    return len(arquivos), len(lote), ms