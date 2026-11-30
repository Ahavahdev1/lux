# -*- coding: utf-8 -*-
import re
import subprocess
import textwrap
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI

_REGEX_CODE_LINE = re.compile(
    r"(?m)^\s*(?:>>>\s|def\s+\w+|async\s+def\s+\w+|class\s+\w+|import\s+\w+|from\s+[\w.]+\s+import|with\s+)"
)


def limpar_snippet_copiavel(ev: str) -> str:
    linhas = ev.splitlines()
    # Caso 1: Bloco de 1 linha colada do Sphinx (ex: 'import asyncioasync def test():    ...')
    if len(linhas) == 1 and ("async def " in ev or "def " in ev or "    " in ev):
        s = ev
        s = re.sub(r"(import\s+[a-zA-Z0-9_]+)(?=(?:async\s+def|def|class)\s)", r"\1\n\n", s)
        s = re.sub(r"(\))\s*(?=(?:async\s+def|def|class|asyncio\.run)\b)", r"\1\n\n", s)
        s = re.sub(r"(:)\s{2,}", r"\1\n", s)
        s = re.sub(r"\s{4,}", r"\n", s)
        raw_lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
        reindented = []
        indent = 0
        for ln in raw_lines:
            if ln.startswith(("async def ", "def ", "class ", "asyncio.run(", "import ", "from ")):
                indent = 0
            reindented.append(("    " * indent) + ln)
            if ln.endswith(":"):
                indent += 1
        linhas = reindented

    # Caso 2: Formato doctest (>>> e ...)
    tem_prompt = any(ln.lstrip().startswith((">>> ", "... ")) for ln in linhas)
    if tem_prompt:
        cod = []
        for ln in linhas:
            st = ln.lstrip()
            if st.startswith(">>> "):
                cod.append(st[4:])
            elif st.startswith("... "):
                cod.append(st[4:])
            elif cod and st and not st.startswith(("Traceback", "File ")):
                cod.append(f"# -> {st}")
            elif not cod and st:
                # Preserva linhas de codigo anteriores ao >>> se houver (ex: @lru_cache\ndef ...)
                cod.append(ln.rstrip())
        linhas = cod

    # Caso 3: Linha 0 perdeu espacos no .strip() inicial enquanto linha 1+ mantiveram indentacao extra
    if len(linhas) > 1 and not linhas[0].startswith((" ", "\t")) and linhas[1].startswith((" ", "\t")):
        # Se a linha 0 nao abre bloco (:), alinha o corpo inteiro pela menor indentacao da linha 1+
        if not linhas[0].rstrip().endswith(":"):
            corpo = textwrap.dedent("\n".join(linhas[1:]))
            return (linhas[0].lstrip() + "\n" + corpo).strip()

    return textwrap.dedent("\n".join(linhas)).strip()


def _buscar_codigo_vizinho(ia: HybridEdgeAI, key_atual: str):
    if " :: Bloco " not in key_atual:
        return None
    arq, b_str = key_atual.rsplit(" :: Bloco ", 1)
    try:
        b_num = int(b_str)
    except ValueError:
        return None
    for prox in (b_num + 1, b_num + 2, b_num + 3):
        alvo = f"{arq} :: Bloco {prox}"
        try:
            idx = ia.qrag._keys.index(alvo)
            c_txt = ia.qrag._contents[idx]
            if _REGEX_CODE_LINE.search(c_txt):
                return c_txt
        except ValueError:
            pass
    return None


def carregar_pydoc(ia: HybridEdgeAI, pasta: Path, max_arquivos: int = 1000):
    t0 = time.perf_counter()
    lote = []
    arquivos = sorted(pasta.rglob("*.txt"))[:max_arquivos]

    for arq in arquivos:
        try:
            rel = arq.relative_to(pasta).as_posix()
            txt = arq.read_text(encoding="utf-8", errors="ignore")
            blocos = [b.strip() for b in re.split(r"\n\s*\n", txt) if len(b.strip()) >= 60]
            for idx, b in enumerate(blocos[:60], 1):
                lote.append((f"{rel} :: Bloco {idx}", b[:1400], "pydoc"))
        except Exception:
            pass

    if lote:
        ia.qrag.remember_batch(lote, auto_save=False)
        stop_en = {
            "that", "this", "with", "from", "have", "will", "which", "when", "where", "there",
            "their", "these", "those", "about", "into", "more", "some", "such", "only", "also",
            "other", "than", "then", "been", "were", "they", "what", "your", "para", "como",
            "mais", "pode", "sobre", "entre"
        }
        for _, conteudo, _ in lote[:1200]:
            palavras = re.findall(r"\b[a-zA-Z_]{4,}\b", conteudo.lower())
            tks = [p for p in palavras[:20] if p not in stop_en]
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


def main():
    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if not pydoc_dir.exists():
        print(f"[ERRO] Pasta {pydoc_dir} não encontrada!")
        return

    print("=" * 85)
    print("🐍 MEA EDGE AI APONTADA PARA A DOCUMENTAÇÃO OFICIAL DO PYTHON (SANDBOX)")
    print("=" * 85)
    print("[*] Indexando documentação do Python no Q-RAG 1M...")
    n_arqs, n_blocos, ms = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
    print(f"✅ [OK] {n_arqs} arquivos ({n_blocos} blocos) indexados em {ms} ms!\n")
    print("Faça qualquer pergunta sobre Python, código ou matemática! (ou digite 'sair')")
    print("-" * 85)

    ultimo_codigo = ""

    while True:
        try:
            q = input("\nDev > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        low = q.lower()
        if low == "sair":
            break
        if low == "copiar":
            if ultimo_codigo:
                subprocess.run(["clip"], input=ultimo_codigo.replace("\n", "\r\n"), text=True)
                print("📋 Código copiado para a Área de Transferência (Ctrl+V pronto)!")
            else:
                print("⚠️ Nenhum código recente para copiar.")
            continue
        if low == "+":
            ia.reforcar(+0.85)
            print("✨ Sinapses reforçadas (+)!")
            continue
        if low == "-":
            ia.reforcar(-2.20)
            print("⚠️ Rota penalizada (-)!")
            continue

        out = ia.responder(q)
        quer_codigo = any(k in low for k in ("exemplo", "codigo", "código", "code", "snippet", "como usar", "como fazer", "como criar"))

        if quer_codigo:
            hits = ia.qrag.recall(q, top_k=18)
            achou_cod = False
            for h in hits:
                c_txt = h.get("content", "")
                if h.get("quantum_resonance", 0) >= 45.0 and _REGEX_CODE_LINE.search(c_txt):
                    out["evidencia_qrag"] = c_txt
                    out["score_qrag"] = h["quantum_resonance"]
                    achou_cod = True
                    break
            if not achou_cod:
                for h in hits[:5]:
                    if h.get("quantum_resonance", 0) >= 45.0:
                        viz = _buscar_codigo_vizinho(ia, h.get("key", ""))
                        if viz:
                            out["evidencia_qrag"] = viz
                            out["score_qrag"] = h["quantum_resonance"]
                            break

        print(f"MEA PyDoc [{out['ms']}ms | Q-RAG {out['score_qrag']}%] > {out['sintese']}")
        ev = out.get("evidencia_qrag", "")
        if ev:
            if _REGEX_CODE_LINE.search(ev):
                ultimo_codigo = limpar_snippet_copiavel(ev)
                print("\n```python")
                print("\n".join(ultimo_codigo.splitlines()[:25]))
                print("```")
                print("   💡 (Digite 'copiar' para jogar este código direto no seu Ctrl+V!)")
            else:
                ev_limpa = ev.replace("\n", " ")[:260]
                print(f"   ↳ Evidência Oficial: \"{ev_limpa}...\"")


if __name__ == "__main__":
    main()
