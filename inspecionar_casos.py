# -*- coding: utf-8 -*-
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v13 as v13

tarefas_400 = dict(v9.carregar_tarefas(400))
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

def render_grid(g, titulo=""):
    h, w = g.shape
    if titulo:
        print(f"\n[{titulo} - Shape {h}x{w}]")
    for r in range(h):
        print(" ".join(str(x) if x != 0 else "." for x in g[r]))

def render_diff(pred, real, titulo="DIVERGENCIA (PRED vs REAL)"):
    h, w = real.shape
    print(f"\n[{titulo} - Shape {h}x{w}] (. = acerto, X = onde a MEA errou)")
    diff_count = 0
    for r in range(h):
        linha = []
        for c in range(w):
            vp = pred[r, c] if r < pred.shape[0] and c < pred.shape[1] else -1
            vr = real[r, c]
            if vp == vr:
                linha.append(" . ")
            else:
                linha.append(f"[{vp}!{vr}]")
                diff_count += 1
        print("".join(linha))
    total_px = h * w
    print(f"Total divergencias: {diff_count} de {total_px} pixels ({100 - diff_count/total_px*100:.1f}% acerto)")

# ==============================================================================
# CASO 1: d2abd087 (92.0% DE ACERTO NO TESTE COM apply_obj_rule_0)
# ==============================================================================
print("=" * 88)
print("INSPECAO 1: TAREFA ARC/d2abd087 (92.0% NO TESTE)")
print("=" * 88)
t1 = tarefas_400["d2abd087"]
pares_tr1 = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in t1["train"]]
ctx1 = v13.induzir_contexto_v13(pares_tr1)

print(f"Total de pares de treino: {len(pares_tr1)}")
for i, (gi, go) in enumerate(pares_tr1, 1):
    render_grid(gi, f"Treino #{i} INPUT")
    render_grid(go, f"Treino #{i} OUTPUT")

# Teste
ti1 = np.array(t1["test"][0]["input"], dtype=np.int32)
to1 = np.array(t1["test"][0]["output"], dtype=np.int32)
pred1 = v13.executar_prog_v13("apply_obj_rule_0", ti1, ctx1)

render_grid(ti1, "TESTE INPUT")
render_grid(to1, "TESTE GROUND TRUTH (REAL)")
render_grid(pred1, "PREDICAO DA MEA (apply_obj_rule_0)")
render_diff(pred1, to1, "ONDE ERROU NO TESTE")

# ==============================================================================
# CASO 2: d5d6de2d (83.2% NO TREINO COM apply_color_map)
# ==============================================================================
print("\n" + "=" * 88)
print("INSPECAO 2: TAREFA ARC/d5d6de2d (83.2% FITNESS COM COLOR MAP)")
print("=" * 88)
t2 = tarefas_400["d5d6de2d"]
pares_tr2 = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in t2["train"]]
ctx2 = v13.induzir_contexto_v13(pares_tr2)

print(f"Total de pares de treino: {len(pares_tr2)}")
for i, (gi, go) in enumerate(pares_tr2, 1):
    render_grid(gi, f"Treino #{i} INPUT")
    render_grid(go, f"Treino #{i} OUTPUT")

ti2 = np.array(t2["test"][0]["input"], dtype=np.int32)
to2 = np.array(t2["test"][0]["output"], dtype=np.int32)
render_grid(ti2, "TESTE INPUT")
render_grid(to2, "TESTE GROUND TRUTH (REAL)")
