# -*- coding: utf-8 -*-
from pathlib import Path

# Script para injetar os copybooks no seu cofre de conhecimento
def indexar_copybooks():
    path = Path("bankPoC/cobol-banking-system/copybooks")
    dest = Path("meu_cofre_mea/geral/cobol_copybooks")
    dest.mkdir(parents=True, exist_ok=True)
    
    for cbl in path.glob("*.cpy"):
        content = cbl.read_text(encoding="utf-8")
        # Injeta no seu cofre de conhecimento geral que a MEA lê
        (dest / cbl.name).write_text(content, encoding="utf-8")
        print(f"[+] Copybook indexado: {cbl.name}")

if __name__ == "__main__":
    indexar_copybooks()