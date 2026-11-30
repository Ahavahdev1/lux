# -*- coding: utf-8 -*-
import ast
import json
import numpy as np
from pathlib import Path
from mea.distiller import DestiladorAST
from mea.episodic_qrag import EpisodicQRAG
from run_arc_composicional_mea import carregar_tarefas, assinatura_task, induzir_contexto, executar_pipeline

# Inicializa motores
q_base = None # Aqui voce pode passar a sua qrag_1m se quiser integrar
dist = DestiladorAST()
epi = EpisodicQRAG(base_qrag=q_base)

def abstrair_logica(g_in, g_out, ctx):
    # Abstrai a logica de preenchimento de fundo/cor detectada pelo Distiller
    antes = "def f(g, c): res = g.copy(); res[g == 0] = 0; return res"
    depois = f"def f(g, c): res = g.copy(); res[g == 0] = {ctx.get('fill_color', 1)}; return res"
    reg = dist.destilar_e_salvar(antes, depois, origem="pattern_fill")
    return reg

def treinar_episodico():
    print("[+] Iniciando destilacao de regras e gravacao na EpisodicQRAG...")
    tarefas = carregar_tarefas(300) # Treino
    for tid, task in tarefas:
        pares = [(np.array(p["input"], dtype=np.int32), np.array(p["output"], dtype=np.int32)) for p in task["train"]]
        ctx = induzir_contexto(pares)
        
        # Aqui simulamos a resolucao (ou usamos o que voce ja tem no seu engine)
        # Se resolveu, gravamos:
        # 1. Extrai regra
        reg = abstrair_logica(pares[0][0], pares[0][1], ctx)
        if reg:
            # 2. Grava na memoria episodica
            sig = assinatura_task(task)
            epi.record_outcome(
                codigo=reg['exemplo_depois'], 
                sintoma=sig, 
                var_types={"g": "ndarray"}, 
                rule_id=reg['rid'], 
                ok=True
            )
            print(f"  -> Aprendido: {tid} | Regra: {reg['rid']}")

if __name__ == "__main__":
    treinar_episodico()
    print("[+] Destilacao concluida. Ep.QRAG atualizada.")