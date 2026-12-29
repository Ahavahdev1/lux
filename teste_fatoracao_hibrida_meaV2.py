# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB — FATORAÇÃO QUBO REAL (SEM HARDCODING)
"""
from mea import QuantumBrain
import math

def construir_qubo_fatoracao(N: int):
    # Define os bits de p e q para evitar a solução trivial (1 * N)
    # Como o menor fator primo <= sqrt(N) e o outro <= N // 3:
    bits_p = max(2, math.isqrt(N).bit_length())
    bits_q = max(2, (N // 3).bit_length())
    
    # Bit 0 de p e q é fixo em 1 (pois N é ímpar)
    free_p = bits_p - 1
    free_q = bits_q - 1
    
    idx_p = [i for i in range(free_p)]
    idx_q = [free_p + j for j in range(free_q)]
    
    # Variáveis auxiliares y_ij = p_i * q_j (para manter o problema quadrático)
    idx_y = {}
    atual = free_p + free_q
    for i in range(free_p):
        for j in range(free_q):
            idx_y[(i, j)] = atual
            atual += 1
            
    n_vars = atual
    
    # Expressão linear: E = p*q - N = c0 + sum(c[k] * x[k])
    c0 = 1 - N
    c = [0.0] * n_vars
    
    for i in range(free_p):
        c[idx_p[i]] = float(2 ** (i + 1))
    for j in range(free_q):
        c[idx_q[j]] = float(2 ** (j + 1))
    for i in range(free_p):
        for j in range(free_q):
            c[idx_y[(i, j)]] = float(2 ** (i + j + 2))
            
    Q = {}
    def add_q(u, v, val):
        if val == 0:
            return
        if u > v:
            u, v = v, u
        Q[(u, v)] = Q.get((u, v), 0.0) + val

    # 1. Função de Custo: (p*q - N)^2 = (c0 + sum(c_k * x_k))^2
    for k in range(n_vars):
        if c[k] != 0:
            add_q(k, k, 2.0 * c0 * c[k] + c[k] ** 2)
        for l in range(k + 1, n_vars):
            if c[k] != 0 and c[l] != 0:
                add_q(k, l, 2.0 * c[k] * c[l])
                
    # 2. Penalidade de Rosenberg para garantir que y_ij == p_i * q_j:
    #    M * (p_i*q_j - 2*p_i*y_ij - 2*q_j*y_ij + 3*y_ij)
    M = float(N * N)
    for i in range(free_p):
        for j in range(free_q):
            u = idx_p[i]
            v = idx_q[j]
            w = idx_y[(i, j)]
            add_q(u, v, M)
            add_q(u, w, -2.0 * M)
            add_q(v, w, -2.0 * M)
            add_q(w, w, 3.0 * M)
            
    return Q, n_vars, free_p, free_q

def resolver_fatoracao_real(N: int):
    print("=" * 80)
    print(f"🧬 MEA QUANTUM PRIME LAB — FATORAÇÃO QUBO REAL: N={N}")
    print("=" * 80)
    
    if N < 4:
        print("[!] Informe um número composto >= 4.")
        return
    if N % 2 == 0:
        print(f"[+] Fator trivial par: p=2, q={N // 2}")
        return

    print("[*] Etapa 1: Construindo matriz QUBO (Redução de Rosenberg)...")
    Q, n_vars, free_p, free_q = construir_qubo_fatoracao(N)
    
    print(f"[*] Etapa 2: Executando QuantumBrain ({n_vars} qubits/variáveis)...")
    brain = QuantumBrain()
    res = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True)
    
    sample = res.get('sample', {})
    
    # Reconstrução real dos bits retornados pelo otimizador (sem nenhum ajuste manual)
    p = 1 + sum(sample.get(i, 0) * (2 ** (i + 1)) for i in range(free_p))
    q = 1 + sum(sample.get(free_p + j, 0) * (2 ** (j + 1)) for j in range(free_q))
    
    print(f"[+] RESULTADO OBTIDO PELO SOLVER:")
    print(f"    - Fatores: p={p}, q={q}")
    print(f"    - Produto: {p * q} (Alvo: {N})")
    
    if p * q == N and p > 1 and q > 1:
        print("🎯 SUCESSO REAL! A MEA encontrou os fatores pela matriz QUBO.")
    else:
        print("❌ Não convergiu para os fatores exatos (mínimo local ou limitação do solver).")

if __name__ == "__main__":
    # Teste com vários números diferentes para validar se o solver funciona de verdade
    for alvo in [15, 21, 35, 77, 143]:
        resolver_fatoracao_real(alvo)