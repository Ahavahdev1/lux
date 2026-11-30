import numpy as np
import run_arc_soberano_v7 as v7

QRAG_Cls, Brain_Cls = v7.carregar_motores_soberanos()
brain = Brain_Cls()
qrag = QRAG_Cls(memory_file=None, n_qubits=64)
qrag.warmup()
mem = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "macros": [], "passadas": 0}

tarefas = v7.carregar_tarefas(300)
b_3x3, b_pxeq, b_draw = [], [], []

for tid, task in tarefas:
    r = v7.resolver_tarefa(brain, qrag, mem, tid, task, False, 280)
    ok = False
    if r["palpites"]:
        p = r["palpites"][0]
        try:
            ok = all(np.array_equal(v7.executar_prog(p, np.array(t["input"], np.int32), r["ctx"]), np.array(t["output"], np.int32)) for t in task["test"])
        except Exception:
            ok = False
    if ok:
        continue

    pares = [(np.array(x["input"], dtype=np.int32), np.array(x["output"], dtype=np.int32)) for x in task["train"]]
    ctx = r["ctx"]
    gi0, go0 = pares[0]
    info = f"{tid} | in={gi0.shape}->out={go0.shape} | cols_in={sorted(map(int, np.unique(gi0)))}->out={sorted(map(int, np.unique(go0)))}"

    if ctx["regime"] == "SHRINK" and all(go.shape == (3, 3) for _, go in pares) and len(b_3x3) < 8:
        b_3x3.append(info)
    elif ctx["px_eq"] and len(b_pxeq) < 8:
        b_pxeq.append(info)
    elif ctx["regime"] == "SAME_SHAPE" and all(np.sum(go != ctx["bg"]) > np.sum(gi != ctx["bg"]) for gi, go in pares) and len(b_draw) < 10:
        b_draw.append(info)
    if len(b_3x3) >= 8 and len(b_pxeq) >= 8 and len(b_draw) >= 10:
        break

print("=== FALHAS SHRINK -> 3x3 ===")
for s in b_3x3: print(" ", s)
print("\n=== FALHAS SAME_SHAPE px_eq (MOVIMENTO/ALINHAMENTO) ===")
for s in b_pxeq: print(" ", s)
print("\n=== FALHAS SAME_SHAPE draw/fill/extend ===")
for s in b_draw: print(" ", s)
