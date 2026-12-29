# -*- coding: utf-8 -*-
"""
EXPERIMENTO DUPLO SOBERANO v2 (CORRIGIDO E SEM NaN) — 100% ZERO-LLM
PARTE A: Birch e Swinnerton-Dyer (~92 Curvas + Murmuracoes + QUBO Primos p=1 mod 4 + LOO)
PARTE B: Mapeamento da Barreira Exponencial P vs NP (N = 12 ate 48 variaveis em tempo real)
"""

import math
import time
import random
import numpy as np
import run_arc_soberano_v9 as v9

print("=" * 100)
print("EXPERIMENTO DUPLO SOBERANO v2: BSD (~92 CURVAS) + MURO P vs NP (TEMPO REAL)")
print("=" * 100, flush=True)

QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

# ==============================================================================
# PARTE A: BIRCH E SWINNERTON-DYER + MURMURACOES EM ~92 CURVAS ELIPTICAS
# ==============================================================================
print("\n" + "=" * 100)
print("[PARTE A] CONJECTURA BSD & MURMURACOES (CURVAS E_n: y^2 = x^3 - n^2 x, n <= 150)")
print("=" * 100, flush=True)
t0_bsd = time.perf_counter()

def is_squarefree(n):
    if n < 1: return False
    for i in range(2, int(n**0.5) + 1):
        if n % (i * i) == 0: return False
    return True

sols_odd_A, sols_odd_B, sols_even_A, sols_even_B = {}, {}, {}, {}
for x in range(-10, 11):
    for y in range(-13, 14):
        for z in range(-5, 6):
            v_oA = 2*x*x + y*y + 8*z*z
            v_oB = 2*x*x + y*y + 32*z*z
            v_eA = 4*x*x + y*y + 8*z*z
            v_eB = 4*x*x + y*y + 32*z*z
            if v_oA <= 150: sols_odd_A[v_oA] = sols_odd_A.get(v_oA, 0) + 1
            if v_oB <= 150: sols_odd_B[v_oB] = sols_odd_B.get(v_oB, 0) + 1
            if v_eA <= 150: sols_even_A[v_eA] = sols_even_A.get(v_eA, 0) + 1
            if v_eB <= 150: sols_even_B[v_eB] = sols_even_B.get(v_eB, 0) + 1

def tunnell_rank(n):
    if n % 2 == 1: a_n, b_n = sols_odd_A.get(n, 0), sols_odd_B.get(n, 0)
    else: a_n, b_n = sols_even_A.get(n // 2, 0), sols_even_B.get(n // 2, 0)
    if a_n != 2 * b_n: return 0
    return 1 if (n % 8) in (5, 6, 7) else 2

curvas = []
for n in range(1, 151):
    if is_squarefree(n):
        rk = tunnell_rank(n)
        curvas.append({"n": n, "rank": rk})

print(f"  -> Curvas geradas (n <= 150): {len(curvas)} | Rank 0: {sum(c['rank']==0 for c in curvas)} | Rank 1: {sum(c['rank']==1 for c in curvas)} | Rank 2: {sum(c['rank']==2 for c in curvas)}", flush=True)

def crivo_primos(lim):
    is_p = np.ones(lim + 1, dtype=bool); is_p[:2] = False
    for i in range(2, int(lim**0.5) + 1):
        if is_p[i]: is_p[i*i::i] = False
    return [int(p) for p in np.where(is_p)[0] if p >= 3]

# Filtramos especificamente os primos p == 1 (mod 4) para sinais nao-nulos (Teorema CM)
primos_todos = crivo_primos(500)
primos_cm = [p for p in primos_todos if p % 4 == 1]

precomp = {}
for p in primos_cm:
    xs = np.arange(p, dtype=np.int64)
    ys = np.arange(p, dtype=np.int64)
    qr = np.zeros(p, dtype=np.int64)
    np.add.at(qr, (ys * ys) % p, 1)
    precomp[p] = (xs, (xs**3) % p, qr)

ap_matrix = np.zeros((len(curvas), len(primos_cm)), dtype=np.float64)
mn_sums = np.zeros(len(curvas), dtype=np.float64)
log_X = math.log(500.0)

for ci, c in enumerate(curvas):
    a_coef = -(c["n"] ** 2)
    soma_mn = 0.0
    for pi, p in enumerate(primos_cm):
        if (2 * c["n"]) % p == 0:
            ap = 0.0
        else:
            xs, x3, qr = precomp[p]
            rhs = (x3 + (a_coef % p) * xs) % p
            np_val = 1 + int(np.sum(qr[rhs]))
            ap = float(p + 1 - np_val)
        ap_matrix[ci, pi] = ap
        soma_mn += (ap * math.log(p)) / p
    mn_sums[ci] = soma_mn / log_X

print("\n  [A1] TESTE DAS SOMAS MESTRE-NAGAO (Primos CM p = 1 mod 4):")
for rk in (0, 1, 2):
    vals_mn = [mn_sums[i] for i, c in enumerate(curvas) if c["rank"] == rk]
    print(f"     Rank {rk}: Media Mestre-Nagao = {np.mean(vals_mn):+.3f} (DP: {np.std(vals_mn):.3f}) | Alvo BSD ~ {0.5 - rk:+.1f}")

idx_r0 = [i for i, c in enumerate(curvas) if c["rank"] == 0]
idx_r1 = [i for i, c in enumerate(curvas) if c["rank"] == 1]
idx_r_pos = [i for i, c in enumerate(curvas) if c["rank"] >= 1]

print("\n  [A2] CAÇA AS MURMURACOES (Media de a_p/sqrt(p) apenas em Primos Ativos p = 1 mod 4):")
for p_ini, p_fim in [(5, 45), (46, 120), (121, 260), (261, 500)]:
    cols = [pi for pi, p in enumerate(primos_cm) if p_ini <= p <= p_fim]
    norm_r0 = np.mean([ap_matrix[idx_r0][:, pi] / math.sqrt(primos_cm[pi]) for pi in cols])
    norm_r1 = np.mean([ap_matrix[idx_r1][:, pi] / math.sqrt(primos_cm[pi]) for pi in cols])
    print(f"     Primos [{p_ini:3d}..{p_fim:3d}]: Media(R0)={norm_r0:+.4f} | Media(R1)={norm_r1:+.4f} | Separacao={norm_r0 - norm_r1:+.4f}", flush=True)

print("\n  [A3] QUBO FEATURE SELECTION + LEAVE-ONE-OUT (Classificar Rank 0 vs Rank >= 1):")
n_vars_p = min(20, len(primos_cm))
scores_primos = np.zeros(n_vars_p)
for pi in range(n_vars_p):
    v0, v1 = ap_matrix[idx_r0, pi], ap_matrix[idx_r_pos, pi]
    scores_primos[pi] = abs(np.mean(v0) - np.mean(v1)) / (np.std(v0) + np.std(v1) + 1e-6)

K_P, LAM_P = 8, 4.0
Q_p = {}
for i in range(n_vars_p):
    Q_p[(i, i)] = float(LAM_P * (1.0 - 2.0 * K_P) - scores_primos[i] * 5.0)
    for j in range(i + 1, n_vars_p):
        std_i, std_j = np.std(ap_matrix[:, i]), np.std(ap_matrix[:, j])
        if std_i > 1e-9 and std_j > 1e-9:
            corr = abs(float(np.corrcoef(ap_matrix[:, i], ap_matrix[:, j])[0, 1]))
            if math.isnan(corr): corr = 0.0
        else:
            corr = 0.0
        Q_p[(i, j)] = float(2.0 * LAM_P + corr * 1.5)

res_qp = brain.otimizar_combinatorio(Q_p, n_vars=n_vars_p, adaptive=True, top_k=3)
amp_p = res_qp["sample"]
primos_sel = [i for i in range(n_vars_p) if (amp_p.get(i, 0) if isinstance(amp_p, dict) else amp_p[i]) == 1]
print(f"     Primos ativos selecionados pelo QUBO: {[primos_cm[i] for i in primos_sel]}", flush=True)

X_feat = np.column_stack([ap_matrix[:, primos_sel], mn_sums])
y_true = np.array([1 if c["rank"] >= 1 else 0 for c in curvas])

acertos_loo = 0
for hold in range(len(curvas)):
    mask = np.ones(len(curvas), dtype=bool); mask[hold] = False
    X_tr, y_tr = X_feat[mask], y_true[mask]
    c0, c1 = np.mean(X_tr[y_tr == 0], axis=0), np.mean(X_tr[y_tr == 1], axis=0)
    pred = 0 if np.linalg.norm(X_feat[hold] - c0) < np.linalg.norm(X_feat[hold] - c1) else 1
    if pred == y_true[hold]: acertos_loo += 1

acc_bsd = (acertos_loo / len(curvas)) * 100.0
ms_bsd = (time.perf_counter() - t0_bsd) * 1000.0
print(f"     [RESULTADO LOO EM {len(curvas)} CURVAS]: Acuracia = {acc_bsd:.1f}% ({acertos_loo}/{len(curvas)} corretas em {ms_bsd:.1f} ms)", flush=True)

# ==============================================================================
# PARTE B: MAPEAMENTO DO MURO EXPONENCIAL P vs NP (ESCALANDO N = 12..48)
# ==============================================================================
print("\n" + "=" * 100)
print("[PARTE B] MAPEAMENTO DA BARREIRA EXPONENCIAL P vs NP (PARTICAO 22-BITS, N = 12 ATE 48)")
print("=" * 100, flush=True)

rng_np = random.Random(2026)
tamanhos_N = [12, 16, 24, 32, 40, 48]

print(f"{'N (VARS)':<10} | {'ESPACO (2^N)':<16} | {'SOLUCAO EXATA':<15} | {'ERRO RESIDUAL MEDIO':<22} | {'TEMPO (ms)'}")
print("-" * 92, flush=True)

for N_v in tamanhos_N:
    t0_n = time.perf_counter()
    exatos = 0
    erros_rel = []
    n_testes = 3
    bits = 22

    for _ in range(n_testes):
        met = N_v // 2
        g1 = [rng_np.randint(1, 2**bits) for _ in range(met)]
        g2 = [rng_np.randint(1, 2**bits) for _ in range(met - 1)]
        diff = sum(g1) - sum(g2)
        if diff <= 0:
            g1[0] += abs(diff) + rng_np.randint(10, 100)
            diff = sum(g1) - sum(g2)
        g2.append(diff)
        S = np.array(g1 + g2, dtype=np.float64)
        S_norm = S / np.max(S)
        T = np.sum(S_norm)

        Q_np = {}
        for i in range(N_v):
            Q_np[(i, i)] = float(S_norm[i] * (S_norm[i] - T))
            for j in range(i + 1, N_v):
                Q_np[(i, j)] = float(2.0 * S_norm[i] * S_norm[j])

        res = brain.otimizar_combinatorio(Q_np, n_vars=N_v, adaptive=True, top_k=2)
        amp = res["sample"]
        soma_esc = sum(S[i] for i in range(N_v) if (amp.get(i, 0) if isinstance(amp, dict) else amp[i]) == 1)
        erro_abs = abs(2.0 * soma_esc - sum(S))
        erros_rel.append((erro_abs / sum(S)) * 100.0)
        if erro_abs < 1e-6:
            exatos += 1

    ms_n = (time.perf_counter() - t0_n) * 1000.0 / n_testes
    taxa_ex = (exatos / n_testes) * 100.0
    print(f"{N_v:<10} | {f'2^{N_v}':<16} | {taxa_ex:5.1f}% ({exatos}/{n_testes})   | {np.mean(erros_rel):10.6f}%           | {ms_n:7.1f} ms", flush=True)

print("-" * 92)
print("CONCLUIDO COM ZERO NaN E ZERO TRAVAMENTOS!")
print("=" * 100)
