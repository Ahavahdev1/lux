# -*- coding: utf-8 -*-
from pathlib import Path

path_chat = Path("chat_SupreMEA.py")
conteudo = path_chat.read_text(encoding="utf-8")

metodo_auxiliar = '''    def _extrair_modulo_chave(self, chave: str) -> str:
        import re
        m = re.search(r"library[\\\\/]([a-zA-Z0-9_\\-]+)\\.txt", chave)
        if m:
            nome = m.group(1).split(".")[0].replace("-", "_")
            if self._modulo_valido(nome):
                return nome
        return ""'''

if "def _extrair_modulo_chave" not in conteudo:
    # Insere logo antes de def descobrir_modulos
    if "def descobrir_modulos(" in conteudo:
        conteudo = conteudo.replace("    def descobrir_modulos(", f"{metodo_auxiliar}\n\n    def descobrir_modulos(")
        path_chat.write_text(conteudo, encoding="utf-8")
        print("✅ Método _extrair_modulo_chave injetado com sucesso!")
    else:
        print("⚠️ Âncora 'def descobrir_modulos(' não encontrada.")
else:
    print("ℹ️ O método _extrair_modulo_chave já está presente.")