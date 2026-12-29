# -*- coding: utf-8 -*-
import json
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from sandbox_qrag_borda import HybridEdgeAI
from mea_vault_cobol import carregar_vault_cbs_cofre

COBOL_NOISE = {
    "division", "section", "working", "storage", "procedure", "identification",
    "environment", "configuration", "linkage", "program", "perform", "display",
    "move", "value", "values", "compute", "accept", "stop", "exit", "call",
    "using", "from", "into", "with", "when", "then", "else", "end", "data",
    "file", "copy", "read", "write", "rewrite", "open", "close", "select",
    "assign", "status", "string", "unstring", "delimited", "size", "space",
    "spaces", "zero", "zeros", "zeroes", "high", "low", "true", "false",
    "until", "varying", "after", "thru", "through", "giving", "remainder",
    "rounded", "overflow", "invalid", "next", "sentence", "paragraph",
    "author", "date", "written", "compiled", "comp", "redefines", "occurs",
    "times", "indexed", "binary", "packed", "decimal", "numeric", "alpha",
    "also", "other", "evaluate", "goback", "initialize", "inspect", "tallying",
    "replacing", "leading", "trailing", "all", "not", "and", "for", "the",
    "this", "that", "here", "does", "have", "been", "will", "with", "your",
    "input", "output", "extend", "sequential", "random", "dynamic", "access",
    "mode", "record", "records", "keys", "organization", "line", "lines",
}

def norm_pt(s: str) -> str:
    rep = str.maketrans("áàâãäéèêëíìîïóòôõöúùûüçñ", "aaaaaeeeeiiiiooooouuuucn")
    return s.lower().translate(rep)

def ngrams(s: str, n: int = 3) -> set:
    if len(s) < n:
        return {s}
    return {s[i:i+n] for i in range(len(s) - n + 1)}

def score_cognato(pt: str, en: str) -> float:
    a, b = norm_pt(pt), en.lower()
    if a == b:
        return 1.0
    sm = SequenceMatcher(None, a, b).ratio()
    ga, gb = ngrams(a, 3), ngrams(b, 3)
    jac = len(ga & gb) / max(1, len(ga | gb))
    # Bonus de prefixo comum (ex: transferencia/transfer, validar/valid)
    pref = 0
    for ca, cb in zip(a, b):
        if ca == cb:
            pref += 1
        else:
            break
    p_ratio = pref / max(1, min(len(a), len(b)))
    return 0.45 * sm + 0.35 * jac + 0.20 * p_ratio

def wiki_pt_to_en(termo: str, timeout: int = 6):
    ua = "MEASoberano/10.0 (Zero-LLM Edge AI; +https://localhost)"
    # 1) Tenta titulo direto + redirects
    u = (
        "https://pt.wikipedia.org/w/api.php?action=query&redirects=1"
        "&prop=langlinks&lllang=en&format=json&utf8=1&titles="
        + urllib.parse.quote(termo)
    )
    req = urllib.request.Request(u, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8", errors="ignore"))
    pages = data.get("query", {}).get("pages", {})
    for pid, pinfo in pages.items():
        if pid == "-1":
            continue
        lls = pinfo.get("langlinks", [])
        if lls:
            en_title = lls[0].get("*", "")
            return pinfo.get("title", termo), en_title
    # 2) Fallback por search (pega termos sem acento ex: 'transferencia')
    us = (
        "https://pt.wikipedia.org/w/api.php?action=query&list=search&srlimit=1"
        "&format=json&utf8=1&srsearch=" + urllib.parse.quote_plus(termo)
    )
    req2 = urllib.request.Request(us, headers={"User-Agent": ua})
    with urllib.request.urlopen(req2, timeout=timeout) as r2:
        sd = json.loads(r2.read().decode("utf-8", errors="ignore"))
    hits = sd.get("query", {}).get("search", [])
    if hits:
        title = hits[0]["title"]
        u2 = (
            "https://pt.wikipedia.org/w/api.php?action=query&redirects=1"
            "&prop=langlinks&lllang=en&format=json&utf8=1&titles="
            + urllib.parse.quote(title)
        )
        req3 = urllib.request.Request(u2, headers={"User-Agent": ua})
        with urllib.request.urlopen(req3, timeout=timeout) as r3:
            d3 = json.loads(r3.read().decode("utf-8", errors="ignore"))
        for pid, pinfo in d3.get("query", {}).get("pages", {}).items():
            lls = pinfo.get("langlinks", [])
            if lls:
                return pinfo.get("title", title), lls[0].get("*", "")
    return termo, ""


# ---------------------------------------------------------------------------
# 1. VOCABULARIO REAL DO VAULTCBS (+ geral/*.cpy)
# ---------------------------------------------------------------------------
print("=" * 95)
print("1. VOCABULARIO REAL DO VAULTCBS + CATEGORIA REAL NO Q-RAG")
print("=" * 95)

ia = HybridEdgeAI()
vault_path = Path("bankPoC/cobol-banking-system")
n_a, n_b, ms_v = carregar_vault_cbs_cofre(ia, vault_path, max_arquivos=1000)
sample = ia.qrag.recall("account balance transfer interest card", top_k=5)
cats_cobol = sorted({h.get("category", "?") for h in sample})
print(f"VaultCBS carregado: {n_a} arqs | {n_b} blocos | {ms_v:.1f} ms")
print(f"Categoria(s) real(is) detectada(s): {cats_cobol}")
print(f"Top-1 EN direto: {sample[0]['key']} ({sample[0]['quantum_resonance']:.1f})" if sample else "Sem hit EN")

vocab = Counter()
for base in (vault_path, Path("meu_cofre_mea/geral")):
    if not base.exists():
        continue
    for arq in list(base.rglob("*.cob")) + list(base.rglob("*.cpy")) + list(base.rglob("*.cbl")):
        txt = arq.read_text(encoding="utf-8", errors="ignore")
        for tok in re.findall(r"[A-Za-z]{4,}", txt.lower()):
            if tok not in COBOL_NOISE:
                vocab[tok] += 1

# Considera tokens tecnicos reais (freq >= 2 ou >= 5 chars)
vocab_list = [t for t, c in vocab.items() if c >= 2 or len(t) >= 5]
print(f"Vocabulario unico (limpo): {len(vocab_list)} tokens | Top-25: {[t for t,_ in vocab.most_common(25)]}")


# ---------------------------------------------------------------------------
# 2. SINAL 1: COGNATO / N-GRAMA OFFLINE (ACERTOS E FALSOS POSITIVOS)
# ---------------------------------------------------------------------------
print("\n" + "=" * 95)
print("2. SINAL 1: RESSONANCIA DE COGNATOS (100% OFFLINE CONTRA VOCABULARIO REAL)")
print("=" * 95)

TERMOS_PT = [
    # Cognatos provaveis
    "transferencia", "cliente", "validar", "calcular", "transacao",
    "pagamento", "deposito", "autenticacao", "erro", "limite", "conta",
    # Nao-cognatos / dificeis (provam onde cognato NAO alcanca)
    "juros", "saldo", "emprestimo", "taxa", "cartao", "saque", "extrato",
]

cognato_map = {}
t_cog = time.perf_counter()
print(f"{'TERMO PT':<15} | {'TOP-1 (score)':<22} | {'TOP-2 (score)':<22} | PASS >=0.55")
print("-" * 95)
for pt in TERMOS_PT:
    scored = sorted(((score_cognato(pt, en), en) for en in vocab_list), reverse=True)
    s1, e1 = scored[0] if scored else (0.0, "-")
    s2, e2 = scored[1] if len(scored) > 1 else (0.0, "-")
    ok = "SIM" if s1 >= 0.55 else "nao"
    if s1 >= 0.55:
        cognato_map[pt] = e1
    print(f"{pt:<15} | {e1:<14} ({s1:.2f})  | {e2:<14} ({s2:.2f})  | {ok}")
ms_cog = (time.perf_counter() - t_cog) * 1000
print(f"\nTempo total p/ {len(TERMOS_PT)} termos x {len(vocab_list)} tokens: {ms_cog:.1f} ms ({ms_cog/len(TERMOS_PT):.2f} ms/termo)")


# ---------------------------------------------------------------------------
# 3. SINAL 2: CO-OCORRENCIA REAL NOS ARQUIVOS DO webDoc/
# ---------------------------------------------------------------------------
print("\n" + "=" * 95)
print("3. SINAL 2: CO-OCORRENCIA PT <-> EN NOS SEUS 6 ARQUIVOS webDoc/")
print("=" * 95)

wd = Path("meu_cofre_mea/webDoc")
if wd.exists():
    for arq in sorted(wd.glob("*.txt")):
        txt = arq.read_text(encoding="utf-8", errors="ignore")
        m_q = re.search(r"QUERY:\s*(.+)", txt)
        q_str = m_q.group(1).strip() if m_q else "-"
        code_blks = re.findall(r"\[CODE [^\]]+\]\n(.+?)(?=\n=== BLOCO ===|\Z)", txt, flags=re.S)
        en_toks = Counter()
        for cb in code_blks:
            for tk in re.findall(r"[A-Za-z_]{3,}", cb.lower()):
                if tk not in {"fmt", "main", "package", "import", "func", "return", "print", "println", "def", "const", "let", "var", "true", "false"}:
                    en_toks[tk] += 1
        print(f"  {arq.name:<48} | Q='{q_str[:38]}' | top_code={[t for t,_ in en_toks.most_common(6)]}")
else:
    print("  webDoc ausente.")


# ---------------------------------------------------------------------------
# 4. SINAL 3: WIKIPEDIA LANGLINKS PT->EN + IMPACTO NO RECALL (COM category_filter)
# ---------------------------------------------------------------------------
print("\n" + "=" * 95)
print("4. SINAL 3: WIKIPEDIA LANGLINKS PT->EN (NOS TERMOS DIFICEIS) & MATCH NO VAULTCBS")
print("=" * 95)

DIFICEIS = ["juros", "saldo", "emprestimo", "taxa", "cartao de credito", "saque", "extrato bancario", "conta bancaria", "transferencia bancaria", "limite"]
wiki_map = {}
for pt in DIFICEIS:
    try:
        t0 = time.perf_counter()
        pt_t, en_t = wiki_pt_to_en(pt)
        ms = (time.perf_counter() - t0) * 1000
        en_toks = [t for t in re.findall(r"[a-z]{4,}", en_t.lower()) if t not in {"bank", "banking", "finance", "financial"}]
        em_vocab = [t for t in en_toks if t in vocab or any(t in v for v in vocab_list)]
        if en_toks:
            wiki_map[norm_pt(pt.split()[0])] = " ".join(en_toks)
        print(f"  {pt:<23} -> PT='{pt_t}' | EN='{en_t}' ({ms:.0f} ms) | no_vault={em_vocab}")
    except Exception as e:
        print(f"  {pt:<23} -> [OFFLINE/ERRO]: {e}")
        break

print("\n" + "=" * 95)
print("5. IMPACTO REAL NO RECALL DO VAULTCBS (COM category_filter)")
print("=" * 95)

cat_filter = cats_cobol[0] if cats_cobol and cats_cobol[0] != "?" else None
QUERIES_COBOL = [
    "calcular juros conta",
    "saldo cliente transferencia",
    "validar cartao limite",
    "deposito saque pagamento",
    "emprestimo taxa transacao",
]

def expandir(q: str, mapa: dict) -> str:
    out = []
    for t in re.findall(r"[A-Za-zÀ-Úà-ú0-9_]+", q.lower()):
        tn = norm_pt(t)
        out.append(t)
        if tn in mapa:
            out.append(mapa[tn])
    return " ".join(out)

mapa_combinado = dict(cognato_map)
for k, v in wiki_map.items():
    if k not in mapa_combinado:
        mapa_combinado[k] = v

print(f"category_filter usado: {cat_filter!r}")
for q in QUERIES_COBOL:
    q_cog = expandir(q, cognato_map)
    q_mix = expandir(q, mapa_combinado)
    for tag, qq in (("RAW", q), ("COG", q_cog), ("MIX", q_mix)):
        hits = ia.qrag.recall(qq, top_k=2, category_filter=cat_filter)
        top = hits[0] if hits else {}
        print(f"  [{tag}] '{qq:<55}' -> {top.get('key', '-'):<36} ({top.get('quantum_resonance', 0.0):4.1f})")
    print("-" * 95)

print("[FIM DA VALIDACAO A FUNDO]")
