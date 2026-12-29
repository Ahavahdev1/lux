# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB — BENCHMARK TUNADO + INSPEÇÃO DE PARÂMETROS
"""
from mea import QuantumBrain
import inspect
import math
import time

def construir_qubo_fatoracao(N: int, M: float):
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
                
    for i in range(free_p):
        for j in range(free_q):
            u, v, w = idx_p[i], idx_q[j], idx_y[(i, j)]
            add_q(u, v, M)
            add_q(u, w, -2.0 * M)
            add_q(v, w, -2.0 * M)
            add_q(w, w, 3.0 * M)
            
    return Q, n_vars, free_p, free_q

def rodar_benchmark_tunado():
    print("=" * 85)
    print("🔍 INSPEÇÃO DA ENGINE MEA")
    print("=" * 85)
    try:
        sig = inspect.signature(QuantumBrain.otimizar_combinatorio)
        print(f"Assinatura de otimizar_combinatorio: {sig}")
        doc = inspect.getdoc(QuantumBrain.otimizar_combinatorio)
        if doc:
            print(f"Docstring: {doc}")
    except Exception as e:
        print(f"Não foi possível inspecionar: {e}")

    # Testando a partir de 221 (27 qubits) até 3599 (65 qubits)
    alvos = [221, 323, 437, 899, 1147, 1517, 2021, 3599]
    max_tentativas = 20
    multiplicadores_M = [4.0, 10.0, 25.0, 60.0]
    
    brain = QuantumBrain()
    resultados = []
    falhas_seguidas = 0

    print("\n" + "=" * 85)
    print("🚀 BENCHMARK TUNADO (PENALIDADE CALIBRADA + ATÉ 20 SHOTS)")
    print("=" * 85)

    for N in alvos:
        # Calcula só para mostrar n_vars
        _, n_vars, free_p, free_q = construir_qubo_fatoracao(N, float(10 * N))
        print(f"\n[>] Alvo N={N} | Qubits: {n_vars}")
        
        acertou = False
        melhor_p, melhor_q = 1, 1
        menor_erro = float('inf')
        tempo_total = 0.0
        tentativa_usada = 0
        
        for t in range(1, max_tentativas + 1):
            tentativa_usada = t
            mult = multiplicadores_M[(t - 1) % len(multiplicadores_M)]
            M = float(mult * N)
            Q, _, _, _ = construir_qubo_fatoracao(N, M)
            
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
                print(f"    ✅ Shot {t:02d} (M={int(mult)}*N): {p} x {q} = {N} ({dt:.3f}s | total: {tempo_total:.2f}s)")
                break

        if not acertou:
            print(f"    ❌ Não convergiu em {max_tentativas} shots (melhor: {melhor_p} x {melhor_q} = {melhor_p*melhor_q}, erro={menor_erro}, total={tempo_total:.2f}s)")

        resultados.append({
            "N": N,
            "qubits": n_vars,
            "sucesso": acertou,
            "p": melhor_p,
            "q": melhor_q,
            "erro": menor_erro,
            "tentativas": tentativa_usada,
            "tempo": tempo_total
        })

        if acertou:
            falhas_seguidas = 0
        else:
            falhas_seguidas += 1
            if falhas_seguidas >= 2:
                print("\n🛑 Novo teto atingido (2 falhas seguidas). Encerrando.")
                break

    print("\n" + "=" * 85)
    print("📊 RESUMO FINAL — ESCALA TUNADA")
    print("=" * 85)
    print(f"{'Alvo (N)':<10} | {'Qubits':<8} | {'Status':<10} | {'Melhor Resultado':<20} | {'Shots':<6} | {'Tempo Total'}")
    print("-" * 85)
    for r in resultados:
        status = "✅ EXATO" if r["sucesso"] else f"❌ (err {r['erro']})"
        prod = f"{r['p']} x {r['q']}"
        print(f"{r['N']:<10} | {r['qubits']:<8} | {status:<10} | {prod:<20} | {r['tentativas']:<6} | {r['tempo']:.2f}s")
    print("=" * 85)

if __name__ == "__main__":
    rodar_benchmark_tunado()