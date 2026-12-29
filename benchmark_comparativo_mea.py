# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB — BENCHMARK COMPARATIVO:
[A] QUBO Direto (Rosenberg + M calibrado + top_k)
vs
[B] QUBO Multiplicador Bit-a-Bit com Carry (Pesos Pequenos / Esparso)
"""
from mea import QuantumBrain
import math
import time


def extrair_candidatos(res):
    """Extrai todos os candidatos retornados (suporta sample único e top_k)."""
    candidatos = []
    if not isinstance(res, dict):
        return candidatos
    if isinstance(res.get('sample'), dict):
        candidatos.append(res['sample'])
    for k, v in res.items():
        if isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    if 'sample' in item and isinstance(item['sample'], dict):
                        candidatos.append(item['sample'])
                    else:
                        candidatos.append(item)
                elif isinstance(item, (tuple, list)):
                    for sub in item:
                        if isinstance(sub, dict):
                            candidatos.append(sub)
                            break
    return candidatos


# ==============================================================================
# MÉTODO A: ROSENBERG DIRETO COM M PROPORCIONAL AO MAIOR COEFICIENTE (c_max)
# ==============================================================================
def construir_qubo_direto(N: int, mult_cmax: float):
    bits_p = max(2, math.isqrt(N).bit_length())
    bits_q = max(2, (N // 3).bit_length())
    free_p, free_q = bits_p - 1, bits_q - 1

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

    c_max = float(2 ** (free_p + free_q))
    M = max(float(4 * N), mult_cmax * c_max)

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


# ==============================================================================
# MÉTODO B: MULTIPLICADOR BINÁRIO BIT-A-BIT COM CARRY (PESOS PEQUENOS)
# ==============================================================================
def construir_qubo_carry(N: int, M_y: float):
    bits_p = max(2, math.isqrt(N).bit_length())
    bits_q = max(2, (N // 3).bit_length())
    free_p, free_q = bits_p - 1, bits_q - 1

    idx_p = [i for i in range(free_p)]
    idx_q = [free_p + j for j in range(free_q)]
    idx_y = {}
    atual = free_p + free_q
    for i in range(free_p):
        for j in range(free_q):
            idx_y[(i, j)] = atual
            atual += 1

    # Coluna k = 0 já está satisfeita (p0 * q0 = 1 = N0 para N ímpar).
    # Colunas k = 1 .. K_max:
    K_max = bits_p + bits_q - 1
    carries = {0: []}  # lista de (var_idx, peso_potencia_2)
    max_carry_anterior = 0
    colunas = []

    for k in range(1, K_max + 1):
        N_k = (N >> k) & 1
        lin_k = {}

        def add_lin(var_idx, coeff):
            lin_k[var_idx] = lin_k.get(var_idx, 0.0) + coeff

        # Produtos parciais p_i * q_j com i + j == k
        num_parciais = 0
        for i in range(bits_p):
            j = k - i
            if 0 <= j < bits_q:
                num_parciais += 1
                if i == 0 and j > 0:
                    add_lin(idx_q[j - 1], 1.0)
                elif j == 0 and i > 0:
                    add_lin(idx_p[i - 1], 1.0)
                elif i > 0 and j > 0:
                    add_lin(idx_y[(i - 1, j - 1)], 1.0)

        # Carry de entrada (vindo da coluna k - 1)
        for c_idx, peso in carries[k - 1]:
            add_lin(c_idx, float(peso))

        max_T_k = num_parciais + max_carry_anterior
        max_C_k = 0 if k == K_max else max(0, (max_T_k - N_k) // 2)

        carries[k] = []
        if max_C_k > 0:
            n_bits_c = max_C_k.bit_length()
            for r in range(n_bits_c):
                peso = 2 ** r
                c_idx = atual
                atual += 1
                carries[k].append((c_idx, peso))
                add_lin(c_idx, -2.0 * float(peso))

        colunas.append((-float(N_k), lin_k))
        max_carry_anterior = max_C_k

    n_vars = atual
    Q = {}
    def add_q(u, v, val):
        if val == 0:
            return
        if u > v:
            u, v = v, u
        Q[(u, v)] = Q.get((u, v), 0.0) + val

    # 1. Soma os quadrados das equações de cada coluna: sum_k (E_k)^2
    for const_k, lin_k in colunas:
        items = list(lin_k.items())
        for a in range(len(items)):
            u, cu = items[a]
            add_q(u, u, 2.0 * const_k * cu + cu * cu)
            for b in range(a + 1, len(items)):
                v, cv = items[b]
                add_q(u, v, 2.0 * cu * cv)

    # 2. Penalidade de Rosenberg leve apenas nas auxiliares y_ij
    for i in range(free_p):
        for j in range(free_q):
            u, v, w = idx_p[i], idx_q[j], idx_y[(i, j)]
            add_q(u, v, M_y)
            add_q(u, w, -2.0 * M_y)
            add_q(v, w, -2.0 * M_y)
            add_q(w, w, 3.0 * M_y)

    return Q, n_vars, free_p, free_q


def testar_metodo(brain, N, nome, builder_fn, params_ciclo, max_shots=20, top_k=20, mostrar_keys=False):
    _, n_vars, free_p, free_q = builder_fn(N, params_ciclo[0])
    acertou = False
    melhor_p, melhor_q, menor_erro = 1, 1, float('inf')
    tempo_total = 0.0
    shot_acerto = max_shots
    keys_mostradas = False

    for t in range(1, max_shots + 1):
        param = params_ciclo[(t - 1) % len(params_ciclo)]
        Q, _, _, _ = builder_fn(N, param)

        t0 = time.perf_counter()
        res = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=top_k)
        dt = time.perf_counter() - t0
        tempo_total += dt

        if mostrar_keys and not keys_mostradas:
            print(f"    [debug] Chaves retornadas com top_k={top_k}: {list(res.keys())}")
            keys_mostradas = True

        for sample in extrair_candidatos(res):
            p = 1 + sum(sample.get(i, 0) * (2 ** (i + 1)) for i in range(free_p))
            q = 1 + sum(sample.get(free_p + j, 0) * (2 ** (j + 1)) for j in range(free_q))
            erro = abs(p * q - N)

            if erro < menor_erro:
                menor_erro = erro
                melhor_p, melhor_q = p, q

            if p * q == N and p > 1 and q > 1:
                acertou = True
                shot_acerto = t
                melhor_p, melhor_q = p, q
                menor_erro = 0
                break

        if acertou:
            print(f"    [{nome}] ✅ Shot {t:02d} ({n_vars}q, param={param}): {melhor_p} x {melhor_q} = {N} ({tempo_total:.2f}s)")
            break

    if not acertou:
        print(f"    [{nome}] ❌ Falhou em {max_shots} shots ({n_vars}q) | melhor: {melhor_p} x {melhor_q} = {melhor_p*melhor_q} (err={menor_erro}, {tempo_total:.2f}s)")

    return {
        "qubits": n_vars,
        "sucesso": acertou,
        "p": melhor_p,
        "q": melhor_q,
        "erro": menor_erro,
        "shots": shot_acerto,
        "tempo": tempo_total,
    }


def rodar_duelo():
    alvos = [2021, 3599, 5183, 10403, 16637, 27221, 64507]
    brain = QuantumBrain()
    historico = []

    print("=" * 96)
    print("⚔️  DUELO DE FORMULAÇÕES QUBO NA MEA (LLVM): [A] DIRETO vs [B] BIT-A-BIT CARRY")
    print("=" * 96)

    for idx, N in enumerate(alvos):
        print(f"\n[>] Alvo N = {N}")
        res_a = testar_metodo(
            brain, N, "A-Direto", construir_qubo_direto,
            params_ciclo=[1.5, 4.0, 8.0, 16.0],  # múltiplos de c_max
            max_shots=20, top_k=20, mostrar_keys=(idx == 0)
        )
        res_b = testar_metodo(
            brain, N, "B-Carry ", construir_qubo_carry,
            params_ciclo=[8.0, 16.0, 32.0, 64.0],  # penalidade leve M_y
            max_shots=20, top_k=20, mostrar_keys=False
        )
        historico.append((N, res_a, res_b))

        if not res_a["sucesso"] and not res_b["sucesso"] and N >= 16637:
            # Para se ambos falharem duas vezes seguidas acima de 100 qubits
            if len(historico) >= 2 and not historico[-2][1]["sucesso"] and not historico[-2][2]["sucesso"]:
                print("\n🛑 Ambos os métodos bateram no teto (2 falhas consecutivas).")
                break

    print("\n" + "=" * 96)
    print("📊 PLACAR FINAL: [A] DIRETO vs [B] BIT-A-BIT CARRY")
    print("=" * 96)
    print(f"{'Alvo':<7} | {'[A] Qubits':<10} | {'[A] Status':<16} | {'[A] Tempo':<9} || {'[B] Qubits':<10} | {'[B] Status':<16} | {'[B] Tempo'}")
    print("-" * 96)
    for N, a, b in historico:
        st_a = f"✅ {a['p']}x{a['q']}" if a["sucesso"] else f"❌ err {a['erro']}"
        st_b = f"✅ {b['p']}x{b['q']}" if b["sucesso"] else f"❌ err {b['erro']}"
        print(f"{N:<7} | {a['qubits']:<10} | {st_a:<16} | {a['tempo']:<8.2f}s || {b['qubits']:<10} | {st_b:<16} | {b['tempo']:.2f}s")
    print("=" * 96)


if __name__ == "__main__":
    rodar_duelo()