# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB — BENCHMARK DE ESCALABILIDADE QUBO (23 a 83 QUBITS)
"""
from mea import QuantumBrain
import math
import time

def construir_qubo_fatoracao(N: int):
    bits_p = max(2, math.isqrt(N).bit_length())
    bits_q = max(2, (N // 3).bit_length())
    
    free_p = bits_p - 1
    free_q = bits_q - 1
    
    idx_p = [i for i in range(free_p)]
    idx_q = [free_p + j for j in range(free_q)]
    
    idx_y = {}
    atual = free_p + free_q
    for i in range(free_p):
        for j in range(free_q):
            idx_y[(i, j)] = atual
            atual += 1
            
    n_vars = atual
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

    for k in range(n_vars):
        if c[k] != 0:
            add_q(k, k, 2.0 * c0 * c[k] + c[k] ** 2)
        for l in range(k + 1, n_vars):
            if c[k] != 0 and c[l] != 0:
                add_q(k, l, 2.0 * c[k] * c[l])
                
    M = float(N * N)
    for i in range(free_p):
        for j in range(free_q):
            u, v, w = idx_p[i], idx_q[j], idx_y[(i, j)]
            add_q(u, v, M)
            add_q(u, w, -2.0 * M)
            add_q(v, w, -2.0 * M)
            add_q(w, w, 3.0 * M)
            
    return Q, n_vars, free_p, free_q

def rodar_benchmark():
    # Escada de semiprimos com número crescente de variáveis QUBO:
    # 23 -> 27 -> 34 -> 39 -> 44 -> 53 -> 59 -> 65 -> 76 -> 83 qubits
    alvos = [143, 221, 323, 437, 899, 1147, 2021, 3599, 5183, 10403]
    
    max_tentativas = 3
    limite_tempo_seg = 60.0
    
    brain = QuantumBrain()
    resultados = []
    falhas_seguidas = 0

    print("=" * 85)
    print("🚀 BENCHMARK DE TETO E ESCALA — MEA QUANTUM PRIME LAB")
    print("=" * 85)

    for N in alvos:
        Q, n_vars, free_p, free_q = construir_qubo_fatoracao(N)
        print(f"\n[>] Testando N={N} | Qubits/Variáveis: {n_vars} | Termos QUBO: {len(Q)}")
        
        acertou = False
        melhor_p, melhor_q = 1, 1
        menor_erro = float('inf')
        tempo_total = 0.0
        tentativa_usada = 0
        
        for t in range(1, max_tentativas + 1):
            tentativa_usada = t
            t0 = time.perf_counter()
            res = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True)
            dt = time.perf_counter() - t0
            tempo_total += dt
            
            sample = res.get('sample', {})
            p = 1 + sum(sample.get(i, 0) * (2 ** (i + 1)) for i in range(free_p))
            q = 1 + sum(sample.get(free_p + j, 0) * (2 ** (j + 1)) for j in range(free_q))
            
            erro = abs(p * q - N)
            if erro < menor_erro:
                menor_erro = erro
                melhor_p, melhor_q = p, q
                
            if p * q == N and p > 1 and q > 1:
                acertou = True
                print(f"    ✅ Tentativa {t}: {p} x {q} = {N} ({dt:.3f}s)")
                break
            else:
                print(f"    ❌ Tentativa {t}: {p} x {q} = {p*q} (erro: {erro}, {dt:.3f}s)")
            
            if tempo_total > limite_tempo_seg:
                print(f"    ⏱️ Tempo limite ({limite_tempo_seg}s) excedido para N={N}.")
                break

        resultados.append({
            "N": N,
            "qubits": n_vars,
            "sucesso": acertou,
            "p": melhor_p,
            "q": melhor_q,
            "tentativas": tentativa_usada,
            "tempo": tempo_total
        })

        if acertou:
            falhas_seguidas = 0
        else:
            falhas_seguidas += 1
            if falhas_seguidas >= 2:
                print("\n🛑 Teto atingido (2 falhas consecutivas). Encerrando benchmark.")
                break

    print("\n" + "=" * 85)
    print("📊 RESUMO DE ESCALABILIDADE DA MEA")
    print("=" * 85)
    print(f"{'Alvo (N)':<10} | {'Qubits':<8} | {'Status':<10} | {'Resultado':<18} | {'Tent.':<6} | {'Tempo (s)'}")
    print("-" * 85)
    for r in resultados:
        status = "✅ EXATO" if r["sucesso"] else "❌ FALHOU"
        prod = f"{r['p']} x {r['q']}"
        print(f"{r['N']:<10} | {r['qubits']:<8} | {status:<10} | {prod:<18} | {r['tentativas']:<6} | {r['tempo']:.3f}s")
    print("=" * 85)

if __name__ == "__main__":
    rodar_benchmark()