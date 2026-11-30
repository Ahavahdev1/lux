# -*- coding: utf-8 -*-
"""
VALIDADOR SINTÁTICO DE EMARANHAMENTO — MEA KERNEL v14.6
Aplica punições nas interações Q(i,j) para forçar o descolamento de variáveis acopladas.
"""
import random

class MiniBrainSimulado:
    def __init__(self, n_vars, par_correto):
        self.n_vars = n_vars
        self.par_correto = par_correto
        
    def otimizar_combinatorio(self, Q, n_vars):
        melhor_sample = {}
        min_energia = float('inf')
        
        for _ in range(1000):  # Aumentado para maior varredura espacial
            sample_cand = {i: 0 for i in range(n_vars)}
            num_ativos = random.randint(1, 4)
            ativos = random.sample(range(n_vars), num_ativos)
            for a in ativos:
                sample_cand[a] = 1
                
            energia = 0
            for i in range(n_vars):
                if sample_cand[i] == 1:
                    energia += Q.get((i, i), 0.0)
                    for j in range(i + 1, n_vars):
                        if sample_cand[j] == 1:
                            energia += Q.get((i, j), 0.0)
                            
            if energia < min_energia:
                min_energia = energia
                melhor_sample = sample_cand
                
        return {"sample": melhor_sample}

def simular_pipeline_reparo(estrategia="COVARIANCE"):
    random.seed(42)
    n_vars = 30
    par_certo = (5, 12)  # As duas mutações que precisam de ocorrer juntas
    
    cands = []
    for i in range(n_vars):
        tier = 1 if i < 10 else 2
        sbfl = 0.8 if i in [5, 6, 12] else 0.1  # Linha 6 é o mínimo local falso viciado pela memória
        res = 1.5 if i == 6 else 0.0
        cands.append({"ln": 10 if i < 15 else 20, "tier": tier, "sbfl": sbfl, "res": res})
        
    Q = {}
    for i, ci in enumerate(cands):
        peso_t = {0: -3.5, 1: -1.5, 2: 0.4}.get(ci["tier"], 1.0)
        Q[(i, i)] = round(peso_t - 2.0 * ci["sbfl"] - 0.5 * min(1.5, ci["res"]), 4)
    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            Q[(i, j)] = 10.0 if cands[i]["ln"] == cands[j]["ln"] else 4.5

    brain = MiniBrainSimulado(n_vars, par_certo)
    testados_grupos = []
    qubo_calls = 0
    sucesso = False
    
    for round_idx in range(60):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1)
        
        if not ativos:
            break
            
        # Condição de Vitória: Ativou exatamente ou incluiu o par correto
        if par_certo[0] in ativos and par_certo[1] in ativos:
            sucesso = True
            break
            
        # Se o grupo falhou, registramos
        testados_grupos.append(tuple(ativos))
        
        # APLICAÇÃO DAS PUNIÇÕES
        if estrategia == "ATUAL":
            # Punição individual cega na diagonal principal
            for i in ativos:
                Q[(i, i)] += 12.0
        else:
            # ESTRATÉGIA v14.6: Punição por Co-ocorrência Falha (Covariância Sintática)
            # Penaliza individualmente de forma leve, mas penaliza massivamente a INTERAÇÃO
            # entre as variáveis que teimam em falhar juntas, forçando o Brain a separar o grupo ou caçar novos pares.
            for i in ativos:
                Q[(i, i)] += 4.0
            for a_idx, i in enumerate(ativos):
                for j in ativos[a_idx + 1:]:
                    pair = (i, j) if i < j else (j, i)
                    Q[pair] = Q.get(pair, 4.5) + 15.0  # Coice violento na co-ocorrência falha!

    return sucesso, qubo_calls

if __name__ == "__main__":
    print("=" * 80)
    print("🧪 VERIFICAÇÃO DE EMARANHAMENTO COORDENADO — MATRIZ Q COVARIANTE")
    print("=" * 80)
    
    suc_at, r_at = simular_pipeline_reparo("ATUAL")
    print(f"Estratégia Clássica v14.5.1 (Punição Diagonal Fixo):")
    print(f"  -> Convergiu? {'SÍM' if suc_at else 'NÃO (Esgotou 60 rounds)'} | Rounds: {r_at}")
    print("-" * 80)
    
    suc_cov, r_cov = simular_pipeline_reparo("COVARIANCE")
    print(f"Estratégia Proposta v14.6 (Punição por Covariância de Interação Q_ij):")
    print(f"  -> Convergiu? {'SÍM (Sucesso absoluto)' if suc_cov else 'NÃO'} | Rounds: {r_cov}")
    print("=" * 80)
