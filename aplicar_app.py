# -*- coding: utf-8 -*-
"""
Substituição cirúrgica por varredura de linhas (100% compatível com Windows CRLF)
"""

import ast
from pathlib import Path

target = Path("mea_vault_app.py")
linhas = target.read_text(encoding="utf-8-sig").splitlines(keepends=True)

idx_inicio = None
idx_fim = None

for i, linha in enumerate(linhas):
    if "quer_codigo = any" in linha:
        idx_inicio = i
    if idx_inicio is not None and i > idx_inicio:
        if "))" in linha:
            idx_fim = i
            break

if idx_inicio is not None and idx_fim is not None:
    # Identação padrão de 4 espaços
    bloco_novo = [
        '    quer_codigo = any(k in low for k in (\n',
        '        "exemplo", "codigo", "código", "script", "como usar",\n',
        '        "como fazer", "crie", "gere", "programa", "pipeline", "monte",\n',
        '        "projeto", "pacote", "modular", "modulo", "módulo"\n',
        '    ))\n'
    ]
    
    linhas[idx_inicio:idx_fim + 1] = bloco_novo
    conteudo_final = "".join(linhas)

    try:
        ast.parse(conteudo_final)
        target.write_text(conteudo_final, encoding="utf-8")
        print("✅ mea_vault_app.py ATUALIZADO COM SUCESSO!")
    except SyntaxError as e:
        print(f"❌ ERRO DE AST: {e}")
else:
    print(f"⚠️ Índices não encontrados: inicio={idx_inicio}, fim={idx_fim}")