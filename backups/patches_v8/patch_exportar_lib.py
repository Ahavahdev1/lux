# -*- coding: utf-8 -*-
import ast
import json
import re
import hashlib
import contextlib
import io
import shutil
import datetime
import sys
from pathlib import Path

# Configuração dos arquivos
ALVO = Path("Chat_MEA_v6.py")
DIR_BKP = Path("backups")

# O código que será injetado no seu Assistente
NOVO_METODO = r'''
    def _eh_bloco_main(self, node: ast.stmt) -> bool:
        if not isinstance(node, ast.If):
            return False
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.ops[0], ast.Eq)
            and len(test.comparators) == 1
        ):
            left, right = test.left, test.comparators[0]
            return (
                isinstance(left, ast.Name)
                and left.id == "__name__"
                and isinstance(right, ast.Constant)
                and right.value == "__main__"
            )
        return False

    def _nome_identificador_unico(self, base: str, chave: str, usados: set[str]) -> str:
        import keyword
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", base.lower()).strip("_")[:40]
        if not slug or slug[0].isdigit() or keyword.iskeyword(slug):
            slug = f"fn_{slug}"
        if slug not in usados and slug.isidentifier() and not keyword.iskeyword(slug):
            usados.add(slug)
            return slug
        sufixo = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:6]
        cand = f"{slug}_{sufixo}"
        while cand in usados:
            sufixo = hashlib.sha256((chave + cand).encode("utf-8")).hexdigest()[:6]
            cand = f"{slug}_{sufixo}"
        usados.add(cand)
        return cand

    def executar_comando_exportar_lib(self, arg: str = ""):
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
            codigo = str(dados.get("codigo") or "")
            origem = str(dados.get("origem") or "desconhecida")
            prompt_orig = str(dados.get("prompt_original") or p_chave)
            salvo_em = str(dados.get("salvo_em") or "")

            try:
                tree = ast.parse(codigo)
            except SyntaxError as e:
                ignorados.append((p_chave, f"SyntaxError: {e.msg}"))
                continue

            local_future, local_imports, corpo = set(), set(), []
            import_invalido = False

            for stmt in tree.body:
                if self._eh_bloco_main(stmt): continue
                if isinstance(stmt, ast.ImportFrom) and stmt.level > 0:
                    import_invalido = True; break
                if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
                    local_future.add(ast.unparse(stmt))
                elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    local_imports.add(ast.unparse(stmt))
                else: corpo.append(stmt)

            if import_invalido or not corpo: continue
            doc_txt = f"Prompt: {prompt_orig}\nOrigem: {origem}\nSalvo em: {salvo_em}"

            if len(corpo) == 1 and isinstance(corpo[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_node = corpo[0]; nome_orig = fn_node.name
                nome_final = self._nome_identificador_unico(nome_orig, p_chave, nomes_usados)
                fn_node.name = nome_final
                for sub in ast.walk(fn_node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == nome_orig:
                        sub.func.id = nome_final
                fn_node.body.insert(0, ast.Expr(value=ast.Constant(value=doc_txt)))
                alvo_node = fn_node
            else:
                nome_final = self._nome_identificador_unico(f"snippet_{p_chave}", p_chave, nomes_usados)
                wrapper = ast.parse(f"def {nome_final}():\n    pass\n").body[0]
                wrapper.body = [ast.Expr(value=ast.Constant(value=doc_txt))] + corpo
                alvo_node = wrapper

            ast.fix_missing_locations(alvo_node)
            funcoes_src.append(ast.unparse(alvo_node))
            future_imports.update(local_future); imports_globais.update(local_imports)
            indice[nome_final] = {"prompt": prompt_orig, "origem": origem, "salvo_em": salvo_em}

        secoes = ["# -*- coding: utf-8 -*-", f"# Lib gerada: {datetime.datetime.now()}"]
        if future_imports: secoes.append("\n".join(sorted(future_imports)))
        if imports_globais: secoes.append("\n".join(sorted(imports_globais)))
        secoes.append("\n\n\n".join(funcoes_src))
        secoes.append(f"__all__ = {json.dumps(sorted(indice.keys()), indent=2)}")
        
        destino.write_text("\n\n".join(secoes) + "\n", encoding="utf-8")
        print(f"\n[+] Biblioteca exportada: {destino}")
'''

# Âncoras para encontrar onde injetar
ANCHOR_METODO = "    def processar_pedido(self, prompt: str) -> dict:"
ANCHOR_AJUDA = "-> Exibe o raio-X sinaptico e estatisticas da IA"
NOVO_AJUDA = "\n  /exportar_lib [arquivo.py]          -> Exporta engramas como biblioteca Python"
ANCHOR_MAIN = (
    '        if pedido.lower() == "/cerebro":\n'
    '            chat.executar_comando_cerebro()\n'
    '            continue'
)
NOVO_CMD = (
    '        if pedido.lower().startswith("/exportar_lib"):\n'
    '            chat.executar_comando_exportar_lib(pedido[13:].strip())\n'
    '            continue'
)

def main():
    if not ALVO.exists():
        print(f"[-] Erro: {ALVO} nao encontrado."); sys.exit(1)
    
    src = ALVO.read_text(encoding="utf-8")
    if "def executar_comando_exportar_lib(" in src:
        print("[!] Comando ja implementado."); return

    DIR_BKP.mkdir(exist_ok=True)
    shutil.copy2(ALVO, DIR_BKP / f"{ALVO.stem}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.py")
    
    novo_src = src.replace(ANCHOR_METODO, NOVO_METODO + ANCHOR_METODO, 1)
    novo_src = novo_src.replace(ANCHOR_AJUDA, ANCHOR_AJUDA + NOVO_AJUDA, 1)
    novo_src = novo_src.replace(ANCHOR_MAIN, ANCHOR_MAIN + "\n" + NOVO_CMD, 1)
    
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Patch aplicado! O comando /exportar_lib esta pronto.")

if __name__ == "__main__":
    main()