# -*- coding: utf-8 -*-
import ast
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")
ANTIGO = 'ferramenta = cfg.get("compile", cfg["cmd"])[0]'
NOVO = 'ferramenta = (cfg.get("compile") or cfg.get("cmd"))[0]'

src = ALVO.read_text(encoding="utf-8")
if ANTIGO not in src:
    print("[-] Trecho nao encontrado (talvez ja corrigido).")
else:
    novo_src = src.replace(ANTIGO, NOVO, 1)
    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Bug corrigido e validado via ast.parse()!")