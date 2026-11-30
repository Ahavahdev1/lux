# -*- coding: utf-8 -*-
import json, time
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v11 as v11
import run_arc_soberano_v12 as v12
import run_arc_soberano_v13 as v13

EVAL_DIR = Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval")
if not EVAL_DIR.exists():
    EVAL_DIR = Path("_datasets_cache/arc_agi_1_eval")

eval_400 = [(p.stem, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(EVAL_DIR.glob("*.json"))[:400]]
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

COFRE_PATH = Path("scripts_gerados/arc_engramas_v13.json")
engramas_iniciais = v11.carregar_engramas(COFRE_PATH)

print("=" * 98)
print(f"MEA SOBERANA — MODO APRENDIZADO ACUMULATIVO (COFRE VIVO)")
print(f"Engramas carregados do disco: {len(engramas_iniciais)}")
print("=" * 98, flush=True)

qrag = QRAG_Cls(memory_file=None, n_qubits=64)
qrag.warmup()
mem = {
    "bandit_tok": {},
    "pairs": {},
    "seq_pairs": {},
    "engramas": engramas_iniciais,
    "passadas": 1,
}

# Inicializa Q-RAG com os engramas ja conhecidos
for e in engramas_iniciais:
    sig = e["sig"]
    prog = e["schema"]
    if isinstance(prog, str):
        tags = f"||GLOB={prog}||"
    elif isinstance(prog, tuple) and prog[0] != "SEQ":
        tags = f"||SEG={prog[0]}|| ||SEL={prog[1]}|| ||ACT={prog[2]}|| ||CAN={prog[3]}||"
    else:
        tags = " ".join(f"||SEQ{i+1}={s}||" for i, s in enumerate(prog[1:]) if isinstance(s, str))
    qrag.remember(f"engrama_{e['origem']}", f"{sig} {tags}", category="arc_solved", auto_save=False, weight=1.6, exact_tokens=True)

t0 = time.perf_counter()
# Roda com aprendizado ativo (permitir_aprender=True) para que qualquer acerto novo seja incorporado ao cofre!
res = v13.executar_suite_v13(brain, qrag, mem, eval_400, "AVALIACAO CUMULATIVA /data/evaluation/ (400)", permitir_aprender=True, max_evals=260)

# Salva o cofre atualizado com os novos engramas adquiridos
novos_engramas = len(mem["engramas"]) - len(engramas_iniciais)
v11.salvar_engramas(mem["engramas"], COFRE_PATH)

print("\n" + "=" * 98)
print("RESUMO DA SESSAO ACUMULATIVA")
print("=" * 98)
print(f"Acertos Totais: {len(res['p2'])}/400 ({len(res['p2'])/4:.2f}%) | FP: {res['fp']}")
print(f"Engramas no cofre: {len(mem['engramas'])} (+{novos_engramas} novos consolidados)")
print(f"Tempo total: {time.perf_counter() - t0:.1f}s")
print("=" * 98)
