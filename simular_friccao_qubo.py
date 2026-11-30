# -*- coding: utf-8 -*-
"""
VALIDADOR SINTÁTICO INTERNO — MEA KERNEL v14.6
Simula e isola o comportamento da matriz Q em cenários de acoplamento de variáveis
(como em find_first_in_sorted) para testar a cura de platôs antes de alterar o core.
"""
import random
import time

class MiniBrainSimulado:
    """Simula o comportamento do otimizar_combinatorio do QuantumBrain."""
    def __init__(self, n_vars, index_correto_par):
        self.n_vars = n_vars
        self.index_correto_par = index_correto_par  # O par de índices correto (ex: low e high)
        
    def otimizar_combinatorio(self, Q, n_vars):
        """Retorna uma amostra (sample) baseada na minimização da matriz Q."""
        # Encontra o vetor de ativação binário simples que minimiza a energia calculada por Q
        melhor_sample = {}
        min_energia = float('inf')
        
        # Simulação estocástica/recozimento local para encontrar o mínimo atual da matriz Q
        for _ in range(500):
            # Ativa de 1 a 3 variáveis aleatoriamente (simulando restrição de linha)
            sample_cand = {i: 0 for i in range(n_vars)}
            num_ativos = random.randint(1, 3)
            ativos = random.sample(range(n_vars), num_ativos)
            for a in ativos:
                sample_cand[a] = 1
                
            # Calcula energia: E = sum(Q_ii * x_i) + sum(Q_ij * x_i * x_j)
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

def simular_pipeline_reparo(estrategia_punicao="ATUAL"):
    """
    Simula o loop de MAX_QUBO_ROUNDS para resolver um problema acoplado (Binary Search).
    Varia a estratégia de punição para medir a velocidade de fuga de mínimos locais falsos.
    """
    random.seed(42) # Garante determinismo no teste de estresse
    n_vars = 30
    par_certo = (5, 12) # Suponha que a correção exija ativar a mutação 5 (while) e 12 (if interno)
    
    # Inicia candidatos parecidos com o comportamento do seu código
    cands = []
    for i in range(n_vars):
        # Simula mistura de tiers e sbfl
        tier = 1 if i < 10 else 2
        sbfl = 0.8 if i in [5, 12, 6, 13] else 0.1 # Linhas suspeitas parecidas
        res = 1.2 if i == 6 else 0.0 # Memória viciada na linha ERRADA (6) que causou o problema!
        cands.append({"ln": 10 if i < 15 else 20, "tier": tier, "sbfl": sbfl, "res": res})
        
    # Inicializa Matriz Q original do MEA v14.5.1
    Q = {}
    for i, ci in enumerate(cands):
        peso_t = {0: -3.5, 1: -1.5, 2: 0.4}.get(ci["tier"], 1.0)
        Q[(i, i)] = round(peso_t - 2.0 * ci["sbfl"] - 0.5 * min(1.5, ci["res"]), 4)
    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            Q[(i, j)] = 10.0 if cands[i]["ln"] == cands[j]["ln"] else 4.5

    brain = MiniBrainSimulado(n_vars, par_certo)
    testados = set()
    qubo_calls = 0
    sucesso = False
    
    # Loop de Rounds (idêntico ao seu main loop)
    for round_idx in range(60):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1)
        
        if not ativos:
            break
            
        # Condição de Sucesso Semântico Real (Oráculo)
        if par_certo[0] in ativos and par_certo[1] in ativos:
            sucesso = True
            break
            
        # Se o grupo já foi testado, aplica a punição sob teste
        if all(i in testados for i in ativos):
            for i in ativos:
                if estrategia_punicao == "ATUAL":
                    Q[(i, i)] += 12.0  # Punção estática do v14.5.1
                else:
                    # Nova punição adaptativa geométrica do v14.6
                    Q[(i, i)] += round(8.0 * (qubo_calls / 10.0), 4)
            continue
            
        # Registra como testado (simula falha nos asserts / timeout no sandbox)
        for i in ativos:
            testados.add(i)
            # Simula o platô: mesmo que melhore um pouco, o feedback original dá o coice fixo
            if estrategia_punicao == "ATUAL":
                Q[(i, i)] += 12.0
            else:
                # Na nova estratégia, se falhar mas não for o par completo, a punição é balanceada
                Q[(i, i)] += 6.0

    return sucesso, qubo_calls

if __name__ == "__main__":
    print("=" * 80)
    print("🧪 MEA KERNEL DIAGNOSTIC — TESTE DE ESTRÉSS DE TOPOLOGIA QUBO")
    print("=" * 80)
    
    # Teste 1: Estratégia Atual (Fixa +12.0)
    suc_atual, rounds_atual = simular_pipeline_reparo("ATUAL")
    print(f"Estratégia v14.5.1 (Punição Fixa +12.0):")
    print(f"  -> Conseguiu resolver o bug acoplado? {'SÍM' if suc_atual else 'NÃO (Esgotou os 60 rounds)'}")
    print(f"  -> Total de Rounds executados: {rounds_atual}")
    print("-" * 80)
    
    # Teste 2: Nova Estratégia v14.6 (Geométrica Adaptativa)
    suc_nova, rounds_nova = simular_pipeline_reparo("GEOMETRICA_ADAPTATIVA")
    print(f"Estratégia v14.6 Proposta (Punição Geométrica/Estocástica):")
    print(f"  -> Conseguiu resolver o bug acoplado? {'SÍM (Sucesso)' if suc_nova else 'NÃO'}")
    print(f"  -> Total de Rounds executados até convergir: {rounds_nova}")
    print("=" * 80)
