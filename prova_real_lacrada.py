# -*- coding: utf-8 -*-
import json, time
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v11 as v11
import run_arc_soberano_v13 as v13

EVAL_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval")
if not EVAL_DIR.exists():
    EVAL_DIR = Path("_datasets_cache/arc_agi_1_eval")

eval_400 = [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(EVAL_DIR.glob("*.json"))[:400]]
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

COFRE_PATH = Path("scripts_gerados/arc_engramas_v13.json")
engramas_congelados = v11.carregar_engramas(COFRE_PATH)

print("=" * 98)
print("PROVA OFICIAL ARC-AGI-1 — COFRE CONGELADO (100% LACRADO / LEITURA PURA)")
print(f"Engramas congelados vindos do treino: {len(engramas_congelados)}")
print(f"Tarefas de avaliacao ineditas: {len(eval_400)}")
print("=" * 98, flush=True)

qrag = QRAG_Cls(memory_file=None, n_qubits=64)
qrag.warmup()
mem = {
    "bandit_tok": {},
    "pairs": {},
    "seq_pairs": {},
    "engramas": engramas_congelados,
    "passadas": 1,
}

def _tags_engrama(prog):
    if isinstance(prog, str): return f"||GLOB={prog}||"
    if isinstance(prog, (tuple, list)):
        if len(prog) == 4 and prog[0] not in ("SEQ", "SCHEMA"):
            return f"||SEG={prog[0]}|| ||SEL={prog[1]}|| ||ACT={prog[2]}|| ||CAN={prog[3]}||"
        if len(prog) >= 3 and prog[0] == "SCHEMA":
            return f"||SCHEMA_PRE={prog[1]}|| ||SCHEMA_AUTO={prog[2]}||"
        if len(prog) >= 2 and prog[0] == "SEQ":
            return " ".join(f"||SEQ{i+1}={s}||" for i, s in enumerate(prog[1:]) if isinstance(s, str))
    return "||ENGRAMA||"

for e in engramas_congelados:
    sig, prog = e["sig"], e["schema"]
    tags = _tags_engrama(prog)
    qrag.remember(f"engrama_{e['origem']}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)

t0 = time.perf_counter()
# LEITURA PURA: permitir_aprender=False garante ZERO gravacao ou vazamento de dados!
res = v13.executar_suite_v13(brain, qrag, mem, eval_400, "PROVA REAL LACRADA /data/evaluation/ (400)", permitir_aprender=False, max_evals=240)

print("\n" + "=" * 98)
print("NOTA FINAL DA MEA NA PROVA OFICIAL (/data/evaluation/)")
print("=" * 98)
print(f"Pass@1: {len(res['p1'])}/400 ({len(res['p1'])/4:.2f}%)")
print(f"Pass@2: {len(res['p2'])}/400 ({len(res['p2'])/4:.2f}%)")
print(f"Falsos Positivos: {res['fp']}")
print(f"Tempo total da prova: {time.perf_counter() - t0:.1f}s")
print("=" * 98)
