# -*- coding: utf-8 -*-
import ast
import datetime
import shutil
import sys
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

ANTIGO_IMPORT = '''from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)'''

NOVO_IMPORT = ANTIGO_IMPORT + "\nfrom sandbox_frontend_doc import carregar_frontend_doc, extrair_snippet_frontend"

ANTIGO_MODULOS = '''        modulos_detectados = self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 1:'''

NOVO_MODULOS = '''        quer_frontend = bool(re.search(r"\\b(ts|typescript|tsx|jsx|react|html|css|javascript|frontend|js)\\b", low))
        modulos_detectados = [] if quer_frontend else self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 1:'''

ANTIGO_HIT = '''            chave_doc = h.get("key", "")
            mod_origem = self._extrair_modulo_de_origem(chave_doc)
            c_txt = h.get("content", "")'''

NOVO_HIT = '''            chave_doc = h.get("key", "")
            if quer_frontend and not chave_doc.startswith("frontend/"):
                continue
            mod_origem = self._extrair_modulo_de_origem(chave_doc)
            c_txt = h.get("content", "")

            if chave_doc.startswith("frontend/"):
                cand_fe, lang_fe = extrair_snippet_frontend(c_txt, chave_doc)
                if not cand_fe:
                    continue
                if termos_chave and not any(
                    t in cand_fe.lower() or t in chave_doc.lower() or t in c_txt.lower()
                    for t in termos_chave
                ):
                    self.ia.reforcar(-1.0)
                    continue
                ok_fe, err_fe = self._executar_em_sandbox_dinamico(cand_fe, lang_fe)
                if ok_fe:
                    self.ia.reforcar(2.0)
                    self._consolidar_engrama(prompt, cand_fe, chave_doc, linguagem=lang_fe)
                    ms = round((time.perf_counter() - t0) * 1000, 2)
                    return {
                        "tipo": "codigo",
                        "codigo": cand_fe,
                        "linguagem": lang_fe,
                        "origem": chave_doc,
                        "score": max(score, res_val),
                        "ms": ms,
                    }
                self.ia.reforcar(-1.0)
                tentativas_falhas.append((chave_doc, err_fe))
                continue'''

ANTIGO_BOOT_DOC = '''    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"Cofre PythonDoc: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")'''

NOVO_BOOT_DOC = ANTIGO_BOOT_DOC + '''

    fedoc_dir = Path("meu_cofre_mea/frontendDoc")
    if fedoc_dir.exists():
        n_fe_arqs, n_fe_blocos, ms_fe = carregar_frontend_doc(ia, fedoc_dir, max_arquivos=1000)
        print(f"Cofre FrontendDoc: {n_fe_arqs} arquivos | {n_fe_blocos} blocos em {ms_fe:.1f} ms.")'''


def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        sys.exit(1)

    src = ALVO.read_text(encoding="utf-8")
    if "carregar_frontend_doc" in src:
        print("[!] FrontendDoc ja esta integrado ao Chat_MEA_v8.py.")
        return

    pares = [
        ("import", ANTIGO_IMPORT, NOVO_IMPORT),
        ("modulos", ANTIGO_MODULOS, NOVO_MODULOS),
        ("hit", ANTIGO_HIT, NOVO_HIT),
        ("boot_doc", ANTIGO_BOOT_DOC, NOVO_BOOT_DOC),
    ]
    for nome, anc, _ in pares:
        if anc not in src:
            print(f"[-] Ancora '{nome}' nao encontrada. Abortando sem alterar {ALVO}.")
            sys.exit(1)

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = bkp_dir / f"{ALVO.stem}_pre_fedoc_{ts}.py"
    shutil.copy2(ALVO, bkp)
    print(f"[+] Backup salvo em: {bkp}")

    novo_src = src
    for _, anc, rep in pares:
        novo_src = novo_src.replace(anc, rep, 1)

    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Cofre FrontendDoc integrado ao Chat_MEA_v8.py e validado via ast.parse()!")


if __name__ == "__main__":
    main()