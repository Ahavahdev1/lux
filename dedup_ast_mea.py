# -*- coding: utf-8 -*-
import ast, shutil, time
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
SYNTH = BASE_DIR / "mea" / "mea_synthesizer.py"
bkp = SYNTH.with_suffix(f".py.bak_{time.strftime('%Y%m%d_%H%M%S')}")
shutil.copy2(SYNTH, bkp)

txt = SYNTH.read_text(encoding="utf-8-sig")

alvo = '''        arqs_alvo = sorted(
            arqs_alvo,
            key=lambda x: (self._eh_arquivo_copia(x), not x.startswith("mea/"), x.endswith(".md"), len(x))
        )[:3]'''

novo = '''        arqs_ord = sorted(
            arqs_alvo,
            key=lambda x: (self._eh_arquivo_copia(x), not x.startswith("mea/"), x.endswith(".md"), len(x))
        )
        arqs_unicos, caminhos_vistos = [], set()
        for a in arqs_ord:
            rp = self._resolver_caminho_real(a, vault_dir)
            chave_rp = str(rp.resolve()).lower() if rp else Path(a).name.lower()
            if chave_rp not in caminhos_vistos:
                caminhos_vistos.add(chave_rp)
                arqs_unicos.append(a)
        arqs_alvo = arqs_unicos[:3]'''

if alvo not in txt:
    print("❌ Trecho não encontrado (talvez já esteja aplicado).")
    exit(1)

novo_txt = txt.replace(alvo, novo)
ast.parse(novo_txt)
SYNTH.write_text(novo_txt, encoding="utf-8")
print(f"✔ Backup criado: {bkp.name}")
print("✔ Deduplicação AST aplicada e validada com sucesso!")