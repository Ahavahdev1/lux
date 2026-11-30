from collections import Counter
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v12 as v12

QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()
qrag = QRAG_Cls(memory_file=None, n_qubits=64)
qrag.warmup()
mem = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}

treino = v9.carregar_tarefas(300)
grupos = Counter()
ex_per_obj, ex_shrink, ex_rel = [], [], []

for tid, task in treino:
    r = v12.resolver_tarefa_v12(brain, qrag, mem, tid, task, False, 240)
    ok = False
    if r["palpites"]:
        p = r["palpites"][0]
        try:
            ok = all(np.array_equal(v12.executar_prog_v12(p, np.array(t["input"], np.int32), r["ctx"]), np.array(t["output"], np.int32)) for t in task["test"])
        except Exception:
            ok = False
    if ok:
        continue

    pares = [(np.array(x["input"], dtype=np.int32), np.array(x["output"], dtype=np.int32)) for x in task["train"]]
    ctx = r["ctx"]
    gi0, go0 = pares[0]
    bg = v9._detect_bg(gi0)
    objs = v9._extrair_cc(gi0, eight_way=False, por_cor=True, bg=bg)
    cells, gsh = v9._extrair_celulas_grade(gi0, bg=bg)

    if cells:
        grupos[f"{ctx['regime']}: com_divisores"] += 1
        if len(ex_per_obj) < 3 and gi0.shape[0] <= 12 and gi0.shape[1] <= 12:
            ex_per_obj.append((tid, f"{ctx['regime']}/div", gi0, go0))
    elif ctx["regime"] == "SHRINK":
        grupos["SHRINK: sem_divisores"] += 1
        if len(ex_shrink) < 4 and gi0.shape[0] <= 12 and gi0.shape[1] <= 12:
            ex_shrink.append((tid, "SHRINK", gi0, go0))
    elif ctx["regime"] == "SAME_SHAPE":
        if ctx["px_eq"]:
            grupos["SAME: px_eq (mover/alinhar)"] += 1
            if len(ex_rel) < 4 and gi0.shape[0] <= 12 and gi0.shape[1] <= 12:
                ex_rel.append((tid, "SAME_PX_EQ", gi0, go0))
        elif len(objs) >= 2:
            grupos["SAME: multi_objeto"] += 1
            if len(ex_per_obj) < 5 and gi0.shape[0] <= 12 and gi0.shape[1] <= 12:
                ex_per_obj.append((tid, "SAME_MULTI_OBJ", gi0, go0))
        else:
            grupos["SAME: 1_objeto_ou_padrao"] += 1
    else:
        grupos[f"GROW: {ctx['regime']}"] += 1

print("=== DISTRIBUICAO DAS ~227 FALHAS DE v12 EM 000..299 ===")
for k, v in grupos.most_common():
    print(f"  {k:<32s}: {v:3d}")

for titulo, lst in [("MULTI-OBJ / DIVISORES", ex_per_obj), ("SHRINK SEM DIVISORES", ex_shrink), ("MOVIMENTO / RELACIONAL", ex_rel)]:
    print(f"\n=== {titulo} ===")
    for tid, tag, gi, go in lst:
        print(f"\n[{tid}] ({tag}) {gi.shape} -> {go.shape}")
        print("IN :\n" + "\n".join(" ".join(map(str, row)) for row in gi))
        print("OUT:\n" + "\n".join(" ".join(map(str, row)) for row in go))
