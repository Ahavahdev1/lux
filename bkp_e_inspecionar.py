# -*- coding: utf-8 -*-
import inspect
import pickle
import shutil
from pathlib import Path
import mea

bkp = Path("_bkp")
bkp.mkdir(exist_ok=True)
shutil.copy2("run_quixbugs_40_final_ofc.py", bkp / "run_quixbugs_40_final_ofc.py.bak")
shutil.copytree("_mea_qrag_repair_cache_v2", bkp / "_mea_qrag_repair_cache_v2_bak", dirs_exist_ok=True)
print(f"[OK] Backup salvo em: {bkp.resolve()}")

QFM = mea.QuantumFractalMemory1M
print("\n[QFM Métodos públicos]:")
for nome in dir(QFM):
    if nome.startswith("_"):
        continue
    attr = getattr(QFM, nome)
    if callable(attr):
        try:
            print(f"  - {nome}{inspect.signature(attr)}")
        except Exception:
            print(f"  - {nome}(...)")

with open("_mea_qrag_repair_cache_v2/vault_index.pkl", "rb") as f:
    v = pickle.load(f)
print(f"\n[vault_index.pkl] len={len(v)} | chaves={list(v.keys())[:10]}")
for k in list(v.keys())[:3]:
    val = v[k]
    print(f"  chave={k!r} | tipo={type(val).__name__} | amostra={repr(val)[:200]}")