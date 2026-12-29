# -*- coding: utf-8 -*-
import re
import sys
import time
from pathlib import Path

from Chat_MEA_v8 import AssistenteMEASoberanoV6, _ajuda, _executar_otimizacao_qubo, _ler_bloco_multilinha
from mea import QuantumFractalMemory1M
from mea_repair_engine import EpisodicQRAG, analisar_codigo_ast
from mea_web_learner import (
    buscar_duckduckgo_html,
    buscar_stackoverflow,
    buscar_ddg_instant,
    buscar_wikipedia,
    carregar_webdoc,
    detectar_linguagem_codigo,
    embrulhar_se_parcial,
    salvar_conhecimento_web,
)
from sandbox_frontend_doc import carregar_frontend_doc
from sandbox_python_doc import carregar_pydoc
from sandbox_qrag_borda import HybridEdgeAI


class AssistenteMEASoberanoV9(AssistenteMEASoberanoV6):
    def __init__(self, ia: HybridEdgeAI, eqrag: EpisodicQRAG, webdoc_dir: Path = Path("meu_cofre_mea/webDoc")):
        super().__init__(ia, eqrag)
        self.webdoc_dir = webdoc_dir
        self.webdoc_dir.mkdir(parents=True, exist_ok=True)
        self.auto_web = True

    def _detectar_lang_alvo(self, prompt: str) -> str:
        low = prompt.lower()
        if re.search(r"\b(go|golang)\b", low): return "go"
        if re.search(r"\b(cobol|gnucobol)\b", low): return "cobol"
        if re.search(r"\b(ts|typescript)\b", low): return "ts"
        if re.search(r"\b(js|javascript|node)\b", low): return "js"
        if re.search(r"\b(html|css)\b", low): return "html"
        if re.search(r"\b(ruby)\b", low): return "ruby"
        return "python"

    def aprender_na_web(self, prompt: str, forcar_codigo: bool = False) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()
        quer_codigo = forcar_codigo or any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar", "como fazer",
            "crie", "gere", "programa", "pipeline", "monte", "funcao", "função",
            "code", "example", "snippet", "go", "golang", "cobol", "python", "js", "ts",
        ))
        lang_alvo = self._detectar_lang_alvo(prompt)

        print(f"  [WEB-LEARNER v9] Pesquisando na internet ({'CODIGO ' + lang_alvo.upper() if quer_codigo else 'CONCEITO'})...")
        docs = []
        if quer_codigo:
            docs.extend(buscar_stackoverflow(prompt, lang_hint=lang_alvo))
        if not docs:
            docs.extend(buscar_wikipedia(prompt))
        if not docs:
            docs.extend(buscar_ddg_instant(prompt))
        if not docs or (quer_codigo and not any(d.get("codigos") for d in docs)):
            docs.extend(buscar_duckduckgo_html(prompt, max_pages=2))

        if not docs:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"tipo": "ood", "texto": "[WEB-LEARNER]: Nao foi possivel obter resultados da web agora.", "score": 0.0, "ms": ms}

        arq_salvo = salvar_conhecimento_web(self.ia, self.webdoc_dir, prompt, docs, lang=lang_alvo if quer_codigo else "conceito")

        # Se for pedido de codigo: valida candidatos da web no SANDBOX antes de certificar!
        if quer_codigo:
            for d in docs:
                for raw_code in d.get("codigos", []):
                    lang = detectar_linguagem_codigo(raw_code, prompt)
                    cand = embrulhar_se_parcial(raw_code, lang)
                    ok, out = self._executar_em_sandbox_dinamico(cand, lang)
                    if not ok and lang == "python":
                        curado = self._aprender_com_erro(out, cand)
                        if curado:
                            ok, out = self._executar_em_sandbox_dinamico(curado, lang)
                            if ok:
                                cand = curado
                    if ok:
                        self.ia.reforcar(2.0)
                        self._consolidar_engrama(prompt, cand, f"WebLearner ({d['url']})", linguagem=lang)
                        ms = round((time.perf_counter() - t0) * 1000, 2)
                        return {
                            "tipo": "codigo",
                            "codigo": cand,
                            "linguagem": lang,
                            "origem": f"WebLearner + Sandbox ({d['url']})",
                            "score": 95.0,
                            "ms": ms,
                            "web_indexed": str(arq_salvo),
                        }

        # Se nao houve codigo validavel no sandbox, retorna o resumo indexado no Q-RAG!
        self.ia.reforcar(1.5)
        resumo = docs[0].get("texto", "").strip()
        if not resumo and docs[0].get("codigos"):
            resumo = "Snippet encontrado na web (nao passou no sandbox automatico, mas indexado no Q-RAG):\n" + docs[0]["codigos"][0]
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "tipo": "conceito",
            "texto": f"[INDEXADO NO COFRE WEB -> {arq_salvo.name if arq_salvo else 'RAM'}]\nFonte: {docs[0]['url']}\n\n{resumo}",
            "score": 90.0,
            "ms": ms,
        }

    def processar_pedido(self, prompt: str) -> dict:
        low = prompt.lower()
        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar", "como fazer",
            "crie", "gere", "programa", "pipeline", "monte", "funcao", "função",
            "code", "example", "snippet",
        ))
        lang_alvo = self._detectar_lang_alvo(prompt)

        # Se pediu codigo explicitamente em Go/COBOL/Ruby, nao deixa cair no pythonDoc da v8!
        if quer_codigo and lang_alvo in ("go", "cobol", "ruby"):
            p_chave = self._normalizar_prompt(prompt)
            engrama, sim = self._buscar_engrama_similar(p_chave)
            if engrama is not None and engrama.get("linguagem") == lang_alvo:
                return {
                    "tipo": "codigo",
                    "codigo": engrama["codigo"],
                    "linguagem": lang_alvo,
                    "origem": f"Memoria Episodica O(1) ({engrama['origem']})",
                    "score": round(sim * 100.0, 1),
                    "ms": 0.1,
                    "o1": True,
                }
            # Tenta primeiro nos webDocs ja aprendidos no Q-RAG
            for h in self.ia.qrag.recall(prompt, top_k=15):
                chave = h.get("key", "")
                if not chave.startswith("webdoc/"):
                    continue
                c_txt = h.get("content", "")
                if f"[CODE {lang_alvo.upper()}" not in c_txt:
                    continue
                cand = c_txt.split("\n", 1)[1] if "\n" in c_txt else c_txt
                cand = embrulhar_se_parcial(cand, lang_alvo)
                ok, _ = self._executar_em_sandbox_dinamico(cand, lang_alvo)
                if ok:
                    self._consolidar_engrama(prompt, cand, chave, linguagem=lang_alvo)
                    return {
                        "tipo": "codigo",
                        "codigo": cand,
                        "linguagem": lang_alvo,
                        "origem": chave,
                        "score": h.get("quantum_resonance", 90.0),
                        "ms": 5.0,
                    }
            if self.auto_web:
                return self.aprender_na_web(prompt, forcar_codigo=True)
            return {"tipo": "ood", "texto": f"Sem snippet {lang_alvo.upper()} no cofre local.", "score": 0.0, "ms": 0.0}

        res = super().processar_pedido(prompt)
        if res.get("tipo") == "conceito":
            resp_ia = self.ia.responder(prompt)
            ev = resp_ia.get("evidencia_qrag", "").strip()
            if ev:
                res["texto"] = f"{res['texto']}\n\n[EVIDENCIA Q-RAG]:\n{ev[:900]}" 
        if res.get("tipo") == "ood" and self.auto_web:
            return self.aprender_na_web(prompt)
        return res


def main():
    print("=" * 95)
    print("CHAT MEA SOBERANO v9 — AUTO-INDEXACAO WEB + Q-RAG 1M + SANDBOX POLIGLOTA (ZERO-LLM)")
    print("=" * 95)
    t_boot = time.perf_counter()

    ia = HybridEdgeAI()
    ia.ensinar("voce e mea, guardia quantica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligencia de borda fractal deterministica orientada a ast")

    for label, loader, path in [
        ("PythonDoc", carregar_pydoc, Path("meu_cofre_mea/pythonDoc")),
        ("FrontendDoc", carregar_frontend_doc, Path("meu_cofre_mea/frontendDoc")),
        ("WebDoc", carregar_webdoc, Path("meu_cofre_mea/webDoc")),
    ]:
        if path.exists():
            n_a, n_b, ms_i = loader(ia, path, max_arquivos=1000)
            print(f"Cofre {label:<11}: {n_a} arquivos | {n_b} blocos em {ms_i:.1f} ms.")

    base_qrag = None
    for cdir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        if (cdir / "meta_regras.json").exists():
            base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            base_qrag.load_snapshot(str(cdir))
            base_qrag.warmup()
            print(f"Q-RAG Reparo base: `{cdir}` carregado.")
            break

    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV9(ia, eqrag)
    print(f"Engramas Chat: {len(chat.memoria_engramas)} | Regras Reparo: {len(eqrag.entries)} | Auto-Web: ON")
    print(f"MEA v9 pronta em {(time.perf_counter() - t_boot)*1000:.0f} ms! Comandos extra: `/pesquisar <tema>`, `/web on|off`, `/ajuda`")
    print("-" * 95)

    contador = 1
    while True:
        try:
            pedido = input("\nVoce: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando sessao MEA v9.")
            break
        if not pedido:
            continue
        if pedido.lower() in ("sair", "exit", "quit"):
            break
        if pedido.lower() in ("/ajuda", "/help", "ajuda"):
            print(_ajuda())
            print("  /pesquisar <tema>                   -> Pesquisa na web, valida no sandbox e indexa no cofre")
            print("  /web on|off                         -> Liga/desliga auto-pesquisa quando cair em OOD")
            continue
        if pedido.lower() == "/web on":
            chat.auto_web = True
            print("[+] Auto-Pesquisa Web ATIVADA.")
            continue
        if pedido.lower() == "/web off":
            chat.auto_web = False
            print("[-] Auto-Pesquisa Web DESATIVADA (modo 100% offline).")
            continue
        if pedido.lower() == "/cerebro":
            chat.executar_comando_cerebro()
            print(f"  ? Docs Web Aprendidos (webDoc/) : {len(list(chat.webdoc_dir.glob('*.txt')))} arquivos")
            continue
        if pedido.lower() == "/memorias":
            print(f"Engramas: {len(chat.memoria_engramas)} | WebDocs: {len(list(chat.webdoc_dir.glob('*.txt')))} | Q-RAG Docs: {ia.qrag._n_docs}")
            continue
        if pedido.lower().startswith("/pesquisar "):
            res = chat.aprender_na_web(pedido[11:].strip())
        elif pedido.lower().startswith("/aprender "):
            chat.executar_comando_aprender(pedido[9:].strip())
            continue
        elif pedido.lower().startswith("/reparar"):
            partes = pedido[8:].strip().split()
            res = chat.processar_reparo("", args_extra=partes) if len(partes) >= 2 else chat.processar_reparo(_ler_bloco_multilinha())
        elif pedido.lower().startswith("/ler"):
            arg = pedido[4:].strip()
            print(analisar_codigo_ast(Path(arg).read_text(encoding="utf-8-sig"), titulo=arg) if (arg and Path(arg).exists()) else analisar_codigo_ast(_ler_bloco_multilinha(), titulo="snippet"))
            continue
        elif pedido.lower().startswith("/otimizar"):
            _executar_otimizacao_qubo(pedido[9:])
            continue
        elif pedido.lower().startswith("/arc"):
            chat.executar_comando_arc(pedido[4:].strip())
            continue
        elif pedido.lower().startswith("/exportar_lib"):
            chat.executar_comando_exportar_lib(pedido[13:].strip())
            continue
        else:
            res = chat.processar_pedido(pedido)

        if res["tipo"] == "reparo":
            r = res["res"]
            print(f"\nMEA [AUTO-REPARO {r['tipo']}] ({r['ms']} ms):")
            print(res["codigo"])
        elif res["tipo"] == "codigo":
            lang_res = res.get("linguagem", "python")
            ext = {"python": ".py", "js": ".js", "ts": ".ts", "html": ".html", "css": ".css", "go": ".go", "cobol": ".cob"}.get(lang_res, ".txt")
            tag_o1 = " [ENGRAMA O(1)]" if res.get("o1") else ""
            print(f"\nMEA v9 ({res['ms']} ms | Q-RAG: {res['score']:.1f}% | {lang_res.upper()}){tag_o1} [{res.get('origem','')}]:")
            print(res["codigo"])
            nome_arq = chat.pasta_saida / f"script_mea_v9_{contador:02d}{ext}"
            nome_arq.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"\nSalvo em: {nome_arq}\n[EXECUCAO SANDBOX {lang_res.upper()}]:")
            ok_r, out_r = chat._executar_em_sandbox_dinamico(res["codigo"], lang_res)
            print(out_r if out_r else f"[{'PASSOU' if ok_r else 'FALHOU'}]")
        else:
            print(f"\nMEA v9 ({res['ms']} ms | Score: {res['score']:.1f}%):\n{res['texto']}")
        print("-" * 95)


if __name__ == "__main__":
    main()
