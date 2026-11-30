from collections import Counter
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v10 as v10
import run_arc_soberano_v11 as v11

QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()
qrag = QRAG_Cls(memory_file=None, n_qubits=64)
qrag.warmup()
mem = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}

treino = v9.carregar_tarefas(300)
cor_varia, quase = 0, []
amostras_peq = []

for tid, task in treino:
    r = v11.resolver_tarefa_v11(brain, qrag, mem, tid, task, False, 240)
    ok = False
    if r["palpites"]:
        p = r["palpites"][0]
        try:
            ok = all(np.array_equal(v10.executar_prog_v10(p, np.array(t["input"], np.int32), r["ctx"]), np.array(t["output"], np.int32)) for t in task["test"])
        except Exception:
            ok = False
    if ok:
        continue

    pares = [(np.array(x["input"], dtype=np.int32), np.array(x["output"], dtype=np.int32)) for x in task["train"]]
    ctx = r["ctx"]

    # 1. Checa se a cor nova adicionada varia por exemplo!
    if ctx["regime"] == "SAME_SHAPE":
        novas_por_par = []
        for gi, go in pares:
            bg = v9._detect_bg(gi)
            m = (gi == bg) & (go != bg)
            if np.any(m):
                novas_por_par.append(Counter(int(x) for x in go[m]).most_common(1)[0][0])
        if len(set(novas_por_par)) > 1:
            cor_varia += 1

    # 2. Melhor fit global
    bf, bop = 0.0, None
    for op in v9.ops_globais_para_regime(ctx["regime"]):
        if op.startswith("apply_") or op in ("color_by_obj_size", "split_truth_table"): continue
        if (op.startswith("downsample_") or op.startswith("blocks_")) and ctx["down_factor"] == (1, 1): continue
        if op == "upscale_k" and ctx["scale_factor"] == (1, 1): continue
        _, f = v9.avaliar_prog(op, pares, ctx)
        if f > bf: bf, bop = f, op
    if bf >= 0.85:
        quase.append((bf, tid, ctx["regime"], bop))

    # 3. Amostras pequenas (<=10x10)
    if len(amostras_peq) < 6 and pares[0][0].shape[0] <= 10 and pares[0][0].shape[1] <= 10:
        amostras_peq.append((tid, ctx["regime"], pares[0][0], pares[0][1]))

print(f"Tarefas SAME_SHAPE falhas onde fill_color varia por exemplo: {cor_varia}")
quase.sort(reverse=True)
print(f"\nTop 15 Quase-Acertos v11 (fit >= 0.85): total={len(quase)}")
for f, tid, reg, op in quase[:15]:
    print(f"  [{tid}] fit={f:.3f} | {reg:<10s} | {op}")

print("\n=== 6 EXEMPLOS PEQUENOS NAO RESOLVIDOS (TRAIN[0]) ===")
for tid, reg, gi, go in amostras_peq:
    print(f"\n[{tid}] ({reg}) {gi.shape} -> {go.shape}")
    print("IN :\n" + "\n".join(" ".join(map(str, row)) for row in gi))
    print("OUT:\n" + "\n".join(" ".join(map(str, row)) for row in go))
