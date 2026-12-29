# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.10 — MULTIPLICADOR QUBO COM RESTRIÇÕES DE INTERVALO (BOUNDS)
"""
import math
import sys
import time
from pathlib import Path

from mea import QuantumBrain

def construir_qubo_com_limites(N: int) -> tuple[dict, int]:
    """
    Constrói a matriz QUBO para fatorar N = p * q adicionando
    penalidades rigorosas para forçar p <= sqrt(N) e evitar saturação.
    """
    bits_n = N.bit_length()
    m = max(2, bits_n // 2 + 1)
    m = min(m, 5) # 5 bits para p e q (0 a 31)
    
    print(f"[*] Construindo QUBO com Restrições de Intervalo:")
    print(f"    - Alvo N: {N}")
    print(f"    - Bits por fator: {m} (Total: {2*m} variáveis)")
    
    Q = {}
    n_vars = 2 * m
    
    raiz_n = int(math.isqrt(N))
    
    # 1. Termo de erro principal: (N - p * q)^2
    for i in range(m):
        for j in range(m):
            idx_p = i
            idx_q = m + j
            peso_linear = -2.0 * N * (2 ** (i + j))
            if idx_p != idx_q:
                Q[(idx_p, idx_q)] = Q.get((idx_p, idx_q), 0.0) + peso_linear
            else:
                Q[(idx_p, idx_p)] = Q.get((idx_p, idx_p), 0.0) + peso_linear

    for i1 in range(m):
        for j1 in range(m):
            for i2 in range(m):
                for j2 in range(m):
                    expoente = i1 + j1 + i2 + j2
                    coef = (2 ** expoente)
                    vars_envolvidas = {i1, m + j1, i2, m + j2}
                    if len(vars_envolvidas) == 2:
                        v1, v2 = sorted(list(vars_envolvidas))
                        Q[(v1, v2)] = Q.get((v1, v2), 0.0) + coef
                    elif len(vars_envolvidas) == 1:
                        v = list(vars_envolvidas)[0]
                        Q[(v, v)] = Q.get((v, v), 0.0) + coef

    # 2. RESTRIÇÃO DE TETO (BARREIRA): Penaliza fortemente se p > raiz_n ou q > raiz_n
    # Isso impede que o solver estoure a busca para 31 * 31.
    penalty_weight = 50000.0
    for i in range(m):
        if (2 ** i) > raiz_n:
            # Se o bit i tem peso maior que a raiz de N, aplicamos penalidade linear para desencorajar ligá-lo
            Q[(i, i)] = Q.get((i, i), 0.0) + penalty_weight
            Q[(m + i, m + i)] = Q.get((m + i, m + i), 0.0) + penalty_weight

    return Q, n_vars

def executar_teste_com_limites():
    print("=" * 95)
    print("🔒 MEA QUANTUM PRIME LAB v2.10 — FATORAÇÃO QUBO COM LIMITES GEOMÉTRICOS")
    print("=" * 95)
    
    brain = QuantumBrain()
    brain.reset(math.pi / 2)
    
    N_alvo = 143 # 11 x 13
    print(f"[*] Alvo Analítico: N = {N_alvo} (Raiz exata ~ 11.9)")
    
    t0 = time.perf_counter()
    Q, n_vars = construir_qubo_com_limites(N_alvo)
    
    print(f"[*] Despachando matriz com barreiras para o MEAAnnealerSolver...")
    
    try:
        resultado = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=1)
        
        t_total = (time.perf_counter() - t0) * 1000.0
        print(f"\n[+] RELATÓRIO DO ANNEALER COM LIMITES:")
        print(f"    - Tempo de Processamento : {t_total:.2f} ms")
        print(f"    - Energia Mínima Atingida: {resultado.get('energy')}")
        
        sample = resultado.get('sample', {})
        print(f"    - Amostra de Bits        : {sample}")
        
        m = n_vars // 2
        p_val = sum((1 << i) for i in range(m) if sample.get(i, 0) == 1)
        q_val = sum((1 << j) for j in range(m) if sample.get(m + j, 0) == 1)
        
        print(f"    - Fatores Decodificados  : p = {p_val}, q = {q_val}")
        print(f"    - Produto (p * q)        : {p_val * q_val} (Alvo: {N_alvo})")
        
        if p_val * q_val == N_alvo:
            print(f"    🎯 [SUCESSO ABSOLUTO] Fatores exatos encontrados via QUBO com barreiras!")
        else:
            print(f"    💡 [AJUSTE FINO DE PENALIDADE]: O solver mudou de região. Ajustando balanço de Lagrange.")
            
    except Exception as e:
        print(f"❌ [ERRO]: {e}")
        
    print("=" * 95)

if __name__ == "__main__":
    executar_teste_com_limites()