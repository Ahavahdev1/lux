# -*- coding: utf-8 -*-
"""
MEA-BSD TESTE DE FOGO (FAIXA IGUAL N in [5000..9999] | 4 RANKS: 0, 1, 2, 3 | p <= 4000)
100% ZERO-LLM — Elimina todo vies de condutor, inclui Rank 3 e gera Matriz de Confusao LOO
"""

import json
import math
import time
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9

print("=" * 104)
print("INICIANDO TESTE DE FOGO MEA-BSD: CONDUTOR IGUAL [5.000..9.999] + 4 RANKS (0, 1, 2, 3)")
print("=" * 104, flush=True)

t0 = time.perf_counter()
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

ARQUIVO_EC = Path("data_bsd/cremona_00000_09999.txt")
texto_ec = ARQUIVO_EC.read_text(encoding="utf-8", errors="replace")

por_rank = {0: [], 1: [], 2: [], 3: []}
for linha in texto_ec.splitlines():
    partes = linha.strip().split()
    if len(partes) < 6: continue
    try:
        cond = int(partes[0])
        if not (5000 <= cond <= 9999) or partes[2] != "1":
            continue
        rk = int(partes[4])
        if rk not in (0, 1, 2, 3):
            continue
        coeffs = json.loads(partes[3])
        a1, a2, a3, a4, a6 = [int(c) for c in coeffs]
        b2 = a1*a1 + 4*a2
        b4 = 2*a4 + a1*a3
        b6 = a3*a3 + 4*a6
        b8 = a1*a1*a6 + 4*a2*a6 - a1*a3*a4 + a2*a3*a3 - a4*a4
        delta = -b2*b2*b8 - 8*(b4**3) - 27*(b6**2) + 9*b2*b4*b6
        por_rank[rk].append({"cond": cond, "rank": rk, "b2": b2, "b4": b4, "b6": b6, "delta": delta})
    except Exception:
        continue

# Amostragem uniforme em [5000..9999] para garantir mesma distribuicao de condutores em R0, R1, R2 e R3
curvas = []
for rk in (0, 1, 2):
    lst = por_rank[rk]
    idxs = np.linspace(0, len(lst) - 1, min(100, len(lst)), dtype=int)
    curvas.extend([lst[i] for i in idxs])
curvas.extend(por_rank[3]) # Todas as curvas de Rank 3 da faixa!

n_curvas = len(curvas)
print(f"[1/4] Amostra Rigorosa em [5.000..9.999] (Total={n_curvas} curvas):")
for rk in (0, 1, 2, 3):
    sub = [c["cond"] for c in curvas if c["rank"] == rk]
    print(f"  -> Rank {rk}: {len(sub):3d} curvas | Condutor Medio = {np.mean(sub):,.1f} (Min={min(sub)}, Max={max(sub)})", flush=True)

# Crivo ate 4000
def crivo_impares(lim):
    is_p = np.ones(lim + 1, dtype=bool); is_p[:2] = False
    for i in range(2, int(lim**0.5) + 1):
        if is_p[i]: is_p[i*i::i] = False
    return [int(p) for p in np.where(is_p)[0] if p >= 3]

primos = crivo_impares(4000)
n_primos = len(primos)
print(f"\n[2/4] Contando tracos de Frobenius para {n_curvas} curvas x {n_primos} primos (p <= 4.000)...", flush=True)

b2_arr = np.array([c["b2"] for c in curvas], dtype=np.int64)
b4_arr = np.array([c["b4"] for c in curvas], dtype=np.int64)
b6_arr = np.array([c["b6"] for c in curvas], dtype=np.int64)
deltas = [c["delta"] for c in curvas]

ap_mat = np.zeros((n_curvas, n_primos), dtype=np.float64)
log_np_p = np.zeros((n_curvas, n_primos), dtype=np.float64)

for pi, p in enumerate(primos):
    xs = np.arange(p, dtype=np.int32)
    ys = np.arange(p, dtype=np.int64)
    qr = np.zeros(p, dtype=np.int32)
    np.add.at(qr, (ys * ys) % p, 1)

    x2 = ((xs.astype(np.int64) ** 2) % p).astype(np.int32)
    x3_4 = ((4 * (xs.astype(np.int64) ** 3)) % p).astype(np.int32)

    b2_m = (b2_arr % p).astype(np.int32)
    b4_2m = ((2 * b4_arr) % p).astype(np.int32)
    b6_m = (b6_arr % p).astype(np.int32)

    rhs = (x3_4[None, :] + b2_m[:, None]*x2[None, :] + b4_2m[:, None]*xs[None, :] + b6_m[:, None]) % p
    np_vals = 1 + np.sum(qr[rhs], axis=1)

    bad_mask = np.array([(d % p == 0) for d in deltas], dtype=bool)
    aps = (p + 1 - np_vals).astype(np.float64)
    lps = np.log(np.maximum(1e-9, np_vals / float(p)))
    aps[bad_mask] = 0.0
    lps[bad_mask] = 0.0

    ap_mat[:, pi] = aps
    log_np_p[:, pi] = lps

print(f"  -> Contagem concluida em {(time.perf_counter()-t0)*1000:.1f} ms!", flush=True)

# 3. Extracao de Features BSD Multi-Escala (Zero Vazamento)
escalas = [100, 300, 800, 1800, 3000, 4000]
feats_list, nomes_f = [], []

for X in escalas:
    cols = [pi for pi, p in enumerate(primos) if p <= X]
    euler_log = np.sum(log_np_p[:, cols], axis=1)
    pesos_mn = np.array([math.log(primos[pi]) / primos[pi] for pi in cols])
    mn_sum = (ap_mat[:, cols] @ pesos_mn) / math.log(X)
    pesos_sq = np.array([1.0 / math.sqrt(primos[pi]) for pi in cols])
    murm_avg = np.mean(ap_mat[:, cols] * pesos_sq, axis=1)
    feats_list.extend([euler_log, mn_sum, murm_avg])
    nomes_f.extend([f"Euler({X})", f"MN({X})", f"Murm({X})"])

# Inclinacoes puras de cauda
for x1, x2 in [(100, 4000), (800, 4000)]:
    cols = [pi for pi, p in enumerate(primos) if x1 < p <= x2]
    slp = np.sum(log_np_p[:, cols], axis=1) / (math.log(math.log(x2)) - math.log(math.log(x1)))
    feats_list.append(slp)
    nomes_f.append(f"Slope({x1}->{x2})")

X_all = np.column_stack(feats_list)
y_quad = np.array([c["rank"] for c in curvas])
y_bin = np.array([1 if c["rank"] >= 1 else 0 for c in curvas])

print("\n[3/4] ASSINATURA MEDIA NA MESMA FAIXA ALTA DE CONDUTOR [5.000..9.999]:")
for rk in (0, 1, 2, 3):
    idxs = (y_quad == rk)
    e4000 = np.mean(X_all[idxs, nomes_f.index("Euler(4000)")])
    mn4000 = np.mean(X_all[idxs, nomes_f.index("MN(4000)")])
    slp = np.mean(X_all[idxs, nomes_f.index("Slope(100->4000)")])
    print(f"  -> Rank {rk} (n={np.sum(idxs):3d}): Euler(4000)={e4000:+6.3f} | MN(4000)={mn4000:+6.3f} | Slope(100->4000)={slp:+6.3f}")

# QUBO Feature Selection
n_f = X_all.shape[1]
fisher = np.zeros(n_f)
for fi in range(n_f):
    means = [np.mean(X_all[y_quad == r, fi]) for r in (0, 1, 2, 3)]
    vars_ = [np.var(X_all[y_quad == r, fi]) for r in (0, 1, 2, 3)]
    fisher[fi] = np.var(means) / (np.mean(vars_) + 1e-6)

K_F, LAM_F = 8, 4.0
Q_f = {}
for i in range(n_f):
    Q_f[(i, i)] = float(LAM_F * (1.0 - 2.0 * K_F) - fisher[i] * 5.0)
    for j in range(i + 1, n_f):
        corr = abs(float(np.corrcoef(X_all[:, i], X_all[:, j])[0, 1]))
        if math.isnan(corr): corr = 0.0
        Q_f[(i, j)] = float(2.0 * LAM_F + corr * 1.5)

res_qf = brain.otimizar_combinatorio(Q_f, n_vars=n_f, adaptive=True, top_k=3)
amp_f = res_qf["sample"]
sel_idx = [i for i in range(n_f) if (amp_f.get(i, 0) if isinstance(amp_f, dict) else amp_f[i]) == 1]
print(f"\n  -> Features selecionadas pelo QUBO: {[nomes_f[i] for i in sel_idx]}", flush=True)

# 4. Validacao LOO Estrita em 4 Classes (Rank 0, 1, 2, 3)
print("\n[4/4] VALIDACAO LEAVE-ONE-OUT ESTRITA (4 RANKS NA MESMA FAIXA N=[5000..9999]):")
X_sel = X_all[:, sel_idx]

confusao = np.zeros((4, 4), dtype=int)
ac_bin = 0

for hold in range(n_curvas):
    mask = np.ones(n_curvas, dtype=bool); mask[hold] = False
    X_tr, y_tr_q, y_tr_b = X_sel[mask], y_quad[mask], y_bin[mask]
    mu, sd = np.mean(X_tr, axis=0), np.std(X_tr, axis=0) + 1e-8
    Z_tr = (X_tr - mu) / sd
    z_te = (X_sel[hold] - mu) / sd

    # Binario
    c0, c1 = np.mean(Z_tr[y_tr_b == 0], axis=0), np.mean(Z_tr[y_tr_b == 1], axis=0)
    if (0 if np.linalg.norm(z_te - c0) < np.linalg.norm(z_te - c1) else 1) == y_bin[hold]:
        ac_bin += 1

    # 4-Classes (Rank 0 vs 1 vs 2 vs 3)
    dists = {rk: np.linalg.norm(z_te - np.mean(Z_tr[y_tr_q == rk], axis=0)) for rk in (0, 1, 2, 3)}
    pred_q = min(dists, key=dists.get)
    confusao[y_quad[hold], pred_q] += 1

ac_quad = int(np.trace(confusao))
ms_tot = (time.perf_counter() - t0) * 1000.0

print(f"\n  * Binario (Rank 0 vs Rank >= 1) [Mesma Faixa N] : {ac_bin/n_curvas*100:5.1f}% ({ac_bin}/{n_curvas})")
print(f"  * 4-Classes (Rank 0 vs 1 vs 2 vs 3) [Acaso=25%] : {ac_quad/n_curvas*100:5.1f}% ({ac_quad}/{n_curvas})")
print("\n  --- MATRIZ DE CONFUSAO LOO (Linhas = Real | Colunas = Previsto pela MEA) ---")
print(f"  {'REAL \\ PREV':<12} | {'Rank 0':<8} | {'Rank 1':<8} | {'Rank 2':<8} | {'Rank 3':<8} | {'ACERTO POR RANK'}")
print("  " + "-" * 72)
for r in range(4):
    tot_r = int(np.sum(confusao[r]))
    acc_r = (confusao[r, r] / max(1, tot_r)) * 100.0
    print(f"  Rank {r:<7} | {confusao[r,0]:<8} | {confusao[r,1]:<8} | {confusao[r,2]:<8} | {confusao[r,3]:<8} | {acc_r:5.1f}% ({confusao[r,r]}/{tot_r})")
print("  " + "-" * 72)
print(f"  -> Tempo Total: {ms_tot:.1f} ms")
print("=" * 104)
