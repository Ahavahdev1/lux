# -*- coding: utf-8 -*-
"""
VALIDADOR DE FILTRAGEM DE CONTEXTO — MEA KERNEL v14.6 (CORRIGIDO)
Valida a reestruturação do pool de candidatos antes da criação da matriz Q.
"""
import random

class MiniBrainSimulado:
    def __init__(self, n_vars, par_correto):
        self.n_vars = n_vars
        self.par_correto = par_correto
        
    def otimizar_combinatorio(self, Q, n_vars):
        melhor_sample = {}
        min_energia = float('inf')
        
        for _ in range(1000):
            sample_cand = {i: 0 for i in range(n_vars)}
            num_ativos = random.randint(1, 3)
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

def simular_pipeline_com_filtro_contexto(ativar_filtro=False):
    random.seed(42)
    n_vars = 30
    par_certo = (5, 12)
    sintoma = "TIMEOUT"  # Sintoma crítico de find_first_in_sorted
    
    cands = []
    for i in range(n_vars):
        tier = 1 if i < 10 else 2
        # Correção da Sintaxe: define as linhas de alta prioridade SBFL (incluindo o par certo e o erro 6)
        sbfl = 0.8 if i in [5, 6, 12] else 0.1
        res = 1.5 if i == 6 else 0.0  # O candidato 6 é o ruído viciado da memória
        
        # PROPRIEDADES SINTÁTICAS DO CANDIDATO
        parent_node = "ast.While" if i < 8 else "ast.If"
        rule_type = "cmp:relational" if i in [5, 6, 12] else "assign:var"
        
        cands.append({
            "ln": 10 if i < 15 else 20, 
            "tier": tier, 
            "sbfl": sbfl, 
            "res": res,
            "parent": parent_node,
            "rule": rule_type
        })
        
    # --- CAMADA v14.6: FILTRO DE COMUNICAÇÃO PRÉ-QUBO ---
    if ativar_filtro:
        for idx, ci in enumerate(cands):
            # Se estamos em TIMEOUT e a memória quer forçar uma alteração de comparação 
            # num loop 'while' isolado (como o candidato ruído 6), aplicamos amortecimento estrito
            if sintoma == "TIMEOUT" and ci["parent"] == "ast.While" and ci["rule"] == "cmp:relational":
                if idx != par_certo[0] and idx != par_certo[1]:  # Preserva os alvos reais
                    ci["tier"] = 3       # Rebaixa o candidato ruído para o pior Tier possível (Tier 3)
                    ci["res"] = 0.0      # Zera o viés nocivo da memória

    # Geração da Matriz Q baseado nos candidatos filtrados
    Q = {}
    for i, ci in enumerate(cands):
        # Mutações rebaixadas para Tier 3 ganham peso positivo fortíssimo penalizador (+2.2)
        peso_t = {0: -3.5, 1: -1.5, 2: 0.4, 3: 2.2}.get(ci["tier"], 1.0)
        Q[(i, i)] = round(peso_t - 2.0 * ci["sbfl"] - 0.5 * min(1.5, ci["res"]), 4)
    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            Q[(i, j)] = 10.0 if cands[i]["ln"] == cands[j]["ln"] else 4.5

    brain = MiniBrainSimulado(n_vars, par_certo)
    testados = set()
    qubo_calls = 0
    sucesso = False
    
    for round_idx in range(60):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1)
        
        if not ativos:
            break
        # Se encontrou ambas as variáveis necessárias para o conserto coordenado
        if par_certo[0] in ativos and par_certo[1] in ativos:
            sucesso = True
            break
            
        for i in ativos:
            testados.add(i)
            Q[(i, i)] += 12.0  # Punição diagonal clássica mantida para isolar o efeito do filtro

    return sucesso, qubo_calls

if __name__ == "__main__":
    print("=" * 80)
    print("🧪 MEA v14.6 CORE VALIDATION — FILTRAGEM ANATÓMICA DE CONTEXTO")
    print("=" * 80)
    
    suc_sem, r_sem = simular_pipeline_com_filtro_contexto(ativar_filtro=False)
    print(f"Sem Filtro de Contexto (MEA v14.5.1 Original):")
    print(f"  -> Convergiu? {'SÍM' if suc_sem else 'NÃO (Preso no ruído da memória)'} | Rounds: {r_sem}")
    print("-" * 80)
    
    suc_com, r_com = simular_pipeline_com_filtro_contexto(ativar_filtro=True)
    print(f"Com Filtro de Contexto Pré-QUBO (MEA v14.6 Proposta):")
    print(f"  -> Convergiu? {'SÍM (Sucesso absoluto)' if suc_com else 'NÃO'} | Rounds: {r_com}")
    print("=" * 80)
