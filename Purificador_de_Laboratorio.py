# -*- coding: utf-8 -*-
from pathlib import Path

def purificar_pasta(pasta: Path):
    print(f"Limpando caracteres invisíveis (BOM) em: {pasta}")
    # Busca arquivos .py na pasta atual
    for arq in pasta.glob("*.py"):
        try:
            # Lê forçando o encoding que remove o BOM (utf-8-sig)
            conteudo = arq.read_text(encoding="utf-8-sig")
            # Reescreve sem o BOM
            arq.write_text(conteudo, encoding="utf-8")
            print(f"  [LIMPO] {arq.name}")
        except Exception as e:
            print(f"  [ERRO] {arq.name}: {e}")

if __name__ == "__main__":
    purificar_pasta(Path("."))
    print("\nTodos os arquivos foram normalizados para UTF-8 puro.")