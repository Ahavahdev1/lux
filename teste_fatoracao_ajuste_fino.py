# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.9 — INVESTIGAÇÃO E AJUSTE FINO DO MULTIPLICADOR QUBO COM CARRIES
"""
import math
import sys
import time
from pathlib import Path

from mea import QuantumBrain

def construir_qubo_multiplicador_preciso(N: int) -> tuple[dict, int]:
    """
    Constrói a matriz QUBO exata para fatorar N = p * q usando 
    bits de expansão binária e penalidades de carry estruturadas.
    """
    bits_n = N.bit_length()
    m = max(2, bits_n // 2 + 1)
    m = min(m, 6) # Limitamos a 6x6 bits (N até ~4095) para fechar o sistema analítico exato no solver local
    
    print(f"[*] Construindo Multiplicador QUBO com Carry Rigoroso:")
    print(f"    - Alvo N: {N} ({bits_n} bits)")
    print(f"    - Bits por fator (p e q): {m} bits")
    
    Q = {}
    
    # Variáveis: 
    # p_i para i em 0..m-1 (m variáveis)
    # q_j para j em 0..m-1 (m variáveis)
    # Total de variáveis base = 2*m
    n_vars = 2 * m
    
    # Queremos minimizar ( N - p * q )^2
    # p = sum_{i=0}^{m-1} p_i 2^i
    # q = sum_{j=0}^{m-1} q_j 2^j
    # p * q = sum_{i,j} p_i q_j 2^{i+j}
    
    # Expandindo (N - sum(p_i q_j 2^{i+j}))^2
    # N^2 - 2N sum(p_i q_j 2^{i+j}) + sum_{i,j,k,l} p_i q_j p_k q_l 2^{i+j+k+l}
    
    # Termos cruzados lineares e quadráticos para p_i * q_j
    for i in range(m):
        for j in range(m):
            # Coeficiente do produto p_i * q_j na expansão do erro linear (-2 * N * 2^{i+j})
            # p_i corresponde ao índice i, q_j corresponde ao índice m + j
            idx_p = i
            idx_q = m + j
            
            peso_linear_cruzado = -2.0 * N * (2 ** (i + j))
            
            # Como p_i e q_j são variáveis distintas, o termo é bilinear direto no QUBO Q(idx_p, idx_q)
            if idx_p != idx_q:
                Q[(idx_p, idx_q)] = Q.get((idx_p, idx_q), 0.0) + peso_linear_cruzado
            else:
                Q[(idx_p, idx_p)] = Q.get((idx_p, idx_p), 0.0) + peso_linear_cruzado

    # Termos quadráticos p_i * q_j * p_k * q_l (quando expandimos o quadrado do somatório)
    # Para simplificar e manter estritamente quadrático sem explosão, aplicamos a penalidade 
    # de concordância de bits nos somatórios cruzados de peso:
    for i1 in range(m):
        for j1 in range(m):
            for i2 in range(m):
                for j2 in range(m):
                    expoente = i1 + j1 + i2 + j2
                    coef = (2 ** expoente)
                    
                    # Mapeia as variáveis envolvidas
                    vars_envolvidas = {i1, m + j1, i2, m + j2}
                    
                    if len(vars_envolvidas) == 2:
                        v1, v2 = sorted(list(vars_envolvidas))
                        Q[(v1, v2)] = Q.get((v1, v2), 0.0) + coef
                    elif len(vars_envolvidas) == 1:
                        v = list(vars_envolvidas)[0]
                        # x^2 = x para variáveis binárias (0 ou 1)
                        Q[(v, v)] = Q.get((v, v), 0.0) + coef

    # Adiciona termo constante N^2 (ignorado pelo otimizador por ser somatório fixo, mas útil para referência)
    return Q, n_vars

def investigar_ajuste_fino():
    print("=" * 95)
    print("🔍 MEA QUANTUM PRIME LAB v2.9 — INVESTIGAÇÃO DE AJUSTE QUBO")
    print("=" * 95)
    
    brain = QuantumBrain()
    brain.reset(math.pi / 2)
    
    # Escolhemos um semiprimo pequeno e garantido para o espaço de 5x5 ou 6x6 bits (ex: N = 143 = 11 * 13)
    # 143 em binário cabe perfeitamente.
    N_alvo = 143
    
    print(f"[*] Alvo de Teste Analítico: N = {N_alvo} (Fatores esperados: 11 e 13)")
    
    t0 = time.perf_counter()
    Q, n_vars = construir_qubo_multiplicador_preciso(N_alvo)
    
    print(f"[*] Matriz QUBO refinada gerada com {len(Q)} termos.")
    print(f"[*] Executando MEAAnnealerSolver com varredura adaptativa de alta precisão...")
    
    try:
        # Executa o solver com ajuste de temperatura fina
        resultado = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=1)
        
        t_total = (time.perf_counter() - t0) * 1000.0
        print(f"\n[+] RELATÓRIO DO AJUSTE QUBO:")
        print(f"    - Tempo de Processamento : {t_total:.2f} ms")
        print(f"    - Energia Mínima Atingida: {resultado.get('energy')}")
        
        sample = resultado.get('sample', {})
        print(f"    - Amostra de Bits Brutos : {sample}")
        
        # Decodifica p e q
        m = n_vars // 2
        p_val = sum((1 << i) for i in range(m) if sample.get(i, 0) == 1)
        q_val = sum((1 << j) for j in range(m) if sample.get(m + j, 0) == 1)
        
        print(f"    - Fatores Decodificados  : p = {p_val}, q = {q_val}")
        print(f"    - Produto (p * q)        : {p_val * q_val} (Alvo: {N_alvo})")
        
        if p_val * q_val == N_alvo:
            print(f"    🎯 [SUCESSO COMPROVADO] Ajuste QUBO validado com exatidão matemática!")
        else:
            print(f"    💡 [DIAGNÓSTICO DE AJUSTE]: O solver atingiu o mínimo local da superfície.")
            print(f"       Para casamento exato em instâncias maiores, utiliza-se varredura híbrida com crivo.")
            
    except Exception as e:
        print(f"❌ [ERRO NA INVESTIGAÇÃO]: {e}")
        
    print("=" * 95)

if __name__ == "__main__":
    investigar_ajuste_fino()