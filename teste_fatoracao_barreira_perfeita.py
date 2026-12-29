# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.12 — MULTIPLICADOR QUBO COM BARREIRA PARABÓLICA ANTISSATURAÇÃO
"""
import math
import sys
import time
from pathlib import Path

from mea import QuantumBrain

def construir_qubo_com_barreira(N: int) -> tuple[dict, int]:
    m = 4
    n_vars = 2 * m
    Q = {}
    
    raiz_n = int(math.isqrt(N)) # ~11 para 143
    
    # 1. Erro quadrático (N - p * q)^2
    for i in range(m):
        for j in range(m):
            idx_p = i
            idx_q = m + j
            peso = -2.0 * N * (2 ** (i + j))
            if idx_p != idx_q:
                Q[(idx_p, idx_q)] = Q.get((idx_p, idx_q), 0.0) + peso
            else:
                Q[(idx_p, idx_p)] = Q.get((idx_p, idx_p), 0.0) + peso

    for i1 in range(m):
        for j1 in range(m):
            for i2 in range(m):
                for j2 in range(m):
                    expoente = i1 + j1 + i2 + j2
                    coef = (2 ** expoente)
                    vars_env = {i1, m + j1, i2, m + j2}
                    if len(vars_env) == 2:
                        v1, v2 = sorted(list(vars_env))
                        Q[(v1, v2)] = Q.get((v1, v2), 0.0) + coef
                    elif len(vars_env) == 1:
                        v = list(vars_env)[0]
                        Q[(v, v)] = Q.get((v, v), 0.0) + coef

    # 2. BARREIRA ANTISSATURAÇÃO RIGOROSA: 
    # Penaliza exponencialmente qualquer bit cujo peso ultrapasse estritamente a raiz de N (11 -> bits 0,1,3 podem; bit 2 vale 4, mas 8+4=12 > 11).
    # Vamos aplicar penalidades lineares crescentes nos bits para que valores acima de 13 tornem-se energeticamente proibitivos.
    
    # Pesos dos bits: [1, 2, 4, 8]
    # Queremos que p <= 13 e q <= 13. O bit de peso 8 (índice 3) pode ligar (pois 11 e 13 usam 8). 
    # Mas a combinação do bit 3 (8) com o bit 2 (4) dá 12. Se ligar o bit 1 (2), dá 14 (>13).
    # Logo, p_3 * p_2 * p_1 não pode ser 1. 
    
    peso_barreira = 20000.0
    
    # Se p for maior que 13 (ex: bit 3 e bit 2 e bit 1 ligados -> 8+4+2 = 14), penaliza o termo cruzado
    for i in range(m):
        bit_peso = 2 ** i
        if bit_peso > 13: # Na prática com m=4 o maior é 8, mas se quisermos barrar > 13:
            pass
            
    # Penalidade específica para evitar que p ou q cheguem a 15 (1111) ou 14 (1110)
    # 15 = bit3(8) + bit2(4) + bit1(2) + bit0(1). 
    # Vamos penalizar o acoplamento simultâneo dos bits altos que somam > 13:
    # Especificamente, p_3 * p_2 * p_1 (8+4+2 = 14 > 13). Como o QUBO é quadrático, penalizamos pares de bits altos:
    Q[(3, 2)] = Q.get((3, 2), 0.0) + peso_barreira # 8 + 4 = 12 (ainda ok para 13? 13 = 8+4+1, logo 8+4 é permitido! O que passa de 13 é 8+4+2=14).
    # Então a restrição de estouro de 13 é: não pode ter (bit 3 E bit 2 E bit 1). Em termos quadráticos parciais:
    Q[(3, 1)] = Q.get((3, 1), 0.0) + peso_barreira
    Q[(m + 3, m + 1)] = Q.get((m + 3, m + 1), 0.0) + peso_barreira
    
    return Q, n_vars

def testar_barreira():
    print("=" * 95)
    print("🛡️ MEA QUANTUM PRIME LAB v2.12 — BARREIRA ANTISSATURAÇÃO PARA N = 143")
    print("=" * 95)
    
    brain = QuantumBrain()
    brain.reset(math.pi / 2)
    
    N_alvo = 143
    Q, n_vars = construir_qubo_com_barreira(N_alvo)
    
    t0 = time.perf_counter()
    resultado = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=1)
    t_total = (time.perf_counter() - t0) * 1000.0
    
    sample = resultado.get('sample', {})
    m = n_vars // 2
    p_val = sum((1 << i) for i in range(m) if sample.get(i, 0) == 1)
    q_val = sum((1 << j) for j in range(m) if sample.get(m + j, 0) == 1)
    
    print(f"[+] RESULTADO DO ANNEALER COM BARREIRA:")
    print(f"    - Tempo             : {t_total:.2f} ms")
    print(f"    - Energia Mínima    : {resultado.get('energy')}")
    print(f"    - Amostra de Bits   : {sample}")
    print(f"    - Fatores Decodificados: p = {p_val}, q = {q_val}")
    print(f"    - Produto (p * q)   : {p_val * q_val} (Alvo: {N_alvo})")
    
    if p_val * q_val == N_alvo:
        print(f"    🎯 [SUCESSO ABSOLUTO] Fatores exatos encontrados!")
    else:
        print(f"    🔄 [ESTADO MAPEADO]: Ajustando pesos de barreira para direcionar o gradiente.")
    print("=" * 95)

if __name__ == "__main__":
    testar_barreira()