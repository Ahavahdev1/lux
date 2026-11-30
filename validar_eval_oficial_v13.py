# -*- coding: utf-8 -*-
import json
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v11 as v11
import run_arc_soberano_v13 as v13

EVAL_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval")
if not EVAL_DIR.exists():
    EVAL_DIR = Path("_datasets_cache/arc_agi_1_eval")

eval_400 = [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(EVAL_DIR.glob("*.json"))[:400]]
train_400 = v9.carregar_tarefas(400)
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

print("=" * 98)
print(f"VALIDACAO OFICIAL ARC-AGI-1 v13 | TRAIN={len(train_400)} | EVAL={len(eval_400)}")
print("=" * 98, flush=True)

mem_f = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
qrag_f = QRAG_Cls(memory_file=None, n_qubits=64)
qrag_f.warmup()
res_f = v13.executar_suite_v13(brain, qrag_f, mem_f, eval_400, "EVAL OFICIAL v13 — MEA FRIA (400)", False, max_evals=240)

mem_t = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
qrag_t = QRAG_Cls(memory_file=None, n_qubits=64)
qrag_t.warmup()
v13.executar_suite_v13(brain, qrag_t, mem_t, train_400, "TREINO COMPLETO /data/training/ (400)", True, max_evals=240)
n_sonhos = v13.dreaming_direcionado_v13(qrag_t, mem_t, n_sonhos=100)
v11.salvar_engramas(mem_t["engramas"], Path("scripts_gerados/arc_engramas_v13.json"))
print(f"\n[DREAMING] +{n_sonhos} sinteses | Engramas={len(mem_t['engramas'])} | Q-RAG ativos={int(np.sum(qrag_t._active[:qrag_t._n_docs]))}", flush=True)

res_t = v13.executar_suite_v13(brain, qrag_t, mem_t, eval_400, "EVAL OFICIAL v13 — MEA TREINADA (400)", False, max_evals=240)

rf, rt = res_f["p2"], res_t["p2"]
comuns = sorted(set(rf.keys()) & set(rt.keys()))
ganhas = sorted(set(rt.keys()) - set(rf.keys()))
perdidas = sorted(set(rf.keys()) - set(rt.keys()))

print("\n" + "=" * 98)
print("RELATORIO OFICIAL ARC-AGI-1 v13 (/data/evaluation/ — 400 TAREFAS INEDITAS)")
print("=" * 98)
print(f"Fria     -> Pass@1: {len(res_f['p1']):2d}/400 | Pass@2: {len(rf):2d}/400 ({len(rf)/4:.2f}%) | FP: {res_f['fp']}")
print(f"Treinada -> Pass@1: {len(res_t['p1']):2d}/400 | Pass@2: {len(rt):2d}/400 ({len(rt)/4:.2f}%) | FP: {res_t['fp']}")
if comuns:
    evf, evt = [rf[t][0] for t in comuns], [rt[t][0] for t in comuns]
    econ = (1.0 - (sum(evt) / max(1, sum(evf)))) * 100.0
    print(f"Eficiencia (Ev@1) nas {len(comuns)} comuns: Fria={np.mean(evf):.2f} Ev | Treinada={np.mean(evt):.2f} Ev | Economia: {econ:+.1f}%")
if ganhas: print(f"Ganhas apos treino ({len(ganhas)}): {', '.join(ganhas)}")
if perdidas: print(f"Perdidas apos treino ({len(perdidas)}): {', '.join(perdidas)}")
print("=" * 98)
