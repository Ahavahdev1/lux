# -*- coding: utf-8 -*-
import ast
import datetime
import re
import shutil
import sys
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

NOVO_EXPORTAR_LIB = r'''    def executar_comando_exportar_lib(self, arg: str = ""):
        if not self.memoria_engramas:
            print("[-] Nenhum engrama carregado para exportar.")
            return

        nome = arg.strip() if arg else "mea_certified_lib.py"
        destino = Path(nome)
        if not destino.is_absolute() and destino.parent == Path("."):
            destino = self.pasta_saida / destino
        if destino.suffix != ".py":
            destino = destino.with_suffix(".py")
        destino.parent.mkdir(parents=True, exist_ok=True)

        future_imports, imports_globais, funcoes_src = set(), set(), []
        nomes_usados, indice, ignorados = set(), {}, []

        for p_chave, dados in sorted(self.memoria_engramas.items()):
            if dados.get("linguagem", "python") != "python":
                ignorados.append((p_chave, f"linguagem {dados.get('linguagem')}"))
                continue
            codigo = str(dados.get("codigo") or "")
            origem = str(dados.get("origem") or "desconhecida")
            prompt_orig = str(dados.get("prompt_original") or p_chave)
            salvo_em = str(dados.get("salvo_em") or "")

            try:
                tree = ast.parse(codigo)
            except SyntaxError as e:
                ignorados.append((p_chave, f"SyntaxError: {e.msg}"))
                continue

            local_future, local_imports_ok, local_imports_adiados, corpo = set(), set(), [], []
            import_invalido = False

            for stmt in tree.body:
                if self._eh_bloco_main(stmt):
                    continue
                if isinstance(stmt, ast.ImportFrom) and stmt.level > 0:
                    import_invalido = True
                    break
                if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
                    local_future.add(ast.unparse(stmt))
                elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    imp_str = ast.unparse(stmt)
                    try:
                        exec(compile(imp_str, "<imp_check>", "exec"), {})
                        local_imports_ok.add(imp_str)
                    except Exception:
                        local_imports_adiados.append(stmt)
                else:
                    corpo.append(stmt)

            if import_invalido or not corpo:
                ignorados.append((p_chave, "import relativo ou sem corpo"))
                continue
            doc_txt = f"Prompt: {prompt_orig}\nOrigem: {origem}\nSalvo em: {salvo_em}"
            doc_node = ast.Expr(value=ast.Constant(value=doc_txt))

            if len(corpo) == 1 and isinstance(corpo[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_node = corpo[0]
                nome_orig = fn_node.name
                nome_final = self._nome_identificador_unico(nome_orig, p_chave, nomes_usados)
                fn_node.name = nome_final
                for sub in ast.walk(fn_node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == nome_orig:
                        sub.func.id = nome_final
                fn_node.body = [doc_node] + local_imports_adiados + fn_node.body
                alvo_node = fn_node
            else:
                nome_final = self._nome_identificador_unico(f"snippet_{p_chave}", p_chave, nomes_usados)
                wrapper = ast.parse(f"def {nome_final}():\n    pass\n").body[0]
                wrapper.body = [doc_node] + local_imports_adiados + corpo
                alvo_node = wrapper

            ast.fix_missing_locations(alvo_node)
            funcoes_src.append(ast.unparse(alvo_node))
            future_imports.update(local_future)
            imports_globais.update(local_imports_ok)
            indice[nome_final] = {"prompt": prompt_orig, "origem": origem, "salvo_em": salvo_em}

        if not funcoes_src:
            print(f"[-] Nenhum engrama Python exportavel ({len(ignorados)} ignorados).")
            return

        secoes = ["# -*- coding: utf-8 -*-", f"# Lib gerada: {datetime.datetime.now()}"]
        if future_imports:
            secoes.append("\n".join(sorted(future_imports)))
        if imports_globais:
            secoes.append("\n".join(sorted(imports_globais)))
        secoes.append("\n\n\n".join(funcoes_src))
        secoes.append(f"__all__ = {json.dumps(sorted(indice.keys()), indent=2)}")
        codigo_final = "\n\n".join(secoes) + "\n"

        # Valida sintaxe e importacao em escopo isolado antes de gravar
        try:
            ast.parse(codigo_final)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(compile(codigo_final, str(destino), "exec"), {"__name__": "mea_certified_lib_check"})
        except Exception as e:
            err_path = destino.with_suffix(".erro.py")
            err_path.write_text(codigo_final, encoding="utf-8")
            print(f"[-] Falha ao validar biblioteca gerada ({type(e).__name__}: {e}).")
            print(f"    Rascunho salvo para inspecao em: {err_path}")
            return

        if destino.exists():
            pasta_bkp = self.pasta_saida / "backups"
            pasta_bkp.mkdir(parents=True, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            (pasta_bkp / f"{destino.stem}_{ts}.py").write_bytes(destino.read_bytes())

        destino.write_text(codigo_final, encoding="utf-8")
        print(f"\n[+] Biblioteca exportada e validada (import OK): {destino}")
        print(f"    Funcoes Python: {len(funcoes_src)} | Ignorados: {len(ignorados)}")

'''


def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        sys.exit(1)

    src = ALVO.read_text(encoding="utf-8")
    padrao = r"[ \t]*def executar_comando_exportar_lib\(.*?(?=[ \t]*def _validar_css_basico\()"
    if not re.search(padrao, src, flags=re.DOTALL):
        print("[-] Bloco executar_comando_exportar_lib nao encontrado.")
        sys.exit(1)

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = bkp_dir / f"{ALVO.stem}_pre_fix_export_{ts}.py"
    shutil.copy2(ALVO, bkp)
    print(f"[+] Backup salvo em: {bkp}")

    novo_src = re.sub(padrao, lambda _: NOVO_EXPORTAR_LIB, src, count=1, flags=re.DOTALL)
    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] /exportar_lib corrigido e validado via ast.parse()!")


if __name__ == "__main__":
    main()