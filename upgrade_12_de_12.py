# -*- coding: utf-8 -*-
import ast, shutil, time
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
SYNTH = BASE_DIR / "mea" / "mea_synthesizer.py"
bkp = SYNTH.with_suffix(f".py.bak_{time.strftime('%Y%m%d_%H%M%S')}")
shutil.copy2(SYNTH, bkp)

txt = SYNTH.read_text(encoding="utf-8-sig")

# 1. Stopwords de metadados de fatiamento
alvo_sw = '"print", "len", "str", "int", "float", "dict", "list", "set", "tuple"'
novo_sw = '"print", "len", "str", "int", "float", "dict", "list", "set", "tuple",\n    "secao", "seção", "documento", "bloco", "resumo"'

# 2. Gênero explícito de 'classe'
alvo_voc = '("firewall", "logica", "m"), ("arquivo", "logica", "m"),'
novo_voc = '("firewall", "logica", "m"), ("arquivo", "logica", "m"), ("classe", "logica", "f"),'

# 3. Fallback Q-RAG dentro de _diagnosticar_arquitetura_ast
alvo_ast = '''        if not arqs_alvo and not syms_alvo:
            return {"bloco": "", "fontes": []}'''

novo_ast = '''        if not arqs_alvo and not syms_alvo and qrag:
            try:
                for h in qrag.recall(estimulo, top_k=4):
                    arq_h = h["key"].split(" :: ")[0]
                    if not self._eh_arquivo_copia(arq_h) and h.get("quantum_resonance", 0) >= 25.0:
                        if arq_h in arqs_reais and arq_h not in arqs_alvo:
                            arqs_alvo.append(arq_h)
                        if h["key"] not in fontes_ast:
                            fontes_ast.append(h["key"])
                        evidencias_cod.append((arq_h, h["key"], h["content"]))
            except Exception:
                pass

        if not arqs_alvo and not syms_alvo:
            return {"bloco": "", "fontes": []}'''

for nome, a in [("stopwords", alvo_sw), ("vocabulario", alvo_voc), ("ast_fallback", alvo_ast)]:
    if a not in txt:
        print(f"❌ Trecho '{nome}' não encontrado.")
        exit(1)

txt = txt.replace(alvo_sw, novo_sw, 1).replace(alvo_voc, novo_voc, 1).replace(alvo_ast, novo_ast, 1)
ast.parse(txt)
SYNTH.write_text(txt, encoding="utf-8")

print(f"✔ Backup criado: {bkp.name}")
print("✔ Patch 12/12 aplicado e validado via AST com sucesso!")