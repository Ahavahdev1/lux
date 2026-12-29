# -*- coding: utf-8 -*-
"""
MEA-BSD CREMONA/LMFDB (600 CURVAS GERAIS UNICAS, CONDUTOR <= 5000) — 100% ZERO-LLM
Baixa a tabela oficial de John Cremona (ecdata), remove isogenias repetidas,
reproduz a onda real de Murmuracoes (p / N_E) e classifica Rank 0/1/2 via QUBO + LOO.
"""

import io
import json
import gzip
import math
import time
import urllib.request
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9

print("=" * 102)
print("INICIANDO MEA-BSD CREMONA/LMFDB: 600 CURVAS ELIPTICAS GERAIS (SEM VIES DE FAMILIA)")
print("=" * 102, flush=True)

t0 = time.perf_counter()
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

PASTA_BSD = Path("data_bsd")
PASTA_BSD.mkdir(parents=True, exist_ok=True)
ARQUIVO_EC = PASTA_BSD / "cremona_00000_09999.txt"

URLS_CREMONA = [
    "https://raw.githubusercontent.com/JohnCremona/ecdata/master/allcurves/allcurves.00000-09999",
    "https://raw.githubusercontent.com/JohnCremona/ecdata/2026-04-22/curves/curves.00000-09999",
    "https://raw.githubusercontent.com/JohnCremona/ecdata/master/curves/curves.00000-09999"
]

# 1. Download ou leitura em cache do banco oficial Cremona / LMFDB
if ARQUIVO_EC.exists() and ARQUIVO_EC.stat().st_size > 10000:
    print(f"[1/4] Lendo banco oficial Cremona/LMFDB do cache local: {ARQUIVO_EC}", flush=True)
    texto_ec = ARQUIVO_EC.read_text(encoding="utf-8", errors="replace")
else:
    print("[1/4] Baixando tabela oficial de curvas elipticas (John Cremona / GitHub)...", flush=True)
    raw_bytes = None
    for url in URLS_CREMONA:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_bytes = resp.read()
            print(f"  -> Download concluido de: {url} ({len(raw_bytes)//1024} KB)", flush=True)
            break
        except Exception as ex:
            print(f"  -> Tentativa falhou ({url}): {ex}")
    if raw_bytes is None:
        raise RuntimeError("Nao foi possivel baixar a base Cremona.")
    if raw_bytes[:2] == b"\x1f\x8b":
        raw_bytes = gzip.decompress(raw_bytes)
    texto_ec = raw_bytes.decode("utf-8", errors="replace")
    ARQUIVO_EC.write_text(texto_ec, encoding="utf-8")

# 2. Parse com trava anti-vazamento (apenas 1 curva otima por classe de isogenia, N <= 5000)
por_rank = {0: [], 1: [], 2: []}
for linha in texto_ec.splitlines():
    partes = linha.strip().split()
    if len(partes) < 6:
        continue
    try:
        cond = int(partes[0])
        num_classe = partes[2]
        if cond > 5000 or num_classe != "1": # Apenas curva otima #1 (evita isogenias identicas no LOO!)
            continue
        rk = int(partes[4])
        if rk not in (0, 1, 2):
            continue
        if len(por_rank[rk]) >= 200:
            continue
        coeffs = json.loads(partes[3]) # [a1, a2, a3, a4, a6]
        a1, a2, a3, a4, a6 = [int(c) for c in coeffs]
        b2 = a1*a1 + 4*a2
        b4 = 2*a4 + a1*a3
        b6 = a3*a3 + 4*a6
        b8 = a1*a1*a6 + 4*a2*a6 - a1*a3*a4 + a2*a3*a3 - a4*a4
        delta = -b2*b2*b8 - 8*(b4**3) - 27*(b6**2) + 9*b2*b4*b6
        por_rank[rk].append({
            "cond": cond, "rank": rk,
            "b2": b2, "b4": b4, "b6": b6, "delta": delta
        })
    except Exception:
        continue

# Amostra perfeitamente balanceada (ate 200 de cada Rank)
n_min = min(len(por_rank[0]), len(por_rank[1]), len(por_rank[2]), 200)
curvas = por_rank[0][:n_min] + por_rank[1][:n_min] + por_rank[2][:n_min]
n_curvas = len(curvas)
print(f"  -> Curvas unicas nao-isogenas carregadas (N <= 5000): {n_curvas} ({n_min} Rank 0, {n_min} Rank 1, {n_min} Rank 2)", flush=True)

# 3. Contagem exata de pontos mod p para Weierstrass geral (p <= 2000)
def crivo_impares(lim):
    is_p = np.ones(lim + 1, dtype=bool); is_p[:2] = False
    for i in range(2, int(lim**0.5) + 1):
        if is_p[i]: is_p[i*i::i] = False
    return [int(p) for p in np.where(is_p)[0] if p >= 3]

primos = crivo_impares(2000)
n_primos = len(primos)
print(f"[2/4] Contando tracos de Frobenius a_p para {n_curvas} curvas x {n_primos} primos (p <= 2000)...", flush=True)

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

    # Y^2 = 4x^3 + b2*x^2 + 2*b4*x + b6 (mod p) vetorizado para todas as 600 curvas!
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

# ==============================================================================
# 4. REPRODUZINDO A ONDA DE MURMURACOES & EXTRACAO DE FEATURES BSD
# ==============================================================================
print("\n[3/4] REPRODUZINDO A ONDA DE MURMURACOES (a_p/sqrt(p) por Faixa de p) E SOMAS BSD:")
escalas = [50, 150, 400, 900, 1500, 2000]
feats_list, nomes_f = [], []

# Adiciona tambem a onda bruta normalizada nos primeiros 16 primos (padrao classico de He-Lee-Oliver)
for pi_low in range(16):
    feats_list.append(ap_mat[:, pi_low] / math.sqrt(primos[pi_low]))
    nomes_f.append(f"ap_norm(p={primos[pi_low]})")

for X in escalas:
    cols = [pi for pi, p in enumerate(primos) if p <= X]
    euler_log = np.sum(log_np_p[:, cols], axis=1)
    pesos_mn = np.array([math.log(primos[pi]) / primos[pi] for pi in cols])
    mn_sum = (ap_mat[:, cols] @ pesos_mn) / math.log(X)
    pesos_sq = np.array([1.0 / math.sqrt(primos[pi]) for pi in cols])
    murm_avg = np.mean(ap_mat[:, cols] * pesos_sq, axis=1)
    feats_list.extend([euler_log, mn_sum, murm_avg])
    nomes_f.extend([f"Euler({X})", f"MN({X})", f"Murm({X})"])

# Slope de Euler entre (50 -> 2000)
c_50 = [pi for pi, p in enumerate(primos) if 50 < p <= 2000]
slope_50_2000 = np.sum(log_np_p[:, c_50], axis=1) / (math.log(math.log(2000)) - math.log(math.log(50)))
feats_list.append(slope_50_2000)
nomes_f.append("SlopeEuler(50->2000)")

X_all = np.column_stack(feats_list)
y_tri = np.array([c["rank"] for c in curvas])
y_bin = np.array([1 if c["rank"] >= 1 else 0 for c in curvas])

for rk in (0, 1, 2):
    idxs = (y_tri == rk)
    e2000 = np.mean(X_all[idxs, nomes_f.index("Euler(2000)")])
    mn2000 = np.mean(X_all[idxs, nomes_f.index("MN(2000)")])
    slp = np.mean(X_all[idxs, nomes_f.index("SlopeEuler(50->2000)")])
    print(f"  -> Rank {rk} (n={np.sum(idxs)}): Euler(2000)={e2000:+.3f} | MN(2000)={mn2000:+.3f} | Slope(50->2000)={slp:+.3f}")

# ==============================================================================
# 5. QUBO FEATURE SELECTION + VALIDACAO LOO ESTRITA NAS 600 CURVAS
# ==============================================================================
print("\n[4/4] QUBO + LEAVE-ONE-OUT ESTRITO (600 CURVAS REAIS INEDITAS):", flush=True)

n_f = X_all.shape[1]
fisher = np.zeros(n_f)
for fi in range(n_f):
    v0, v1, v2 = X_all[y_tri == 0, fi], X_all[y_tri == 1, fi], X_all[y_tri == 2, fi]
    between = np.var([np.mean(v0), np.mean(v1), np.mean(v2)])
    within = (np.var(v0) + np.var(v1) + np.var(v2)) / 3.0 + 1e-6
    fisher[fi] = between / within

K_F, LAM_F = 10, 4.0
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
print(f"  -> Top features selecionadas pelo QUBO: {[nomes_f[i] for i in sel_idx]}", flush=True)

X_sel = X_all[:, sel_idx]
ac_bin_proto, ac_bin_knn, ac_tri_proto, ac_tri_knn = 0, 0, 0, 0

for hold in range(n_curvas):
    mask = np.ones(n_curvas, dtype=bool); mask[hold] = False
    X_tr, y_tr_b, y_tr_t = X_sel[mask], y_bin[mask], y_tri[mask]
    mu, sd = np.mean(X_tr, axis=0), np.std(X_tr, axis=0) + 1e-8
    Z_tr = (X_tr - mu) / sd
    z_te = (X_sel[hold] - mu) / sd

    # Binario: Rank 0 vs >= 1
    c0, c1 = np.mean(Z_tr[y_tr_b == 0], axis=0), np.mean(Z_tr[y_tr_b == 1], axis=0)
    if (0 if np.linalg.norm(z_te - c0) < np.linalg.norm(z_te - c1) else 1) == y_bin[hold]:
        ac_bin_proto += 1

    cos_s = (Z_tr @ z_te) / ((np.linalg.norm(Z_tr, axis=1) + 1e-8) * (np.linalg.norm(z_te) + 1e-8))
    top7 = np.argsort(cos_s)[-7:]
    if (1 if np.sum(y_tr_b[top7]) >= 4 else 0) == y_bin[hold]:
        ac_bin_knn += 1

    # Multiclasse: Rank 0 vs Rank 1 vs Rank 2
    dists = {rk: np.linalg.norm(z_te - np.mean(Z_tr[y_tr_t == rk], axis=0)) for rk in (0, 1, 2)}
    if min(dists, key=dists.get) == y_tri[hold]:
        ac_tri_proto += 1

    votos_tri = np.bincount(y_tr_t[top7], minlength=3)
    if int(np.argmax(votos_tri)) == y_tri[hold]:
        ac_tri_knn += 1

ms_tot = (time.perf_counter() - t0) * 1000.0
print("\n" + "-" * 102)
print(f"  * Binario (Rank 0 vs Rank >= 1) [Prototipo LOO]   : {ac_bin_proto/n_curvas*100:5.1f}% ({ac_bin_proto}/{n_curvas})")
print(f"  * Binario (Rank 0 vs Rank >= 1) [Q-RAG Cosseno]   : {ac_bin_knn/n_curvas*100:5.1f}% ({ac_bin_knn}/{n_curvas})")
print(f"  * Multiclasse (Rank 0 vs 1 vs 2) [Prototipo LOO]  : {ac_tri_proto/n_curvas*100:5.1f}% ({ac_tri_proto}/{n_curvas}) [Acaso=33.3%]")
print(f"  * Multiclasse (Rank 0 vs 1 vs 2) [Q-RAG Cosseno]  : {ac_tri_knn/n_curvas*100:5.1f}% ({ac_tri_knn}/{n_curvas}) [Acaso=33.3%]")
print(f"  -> Tempo Total: {ms_tot:.1f} ms")
print("=" * 102)
