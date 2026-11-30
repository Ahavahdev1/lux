# -*- coding: utf-8 -*-
import io, json, zipfile
from pathlib import Path
import httpx
import numpy as np
import run_arc_soberano_v7 as v7

EVAL_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval")
if not Path(r"C:\MEA_Web_Qrag\_datasets_cache").exists():
    EVAL_DIR = Path("_datasets_cache/arc_agi_1_eval")
EVAL_DIR.mkdir(parents=True, exist_ok=True)

def carregar_eval_oficial(total: int = 400):
    arqs = sorted(EVAL_DIR.glob("*.json"))
    if len(arqs) < total:
        print(f"Baixando split oficial /data/evaluation/ ({total} tarefas)...", flush=True)
        with httpx.Client(follow_redirects=True, timeout=90.0) as client:
            rz = client.get("https://github.com/fchollet/ARC-AGI/archive/refs/heads/master.zip")
            rz.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(rz.content)) as zf:
                nomes = [x for x in sorted(zf.namelist()) if "/data/evaluation/" in x and x.endswith(".json")]
                for nm in nomes[:total]:
                    dest = EVAL_DIR / Path(nm).name
                    if not dest.exists():
                        dest.write_bytes(zf.read(nm))
        arqs = sorted(EVAL_DIR.glob("*.json"))
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in arqs[:total]]

QRAG_Cls, Brain_Cls = v7.carregar_motores_soberanos()
train_400 = v7.carregar_tarefas(400)
eval_400 = carregar_eval_oficial(400)
brain = Brain_Cls()

print("=" * 98)
print(f"VALIDACAO OFICIAL ARC-AGI-1 (v7 SEM ALTERACOES) | TRAIN={len(train_400)} | EVAL={len(eval_400)}")
print("=" * 98, flush=True)

mem_f = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "macros": [], "passadas": 0}
qrag_f = QRAG_Cls(memory_file=None, n_qubits=64)
qrag_f.warmup()
res_f = v7.executar_suite(brain, qrag_f, mem_f, eval_400, "EVAL OFICIAL — MEA FRIA (400)", False, max_evals=280)

mem_t = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "macros": [], "passadas": 0}
qrag_t = QRAG_Cls(memory_file=None, n_qubits=64)
qrag_t.warmup()
v7.executar_suite(brain, qrag_t, mem_t, train_400, "TREINO COMPLETO /data/training/ (400)", True, max_evals=280)
n_sonhos = v7.dreaming_soberano(qrag_t, mem_t, n_sonhos=100)
print(f"\n[DREAMING] +{n_sonhos} sinteses | Macros={len(mem_t['macros'])} | Q-RAG ativos={int(np.sum(qrag_t._active[:qrag_t._n_docs]))}", flush=True)

res_t = v7.executar_suite(brain, qrag_t, mem_t, eval_400, "EVAL OFICIAL — MEA TREINADA (400)", False, max_evals=280)

rf, rt = res_f["p2"], res_t["p2"]
comuns = sorted(set(rf.keys()) & set(rt.keys()))
ganhas = sorted(set(rt.keys()) - set(rf.keys()))
perdidas = sorted(set(rf.keys()) - set(rt.keys()))

print("\n" + "=" * 98)
print("RELATORIO OFICIAL ARC-AGI-1 (/data/evaluation/ — 400 TAREFAS INEDITAS)")
print("=" * 98)
print(f"Fria     -> Pass@1: {len(res_f['p1']):2d}/400 | Pass@2: {len(rf):2d}/400 ({len(rf)/4:.2f}%) | FP: {res_f['fp']}")
print(f"Treinada -> Pass@1: {len(res_t['p1']):2d}/400 | Pass@2: {len(rt):2d}/400 ({len(rt)/4:.2f}%) | FP: {res_t['fp']}")
if comuns:
    evf = [rf[t][0] for t in comuns]
    evt = [rt[t][0] for t in comuns]
    econ = (1.0 - (sum(evt) / max(1, sum(evf)))) * 100.0
    print(f"Eficiencia (Ev@1) nas {len(comuns)} comuns: Fria={np.mean(evf):.2f} Ev | Treinada={np.mean(evt):.2f} Ev | Economia: {econ:+.1f}%")
if ganhas:
    print(f"Ganhas apos treino ({len(ganhas)}): {', '.join(ganhas)}")
if perdidas:
    print(f"Perdidas apos treino ({len(perdidas)}): {', '.join(perdidas)}")
print("=" * 98)
