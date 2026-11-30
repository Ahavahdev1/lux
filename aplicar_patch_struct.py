# -*- coding: utf-8 -*-
from pathlib import Path

path_chat = Path("chat_SupreMEA.py")
conteudo = path_chat.read_text(encoding="utf-8")

# Expressão canônica limpa para o struct
expressao_struct = '''    "struct": "pacote = struct.pack('>I4sh', 1024, b'MEA_', 256)\\ndados_desemp = struct.unpack('>I4sh', pacote)\\nprint(f'[+] Struct Empacotado ({len(pacote)}B): {dados_desemp}')",'''

if '"struct":' not in conteudo:
    # Insere logo antes do "uuid" no dicionário EXPRESSOES_CANONICAS
    if '"uuid":' in conteudo:
        conteudo = conteudo.replace('    "uuid":', f'{expressao_struct}\n    "uuid":')
        path_chat.write_text(conteudo, encoding="utf-8")
        print("✅ Patch do struct aplicado com sucesso!")
    else:
        print("⚠️ Não foi possível encontrar a âncora 'uuid' no arquivo.")
else:
    print("ℹ️ A expressão do struct já está presente no arquivo.")