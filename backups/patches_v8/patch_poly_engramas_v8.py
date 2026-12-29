# -*- coding: utf-8 -*-
import ast
import datetime
import shutil
import sys
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

ANTIGO_CONSOLIDAR = '''    def _consolidar_engrama(self, prompt: str, codigo: str, origem: str):
        p_chave = self._normalizar_prompt(prompt)
        engrama_id = hashlib.sha256(p_chave.encode("utf-8")).hexdigest()[:12]
        dados = {
            "prompt_chave": p_chave,
            "prompt_original": prompt,
            "origem": origem,
            "codigo": codigo,
            "salvo_em": datetime.datetime.now().isoformat(),
        }'''

NOVO_CONSOLIDAR = '''    def _consolidar_engrama(self, prompt: str, codigo: str, origem: str, linguagem: str = "python"):
        p_chave = self._normalizar_prompt(prompt)
        engrama_id = hashlib.sha256(p_chave.encode("utf-8")).hexdigest()[:12]
        dados = {
            "prompt_chave": p_chave,
            "prompt_original": prompt,
            "origem": origem,
            "linguagem": linguagem,
            "codigo": codigo,
            "salvo_em": datetime.datetime.now().isoformat(),
        }'''

ANTIGO_EXPORT_LOOP = '''        for p_chave, dados in sorted(self.memoria_engramas.items()):
            codigo = str(dados.get("codigo") or "")'''

NOVO_EXPORT_LOOP = '''        for p_chave, dados in sorted(self.memoria_engramas.items()):
            if dados.get("linguagem", "python") != "python":
                ignorados.append((p_chave, f"linguagem {dados.get('linguagem')}"))
                continue
            codigo = str(dados.get("codigo") or "")'''

ANTIGO_RECALL = '''        if engrama is not None:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            tag_sim = "O(1)" if sim == 1.0 else f"Similaridade {sim*100:.0f}%"
            return {"tipo": "codigo", "codigo": engrama["codigo"], "origem": f"Memoria Episodica {tag_sim} ({engrama['origem']})", "score": round(sim * 100.0, 1), "ms": ms, "o1": True}'''

NOVO_RECALL = '''        if engrama is not None:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            tag_sim = "O(1)" if sim == 1.0 else f"Similaridade {sim*100:.0f}%"
            return {
                "tipo": "codigo",
                "codigo": engrama["codigo"],
                "linguagem": engrama.get("linguagem", "python"),
                "origem": f"Memoria Episodica {tag_sim} ({engrama['origem']})",
                "score": round(sim * 100.0, 1),
                "ms": ms,
                "o1": True,
            }'''

AJUDA_ANTIGA = "  /exec <py|js|ts|tsx|html|css|go..>  -> Executa/valida codigo no sandbox poliglota"
AJUDA_NOVA = (
    "  /exec <lang> [conceito]             -> Executa no sandbox (se passar e tiver conceito, salva engrama)\n"
    "  /aprender_poly <lang> <conceito>    -> Valida bloco na linguagem alvo e grava engrama poliglota"
)

ANTIGO_EXEC_CMD = '''        if pedido.lower().startswith("/exec"):
            lang = pedido[5:].strip().lower() or "python"
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} abaixo (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            tag_ex = "PASSOU" if ok else "FALHOU"
            print(f"\\nMEA [SANDBOX {lang.upper()} | {tag_ex}] ({ms_ex:.1f} ms):\\n{out}")
            print("-" * 95)
            continue'''

NOVO_EXEC_CMD = '''        if pedido.lower().startswith("/aprender_poly"):
            partes_poly = pedido[14:].strip().split(None, 1)
            if len(partes_poly) < 2:
                print("[-] Uso: /aprender_poly <linguagem> <conceito>  (ex: /aprender_poly ts soma_tipada)")
                continue
            lang, conceito = partes_poly[0].lower(), partes_poly[1].strip()
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} para `{conceito}` (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            if ok:
                chat._consolidar_engrama(conceito, bloco, f"Ensino Poliglota ({lang})", linguagem=lang)
                print(f"[+] Engrama {lang.upper()} `{conceito}` validado ({ms_ex:.1f} ms) e gravado no cofre!")
                if out:
                    print(f"[SAIDA]:\\n{out}")
            else:
                print(f"[-] Falhou no sandbox {lang.upper()} ({ms_ex:.1f} ms) — NAO foi salvo:\\n{out}")
            print("-" * 95)
            continue
        if pedido.lower().startswith("/exec"):
            partes_ex = pedido[5:].strip().split(None, 1)
            lang = partes_ex[0].lower() if partes_ex else "python"
            conceito = partes_ex[1].strip() if len(partes_ex) > 1 else ""
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} abaixo (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            tag_ex = "PASSOU" if ok else "FALHOU"
            print(f"\\nMEA [SANDBOX {lang.upper()} | {tag_ex}] ({ms_ex:.1f} ms):\\n{out}")
            if ok and conceito:
                chat._consolidar_engrama(conceito, bloco, f"Sandbox Poliglota ({lang})", linguagem=lang)
                print(f"[+] Engrama {lang.upper()} `{conceito}` salvo no cofre!")
            print("-" * 95)
            continue'''

ANTIGO_SAIDA_CODIGO = '''        elif res["tipo"] == "codigo":
            tag_o1 = " [ENGRAMA]" if res.get("o1") else ""
            print(f"\\nMEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%){tag_o1}:")
            print(res["codigo"])
            nome_arq = chat.pasta_saida / f"script_mea_{contador:02d}.py"
            nome_arq.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"\\nSalvo em: {nome_arq}\\n[EXECUCAO SANDBOX]:")
            exec(compile(res["codigo"], str(nome_arq), "exec"), {"__name__": "__main__"})'''

NOVO_SAIDA_CODIGO = '''        elif res["tipo"] == "codigo":
            lang_res = res.get("linguagem", "python")
            ext_map = {
                "python": ".py", "js": ".js", "ts": ".ts", "tsx": ".tsx",
                "jsx": ".jsx", "html": ".html", "css": ".css",
                "go": ".go", "ruby": ".rb", "cobol": ".cob",
            }
            ext_res = ext_map.get(lang_res, ".txt")
            tag_o1 = " [ENGRAMA]" if res.get("o1") else ""
            tag_lang = f" [{lang_res.upper()}]" if lang_res != "python" else ""
            print(f"\\nMEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%){tag_o1}{tag_lang}:")
            print(res["codigo"])
            nome_arq = chat.pasta_saida / f"script_mea_{contador:02d}{ext_res}"
            nome_arq.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"\\nSalvo em: {nome_arq}\\n[EXECUCAO SANDBOX {lang_res.upper()}]:")
            if lang_res == "python":
                exec(compile(res["codigo"], str(nome_arq), "exec"), {"__name__": "__main__"})
            else:
                ok_r, out_r = chat._executar_em_sandbox_dinamico(res["codigo"], lang_res)
                print(out_r if out_r else f"[{'PASSOU' if ok_r else 'FALHOU'}]")'''


def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        sys.exit(1)

    src = ALVO.read_text(encoding="utf-8")
    if 'pedido.lower().startswith("/aprender_poly")' in src:
        print("[!] Engramas poliglotas ja estao implementados.")
        return

    pares = [
        ("consolidar", ANTIGO_CONSOLIDAR, NOVO_CONSOLIDAR),
        ("export_loop", ANTIGO_EXPORT_LOOP, NOVO_EXPORT_LOOP),
        ("recall", ANTIGO_RECALL, NOVO_RECALL),
        ("ajuda", AJUDA_ANTIGA, AJUDA_NOVA),
        ("exec_cmd", ANTIGO_EXEC_CMD, NOVO_EXEC_CMD),
        ("saida_codigo", ANTIGO_SAIDA_CODIGO, NOVO_SAIDA_CODIGO),
    ]

    for nome, antigo, _ in pares:
        if antigo not in src:
            print(f"[-] Ancora '{nome}' nao encontrada. Abortando sem alterar {ALVO}.")
            sys.exit(1)

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = bkp_dir / f"{ALVO.stem}_pre_poly_engramas_{ts}.py"
    shutil.copy2(ALVO, bkp)
    print(f"[+] Backup salvo em: {bkp}")

    novo_src = src
    for _, antigo, novo in pares:
        novo_src = novo_src.replace(antigo, novo, 1)

    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Engramas Poliglotas integrados e validados via ast.parse()!")


if __name__ == "__main__":
    main()