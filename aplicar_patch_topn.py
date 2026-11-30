# -*- coding: utf-8 -*-
from pathlib import Path

path_chat = Path("chat_SupreMEA.py")
conteudo = path_chat.read_text(encoding="utf-8")

# 1. Reduz o top_n padrão de descoberta de módulos para focar estritamente nos mais relevantes
conteudo = conteudo.replace("def descobrir_modulos(self, prompt: str, top_n: int = 4)", "def descobrir_modulos(self, prompt: str, top_n: int = 2)")

# 2. Adiciona poda automática de nós de desempacotamento de tupla (ex: x, = ...) se contiverem stubs
filtro_tupla_ast = '''
            for no in arvore_snip.body:
                if isinstance(no, (ast.Import, ast.ImportFrom)):
                    imports_set.add(ast.unparse(no))
                elif isinstance(no, (ast.Assign, ast.Expr, ast.FunctionDef)):
                    # Descarta atribuições com desempacotamento de tupla solitária (ex: x, = ...) que geram ruído
                    if isinstance(no, ast.Assign) and any(isinstance(t, ast.Tuple) for t in no.targets):
                        continue
                    corpo_execucao.append(no)
'''

# Procura o trecho original de varredura de nós e substitui pelo filtrado
trecho_original_nos = '''            for no in arvore_snip.body:
                if isinstance(no, (ast.Import, ast.ImportFrom)):
                    imports_set.add(ast.unparse(no))
                elif isinstance(no, (ast.Assign, ast.Expr, ast.FunctionDef, ast.With, ast.For)):
                    corpo_execucao.append(no)'''

if trecho_original_nos in conteudo:
    conteudo = conteudo.replace(trecho_original_nos, filtro_tupla_ast)
    path_chat.write_text(conteudo, encoding="utf-8")
    print("✅ Patch de precisão aplicado com sucesso!")
else:
    print("ℹ️ O trecho de nós já foi modificado anteriormente.")