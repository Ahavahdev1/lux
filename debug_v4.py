# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("test_surgeon_v4_poc.py")
txt = p.read_text(encoding="utf-8")

# 1. Desativa o cache __pycache__ usando -B
txt = txt.replace("[sys.executable, entrypoint]", '[sys.executable, "-B", entrypoint]')

# 2. Imprime o código atual e o stderr se falhar
txt = txt.replace(
    'return {"sucesso": False, "erro": f"Sem cura para: {err_nome}", "historico_cirurgias": historico}',
    'print("\\n--- ARQUIVO NO DISCO ---\\n" + codigo_atual + "\\n--- STDERR ---\\n" + stderr)\n                return {"sucesso": False, "erro": f"Sem cura para: {err_nome}", "historico_cirurgias": historico}'
)

p.write_text(txt, encoding="utf-8")
print("✅ Debug injetado no test_surgeon_v4_poc.py!")