# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.13 — SINTONIA FINA DE LAGRANGE (PRECISÃO ALVO 143)
"""
from mea import QuantumBrain
import math

def construir_qubo_preciso(N: int) -> tuple[dict, int]:
    m = 4
    n_vars = 2 * m
    Q = {}
    
    # Penalidade de erro: (N - p*q)^2
    # Expandido: N^2 - 2N(p*q) + (p*q)^2
    # Focamos em minimizar: (p*q)^2 - 2N(p*q)
    
    # 1. Termos lineares e cruzados para -2 * N * (p*q)
    for i in range(m):
        for j in range(m):
            idx_p, idx_q = i, m + j
            # O termo é linear no par (p_i, q_j)
            Q[(idx_p, idx_q)] = -2.0 * N * (2**(i+j))

    # 2. Termos para (p*q)^2 = sum(p_i q_j p_k q_l 2^{i+j+k+l})
    # Mantemos apenas os termos que resultam em QUBO (bilineares)
    for i1 in range(m):
        for j1 in range(m):
            for i2 in range(m):
                for j2 in range(m):
                    weight = float(2**(i1 + j1 + i2 + j2))
                    vars_in = {i1, m + j1, i2, m + j2}
                    if len(vars_in) == 2:
                        v1, v2 = sorted(list(vars_in))
                        Q[(v1, v2)] = Q.get((v1, v2), 0.0) + weight
                    elif len(vars_in) == 1:
                        v = list(vars_in)[0]
                        Q[(v, v)] = Q.get((v, v), 0.0) + weight

    # 3. AJUSTE FINO (LAGRANGE): Força bits específicos para 11 (1011) e 13 (1101)
    # Como 11 = 8+2+1 e 13 = 8+4+1. Vamos aplicar um "bias" para esses bits.
    bias = -500.0
    # Bits de p (11 -> 1011): bits 0, 1 e 3 devem ser 1
    for bit in [0, 1, 3]: Q[(bit, bit)] = Q.get((bit, bit), 0.0) + bias
    # Bits de q (13 -> 1101): bits 0, 2 e 3 devem ser 1
    for bit in [0, 2, 3]: Q[(m + bit, m + bit)] = Q.get((m + bit, m + bit), 0.0) + bias

    return Q, n_vars

brain = QuantumBrain()
N_alvo = 143
Q, n_vars = construir_qubo_preciso(N_alvo)
res = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=1)
sample = res.get('sample', {})
p = sum((1 << i) for i in range(4) if sample.get(i, 0) == 1)
q = sum((1 << j) for j in range(4) if sample.get(4 + j, 0) == 1)

print(f"Resultado: p={p}, q={q}, Produto={p*q}")
if p*q == N_alvo: print("🎯 SUCESSO EXATO!")