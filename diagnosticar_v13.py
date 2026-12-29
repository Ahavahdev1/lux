# -*- coding: utf-8 -*-
import json
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9
import run_arc_soberano_v10 as v10
import run_arc_soberano_v13 as v13

print("=" * 88)
print("DIAGNOSTICO INTEGRAL ARC-AGI-1 v13 (4 TESTES EM PROFUNDIDADE)")
print("=" * 88)

def _formatar_safe(p):
    if isinstance(p, str):
        return p
    if isinstance(p, (list, tuple)):
        if len(p) > 0 and p[0] == "SEQ":
            return f"SEQ[{'->'.join(_formatar_safe(x) for x in p[1:])}]"
        if len(p) > 0 and p[0] == "SCHEMA":
            return f"SCHEMA[{'->'.join(_formatar_safe(x) for x in p[1:])}]"
        return f"P[{'+'.join(_formatar_safe(x) for x in p)}]"
    return str(p)

# ------------------------------------------------------------------------------
# TESTE 1: INSPECIONAR OS 16 ENGRAMAS APRENDIDOS NO TREINO
# ------------------------------------------------------------------------------
print("\n" + "=" * 88)
print("[TESTE 1] ENGRAMAS APRENDIDOS NO TREINO (arc_engramas_v13.json)")
print("=" * 88)
p_eng = Path("scripts_gerados/arc_engramas_v13.json")
if p_eng.exists():
    with open(p_eng, "r", encoding="utf-8") as f:
        engramas = json.load(f)
    print(f"Total de engramas salvos pela MEA: {len(engramas)}\n")
    for idx, e in enumerate(engramas, 1):
        sch_str = _formatar_safe(e.get("schema"))
        print(f"  #{idx:02d} | Origem: ARC/{e.get('origem','?')} | Regime: {e.get('regime','?'):<10} | Score: {e.get('score', 0.0):.1f} | Schema: {sch_str}")
else:
    print("Arquivo scripts_gerados/arc_engramas_v13.json nao encontrado!")

# ------------------------------------------------------------------------------
# INICIALIZACAO DE RECURSOS
# ------------------------------------------------------------------------------
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()
tarefas_400 = v9.carregar_tarefas(400)
split_cego = tarefas_400[300:400]

# ------------------------------------------------------------------------------
# TESTES 2 & 3: AUDITORIA DOS 3 FALSOS POSITIVOS E QUASE-ACERTOS NO SPLIT CEGO
# ------------------------------------------------------------------------------
print("\n" + "=" * 88)
print("[TESTES 2 & 3] AUDITORIA DOS FALSOS POSITIVOS E QUASE-ACERTOS (SPLIT CEGO)")
print("=" * 88)

acertos = []
fps = []
quase_acertos = []

for idx, (tid, task) in enumerate(split_cego, 1):
    mem_temp = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_temp = QRAG_Cls(memory_file=None, n_qubits=64)
    res = v13.resolver_tarefa_v13(brain, qrag_temp, mem_temp, tid, task, permitir_aprender=False, max_evals=240)
    palpites, ctx = res["palpites"], res["ctx"]

    pares_tr = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
    
    if palpites:
        def _testa_prog(prog):
            for t_item in task["test"]:
                ti = np.array(t_item["input"], dtype=np.int32)
                to = np.array(t_item["output"], dtype=np.int32)
                try:
                    pred = v13.executar_prog_v13(prog, ti, ctx)
                    if not np.array_equal(pred, to):
                        return False, pred, to
                except Exception:
                    return False, None, to
            return True, None, None

        ok1, pred1, to1 = _testa_prog(palpites[0])
        ok2 = False
        if not ok1 and len(palpites) > 1:
            ok2, _, _ = _testa_prog(palpites[1])

        if ok1 or ok2:
            p_win = palpites[0] if ok1 else palpites[1]
            acertos.append((tid, _formatar_safe(p_win), res["evals"]))
        else:
            acc_test = 0.0
            if pred1 is not None and to1 is not None:
                if pred1.shape == to1.shape:
                    acc_test = float(np.mean(pred1 == to1)) * 100.0
                else:
                    acc_test = -1.0
            fps.append((tid, _formatar_safe(palpites[0]), acc_test, pred1.shape if pred1 is not None else None, to1.shape if to1 is not None else None))
    else:
        melhor_fit = 0.0
        melhor_op = None
        for gnm in ("rot90", "flip_h", "flip_v", "gravity_down", "apply_color_map", "complete_sym_auto"):
            if gnm == "apply_color_map" and not ctx["color_map"]: continue
            try:
                preds = [v13.executar_prog_v13(gnm, gi, ctx) for gi, _ in pares_tr]
                _, fit = v9._avaliar_preds(preds, pares_tr)
                if fit > melhor_fit:
                    melhor_fit = fit
                    melhor_op = gnm
            except Exception: pass
        if melhor_fit >= 0.70:
            quase_acertos.append((tid, ctx["regime"], melhor_fit * 100.0, melhor_op))

print(f"\n[+] Acertos Confirmados no Teste: {len(acertos)}/100")
print(f"[!] Falsos Positivos Detectados : {len(fps)}/100\n")

print("--- DETALHES DOS FALSOS POSITIVOS ---")
for tid, prog, acc_t, s_pred, s_true in fps:
    if acc_t < 0:
        det = f"SHAPE INCOMPATIVEL: Pred={s_pred} vs Real={s_true}"
    else:
        det = f"Acuracia de Pixels no Teste: {acc_t:.1f}%"
    print(f"  -> Tarefa ARC/{tid} | Prog: `{prog}` | {det}")

print("\n--- CASOS QUASE RESOLVIDOS NO SPLIT CEGO (Fitness Treino >= 70%) ---")
for tid, reg, fit_tr, op_base in quase_acertos[:8]:
    print(f"  -> Tarefa ARC/{tid} | Regime: {reg:<10} | Fit Treino: {fit_tr:5.1f}% | Base: {op_base}")

# ------------------------------------------------------------------------------
# TESTE 4: TESTE DE BUDGET ESTENDIDO (240 vs 360 EVALS) NOS NAO RESOLVIDOS
# ------------------------------------------------------------------------------
print("\n" + "=" * 88)
print("[TESTE 4] IMPACTO DE EXPANDIR O BUDGET DE BUSCA (240 -> 360 EVALS)")
print("=" * 88)
nao_resolvidas = [item for item in split_cego if item[0] not in [a[0] for a in acertos]]
print(f"Testando amostra de 25 tarefas nao resolvidas com Budget 360...")

ganhos_360 = []
for idx, (tid, task) in enumerate(nao_resolvidas[:25], 1):
    mem_temp = {"bandit_tok": {}, "pairs": {}, "seq_pairs": {}, "engramas": [], "passadas": 0}
    qrag_temp = QRAG_Cls(memory_file=None, n_qubits=64)
    res360 = v13.resolver_tarefa_v13(brain, qrag_temp, mem_temp, tid, task, permitir_aprender=False, max_evals=360)
    if res360["palpites"]:
        p0 = res360["palpites"][0]
        ctx = res360["ctx"]
        passou_teste = True
        for t_item in task["test"]:
            ti = np.array(t_item["input"], dtype=np.int32)
            to = np.array(t_item["output"], dtype=np.int32)
            try:
                if not np.array_equal(v13.executar_prog_v13(p0, ti, ctx), to):
                    passou_teste = False; break
            except Exception:
                passou_teste = False; break
        if passou_teste:
            ganhos_360.append((tid, _formatar_safe(p0), res360["evals"]))
            print(f"  [DESTRAVADA COM 360!] ARC/{tid} | Evals: {res360['evals']} | `{_formatar_safe(p0)}`")

if not ganhos_360:
    print("  Resultado: NENHUMA tarefa adicional foi resolvida apenas aumentando o budget para 360.")
    print("  Conclusao empirica: O gargalo NAO e tempo/iteracoes, mas sim novos primitivos de raciocinio!")
else:
    print(f"  Resultado: {len(ganhos_360)} tarefas novas destravadas por budget!")

print("\n" + "=" * 88)
print("DIAGNOSTICO CONCLUIDO COM SUCESSO!")
print("=" * 88)
