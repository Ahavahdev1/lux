# -*- coding: utf-8 -*-
"""
MEA-BSD AUDITORIA DE ERROS + INTEGRACAO FRACTAL (1 e 2 UNIDOS) — 100% ZERO-LLM
1. Audita as curvas rebeldes (erros LOO) da BSD (Condutor vs Sha)
2. Inspeciona mea/fractal.py e extrai Dimensao de Higuchi, Expoente de Hurst e FFT das Murmuracoes
3. Testa via QUBO + LOO se invariantes fractais superam os 77.2% na predicao cega de Rank
"""

import math
import time
import inspect
import importlib
import numpy as np
import run_arc_soberano_v9 as v9

print("=" * 102)
print("INICIANDO AUDITORIA BSD + ANALISE FRACTAL DAS MURMURACOES (TESTES 1 E 2)")
print("=" * 102, flush=True)

t0 = time.perf_counter()
QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

# ==============================================================================
# INSPECAO DO MODULO PROPRIO: mea/fractal.py
# ==============================================================================
print("\n[INSPECAO] Mapeando o modulo proprio mea/fractal.py...")
try:
    mod_fractal = importlib.import_module("mea.fractal")
    membros = [nm for nm, obj in inspect.getmembers(mod_fractal) if not nm.startswith("_") and (inspect.isfunction(obj) or inspect.isclass(obj))]
    print(f"  -> mea.fractal carregado com sucesso! Componentes expostos: {membros}")
    if mod_fractal.__doc__:
        doc_resumo = mod_fractal.__doc__.strip().splitlines()[0]
        print(f"  -> Descricao do modulo: {doc_resumo}")
except Exception as ex:
    print(f"  -> Aviso ao importar mea.fractal: {ex}")

# ==============================================================================
# DADOS DAS 92 CURVAS ELIPTICAS (n <= 150) & PRIMOS CM (p <= 2500)
# ==============================================================================
def is_squarefree(n):
    if n < 1: return False
    for i in range(2, int(n**0.5) + 1):
        if n % (i * i) == 0: return False
    return True

sols_oA, sols_oB, sols_eA, sols_eB = {}, {}, {}, {}
for x in range(-10, 11):
    for y in range(-13, 14):
        for z in range(-5, 6):
            voA, voB = 2*x*x + y*y + 8*z*z, 2*x*x + y*y + 32*z*z
            veA, veB = 4*x*x + y*y + 8*z*z, 4*x*x + y*y + 32*z*z
            if voA <= 150: sols_oA[voA] = sols_oA.get(voA, 0) + 1
            if voB <= 150: sols_oB[voB] = sols_oB.get(voB, 0) + 1
            if veA <= 150: sols_eA[veA] = sols_eA.get(veA, 0) + 1
            if veB <= 150: sols_eB[veB] = sols_eB.get(veB, 0) + 1

def gabarito_rank(n):
    a_n, b_n = (sols_oA.get(n, 0), sols_oB.get(n, 0)) if n % 2 == 1 else (sols_eA.get(n//2, 0), sols_eB.get(n//2, 0))
    if a_n != 2 * b_n: return 0
    return 1 if (n % 8) in (5, 6, 7) else 2

curvas = []
for n in range(1, 151):
    if is_squarefree(n):
        cond = (32 * n * n) if (n % 2 == 1) else (16 * n * n)
        curvas.append({"n": n, "rank": gabarito_rank(n), "cond": cond})
n_curvas = len(curvas)

def crivo_cm(lim):
    is_p = np.ones(lim + 1, dtype=bool); is_p[:2] = False
    for i in range(2, int(lim**0.5) + 1):
        if is_p[i]: is_p[i*i::i] = False
    return [int(p) for p in np.where(is_p)[0] if p >= 5 and p % 4 == 1]

primos_cm = crivo_cm(2500)
ap_mat = np.zeros((n_curvas, len(primos_cm)), dtype=np.float64)
log_np_p = np.zeros((n_curvas, len(primos_cm)), dtype=np.float64)

for pi, p in enumerate(primos_cm):
    xs = np.arange(p, dtype=np.int64)
    ys = np.arange(p, dtype=np.int64)
    qr = np.zeros(p, dtype=np.int64)
    np.add.at(qr, (ys * ys) % p, 1)
    x3 = (xs**3) % p
    for ci, c in enumerate(curvas):
        if (2 * c["n"]) % p == 0:
            ap, lp = 0.0, 0.0
        else:
            a_coef = -(c["n"] ** 2) % p
            rhs = (x3 + a_coef * xs) % p
            np_val = 1 + int(np.sum(qr[rhs]))
            ap = float(p + 1 - np_val)
            lp = math.log(max(1e-9, np_val / p))
        ap_mat[ci, pi] = ap
        log_np_p[ci, pi] = lp

# ==============================================================================
# TESTE 1: AUDITORIA DAS CURVAS REBELDES (OS 21 ERROS DA RODADA ANTERIOR)
# ==============================================================================
print("\n" + "=" * 102)
print("[TESTE 1] AUDITORIA DOS ERROS NA BSD (POR QUE ~21 CURVAS ENGANARAM O CLASSIFICADOR?)")
print("=" * 102)

escalas = [150, 400, 900, 1600, 2500]
feats_bsd = []
for X in escalas:
    cols = [pi for pi, p in enumerate(primos_cm) if p <= X]
    euler_log = np.sum(log_np_p[:, cols], axis=1)
    pesos_mn = np.array([math.log(primos_cm[pi]) / primos_cm[pi] for pi in cols])
    mn_sum = (ap_mat[:, cols] @ pesos_mn) / math.log(X)
    pesos_sqrt = np.array([1.0 / math.sqrt(primos_cm[pi]) for pi in cols])
    murm_avg = np.mean(ap_mat[:, cols] * pesos_sqrt, axis=1)
    feats_bsd.extend([euler_log, mn_sum, murm_avg])

X_bsd = np.column_stack(feats_bsd)
y_bin = np.array([1 if c["rank"] >= 1 else 0 for c in curvas])
y_tri = np.array([c["rank"] for c in curvas])

# Usa as mesmas 6 features selecionadas antes para reproduzir os erros e audita-los
sel_prev = [0, 5, 10, 11, 13, 14] # Euler(150), Murm(400), MN(1600), Murm(1600), MN(2500), Murm(2500)
X_base = X_bsd[:, sel_prev]

erros_lista = []
acertos_lista = []

for hold in range(n_curvas):
    mask = np.ones(n_curvas, dtype=bool); mask[hold] = False
    X_tr, y_tr = X_base[mask], y_bin[mask]
    mu, sd = np.mean(X_tr, axis=0), np.std(X_tr, axis=0) + 1e-8
    Z_tr = (X_tr - mu) / sd
    z_te = (X_base[hold] - mu) / sd

    cos_sims = (Z_tr @ z_te) / ((np.linalg.norm(Z_tr, axis=1) + 1e-8) * (np.linalg.norm(z_te) + 1e-8))
    top5 = np.argsort(cos_sims)[-5:]
    pred = 1 if np.sum(y_tr[top5]) >= 3 else 0
    if pred != y_bin[hold]:
        erros_lista.append((curvas[hold], pred, X_bsd[hold, -3], X_bsd[hold, -2]))
    else:
        acertos_lista.append(curvas[hold])

print(f"Total Acertos: {len(acertos_lista)}/92 ({len(acertos_lista)/92*100:.1f}%) | Total Erros Auditados: {len(erros_lista)}/92\n")

# Compara Condutor Medio dos Erros vs Acertos
cond_erros = np.mean([e[0]["cond"] for e in erros_lista])
cond_acertos = np.mean([a["cond"] for a in acertos_lista])
n_erros = np.mean([e[0]["n"] for e in erros_lista])
n_acertos = np.mean([a["n"] for a in acertos_lista])

print(f"  * Diagnostico de Condutor: Media n nos ACERTOS = {n_acertos:5.1f} (Condutor={cond_acertos:8.0f})")
print(f"                             Media n nos ERROS   = {n_erros:5.1f} (Condutor={cond_erros:8.0f})")

print("\n  --- LISTA DAS CURVAS REBELDES (Falsos Positivos e Falsos Negativos) ---")
print(f"  {'CURVA':<12} | {'CONDUTOR N_E':<13} | {'RANK REAL':<10} | {'PREVISAO':<10} | {'LOG-EULER(2500)':<16} | {'SUSPEITA MATEMATICA'}")
print("  " + "-" * 92)
for c_obj, pred, le2500, mn2500 in erros_lista[:15]:
    tipo_err = "Falso Rank>=1" if c_obj["rank"] == 0 else "Rank>=1 Oculto"
    if c_obj["rank"] == 0 and le2500 > 0.2:
        suspeita = "Falso Rank (Possivel Grupo Sha > 1 ou Condutor Alto)"
    elif c_obj["cond"] > 200000:
        suspeita = "Condutor Gigante (p=2500 ainda muito curto!)"
    else:
        suspeita = "Oscilacao de Murmuracao na fronteira"
    print(f"  E({c_obj['n']:<3})      | {c_obj['cond']:<13,} | {c_obj['rank']:<10} | {tipo_err:<10} | {le2500:+10.3f}      | {suspeita}")

# ==============================================================================
# TESTE 2: GEOMETRIA FRACTAL DAS MURMURACOES (HIGUCHI, HURST, FFT)
# ==============================================================================
print("\n" + "=" * 102)
print("[TESTE 2] EXTRAINDO INVARIANTES FRACTAIS DOS TRACOS DE FROBENIUS (HIGUCHI, HURST, FFT)")
print("=" * 102, flush=True)

def higuchi_fd(x, kmax=10):
    N = len(x)
    L = []
    x_k = []
    for k in range(1, kmax + 1):
        Lk = []
        for m in range(k):
            idxs = np.arange(m, N, k)
            if len(idxs) < 2: continue
            vals = x[idxs]
            norm_f = (N - 1.0) / (((len(idxs) - 1) * k) * k)
            Lmk = np.sum(np.abs(np.diff(vals))) * norm_f
            if Lmk > 1e-12: Lk.append(Lmk)
        if Lk:
            L.append(math.log(np.mean(Lk)))
            x_k.append(math.log(1.0 / k))
    if len(L) < 2: return 1.5
    slope, _ = np.polyfit(x_k, L, 1)
    return float(slope)

def hurst_rs(increments):
    scales = [10, 20, 45, 90, len(increments)]
    rs_vals, log_s = [], []
    for s in scales:
        n_chunks = len(increments) // s
        if n_chunks < 1: continue
        rs_chunk = []
        for c in range(n_chunks):
            sub = increments[c*s : (c+1)*s]
            mean_s = np.mean(sub)
            cum = np.cumsum(sub - mean_s)
            R = np.max(cum) - np.min(cum)
            S = np.std(sub)
            if S > 1e-9 and R > 1e-9:
                rs_chunk.append(R / S)
        if rs_chunk:
            rs_vals.append(math.log(np.mean(rs_chunk)))
            log_s.append(math.log(s))
    if len(rs_vals) < 2: return 0.5
    H, _ = np.polyfit(log_s, rs_vals, 1)
    return float(H)

def spectral_entropy(sig):
    s_c = sig - np.mean(sig)
    ps = np.abs(np.fft.rfft(s_c)) ** 2
    ps_norm = ps / (np.sum(ps) + 1e-12)
    return float(-np.sum(ps_norm * np.log2(ps_norm + 1e-12)))

pesos_s = np.array([1.0 / math.sqrt(p) for p in primos_cm])
fractal_feats = np.zeros((n_curvas, 4), dtype=np.float64)

for ci in range(n_curvas):
    inc_w = ap_mat[ci] * pesos_s             # Incrementos normalizados a_p / sqrt(p)
    walk_w = np.cumsum(inc_w)                # Caminhada acumulada (serie temporal fractal)
    walk_euler = np.cumsum(log_np_p[ci])     # Trajetoria acumulada do Produto de Euler

    df_h = higuchi_fd(walk_w, kmax=10)       # Dimensao Fractal de Higuchi
    h_exp = hurst_rs(inc_w)                  # Expoente de Hurst (memoria de longo prazo)
    ent_fft = spectral_entropy(inc_w)        # Entropia Espectral das Murmuracoes
    # Cruzamentos de zero da caminhada acumulada (volatilidade topologica)
    z_cross = float(np.sum(np.diff(np.signbit(walk_w + 1e-9)))) / len(walk_w)

    fractal_feats[ci] = [df_h, h_exp, ent_fft, z_cross]

print("  [ASSINATURA FRACTAL MEDIA POR RANK ALGEBRICO]:")
for rk in (0, 1, 2):
    idxs = [i for i, c in enumerate(curvas) if c["rank"] == rk]
    m_df = np.mean(fractal_feats[idxs, 0])
    m_hu = np.mean(fractal_feats[idxs, 1])
    m_en = np.mean(fractal_feats[idxs, 2])
    m_zc = np.mean(fractal_feats[idxs, 3])
    print(f"    Rank {rk}: Higuchi_Df={m_df:.3f} | Hurst_H={m_hu:.3f} | Entropia_FFT={m_en:.3f} | ZeroCross={m_zc:.3f}")

# ==============================================================================
# TESTE COMBINADO: BSD + FRACTAIS NO QUBO + LEAVE-ONE-OUT ESTRITO
# ==============================================================================
print("\n[3/3] QUBO + LOO TESTANDO SE A GEOMETRIA FRACTAL QUEBRA O TETO DE 77.2%:")

X_combinado = np.hstack([X_bsd, fractal_feats])
nomes_comb = []
for X in escalas: nomes_comb.extend([f"Euler({X})", f"MN({X})", f"Murm({X})"])
nomes_comb.extend(["FRACTAL_Higuchi", "FRACTAL_Hurst", "FRACTAL_EntropiaFFT", "FRACTAL_ZeroCross"])

n_fc = X_combinado.shape[1]
fisher_c = np.zeros(n_fc)
for fi in range(n_fc):
    v0, v1 = X_combinado[y_bin == 0, fi], X_combinado[y_bin == 1, fi]
    fisher_c[fi] = abs(np.mean(v0) - np.mean(v1)) / (np.std(v0) + np.std(v1) + 1e-6)

K_C, LAM_C = 8, 4.0
Q_c = {}
for i in range(n_fc):
    Q_c[(i, i)] = float(LAM_C * (1.0 - 2.0 * K_C) - fisher_c[i] * 8.0)
    for j in range(i + 1, n_fc):
        corr = abs(float(np.corrcoef(X_combinado[:, i], X_combinado[:, j])[0, 1]))
        if math.isnan(corr): corr = 0.0
        Q_c[(i, j)] = float(2.0 * LAM_C + corr * 1.5)

res_qc = brain.otimizar_combinatorio(Q_c, n_vars=n_fc, adaptive=True, top_k=3)
amp_c = res_qc["sample"]
sel_c = [i for i in range(n_fc) if (amp_c.get(i, 0) if isinstance(amp_c, dict) else amp_c[i]) == 1]

print(f"  -> Atributos escolhidos pelo QUBO: {[nomes_comb[i] for i in sel_c]}")

X_final = X_combinado[:, sel_c]
acertos_bin_novo, acertos_tri_novo = 0, 0

for hold in range(n_curvas):
    mask = np.ones(n_curvas, dtype=bool); mask[hold] = False
    X_tr, y_tr_b, y_tr_t = X_final[mask], y_bin[mask], y_tri[mask]
    mu, sd = np.mean(X_tr, axis=0), np.std(X_tr, axis=0) + 1e-8
    Z_tr = (X_tr - mu) / sd
    z_te = (X_final[hold] - mu) / sd

    cos_s = (Z_tr @ z_te) / ((np.linalg.norm(Z_tr, axis=1) + 1e-8) * (np.linalg.norm(z_te) + 1e-8))
    top5 = np.argsort(cos_s)[-5:]
    if (1 if np.sum(y_tr_b[top5]) >= 3 else 0) == y_bin[hold]: acertos_bin_novo += 1

    dists_t = {rk: np.linalg.norm(z_te - np.mean(Z_tr[y_tr_t == rk], axis=0)) for rk in (0, 1, 2)}
    if min(dists_t, key=dists_t.get) == y_tri[hold]: acertos_tri_novo += 1

ms_tot = (time.perf_counter() - t0) * 1000.0
print(f"\n  * Comparativo Binario (Rank 0 vs >= 1): Antes = 77.2% | Com Fractais = {acertos_bin_novo/n_curvas*100:5.1f}% ({acertos_bin_novo}/{n_curvas})")
print(f"  * Comparativo Multiclasse (Rank 0/1/2): Antes = 75.0% | Com Fractais = {acertos_tri_novo/n_curvas*100:5.1f}% ({acertos_tri_novo}/{n_curvas})")
print(f"  -> Tempo total: {ms_tot:.1f} ms")
print("=" * 102)
