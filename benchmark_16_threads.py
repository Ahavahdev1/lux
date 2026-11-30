# -*- coding: utf-8 -*-
import os, random, re, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from mea import QuantumFractalMemory1M

def ram_mb():
    out = subprocess.check_output(["tasklist", "/FI", f"PID eq {os.getpid()}", "/FO", "CSV", "/NH"], text=True, stderr=subprocess.DEVNULL).strip()
    return int(re.sub(r"\D", "", out.split('","')[-1])) / 1024.0

def pct(arr, p):
    return arr[min(len(arr)-1, int(len(arr)*p))] if arr else 0.0

random.seed(42)
setores = ["rh", "suprimentos", "juridico", "seguranca", "financeiro", "ti", "logistica", "fiscal"]
subs = ["contrato", "fornecedor", "prazo", "valor", "acesso", "regra", "norma", "multa", "auditoria", "lote", "credito", "taxa", "beneficio", "equipamento"]
comps = ["mensal", "anual", "operacional", "interno", "externo", "corporativo", "tecnico", "integral", "padrao", "vigente"]

docs_reais = [
    ("pol_vale_refeicao", "O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.", "rh"),
    ("pol_home_office", "O regime de home office exige no mínimo 6 meses de empresa e aprovação prévia do gestor direto.", "rh"),
    ("contrato_fornecedor_A", "O fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.", "suprimentos"),
    ("clausula_rescisao_beta", "A rescisão do contrato Beta exige aviso prévio exato de 30 dias, sob pena de multa equivalente a 1 fatura mensal.", "juridico"),
    ("norma_fabrica_01", "O acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo (capacete, óculos e bota com biqueira de aço). Visitantes são proibidos.", "seguranca"),
]

queries_mix = [
    "Visitantes podem entrar no setor de caldeiraria?",
    "Quem faz estágio ganha vale-alimentação?",
    "Quanto tempo antes preciso avisar para cancelar o acordo Beta?",
    "Qual o valor máximo por item que a Alpha pode cobrar?",
    "Posso trabalhar de casa no meu primeiro mês de contrato?",
    "Qual a temperatura média em Marte?",
    "Qual a cor do crachá exigida para diretores?",
    "Qual a regra do contrato vigente sobre auditoria tecnica codigo_000500?",
    "Qual o prazo e valor da multa operacional codigo_000850?",
    "Qual o acesso e norma de equipamento mensal codigo_000123?",
]

print(f"Núcleos lógicos da CPU detectados: {os.cpu_count()}")
print("Indexando 1.000.000 de documentos em RAM...")
qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
qrag.remember_batch(docs_reais, auto_save=False)

total = len(docs_reais)
t_i = time.perf_counter()
while total < 1_000_000:
    n = min(25_000, 1_000_000 - total)
    lote = [(f"reg_{total+k:06d}", f"Diretriz {random.choice(comps)} do setor {setores[(total+k)%8]} sobre {random.sample(subs,2)[0]} e {random.sample(subs,2)[1]} registro codigo_{total+k:06d}.", setores[(total+k)%8]) for k in range(n)]
    qrag.remember_batch(lote, auto_save=False)
    total += n
    if total % 250_000 == 0:
        print(f"  ... {total:>9,} docs | RAM: {ram_mb():>7.1f} MB | {time.perf_counter()-t_i:.1f}s")

print(f"\nBase 1M pronta em {time.perf_counter()-t_i:.2f}s | RAM: {ram_mb():.1f} MB")

# Warm-up do Numba nogil + buffers
for q in queries_mix:
    _ = qrag.recall(q, top_k=3)

# --- TESTE A: 1 THREAD (800 queries sequenciais) ---
N_1T = 800
lat_1t = []
t0_1t = time.perf_counter()
for i in range(N_1T):
    q = queries_mix[i % len(queries_mix)]
    ts = time.perf_counter()
    _ = qrag.recall(q, top_k=3)
    lat_1t.append((time.perf_counter() - ts) * 1000.0)
wall_1t = time.perf_counter() - t0_1t
qps_1t = N_1T / wall_1t
lat_1t.sort()

# --- TESTE B: 16 THREADS SIMULTÂNEAS (16 x 100 = 1.600 queries) ---
N_THREADS = 16
POR_THREAD = 100
def worker(tid):
    tempos = []
    for i in range(POR_THREAD):
        q = queries_mix[(tid + i) % len(queries_mix)]
        ts = time.perf_counter()
        _ = qrag.recall(q, top_k=3)
        tempos.append((time.perf_counter() - ts) * 1000.0)
    return tempos

t0_16t = time.perf_counter()
with ThreadPoolExecutor(max_workers=N_THREADS) as ex:
    listas = list(ex.map(worker, range(N_THREADS)))
wall_16t = time.perf_counter() - t0_16t

lat_16t = sorted([x for sub in listas for x in sub])
qps_16t = (N_THREADS * POR_THREAD) / wall_16t

print("\n" + "=" * 92)
print("RESULTADO 1 THREAD vs 16 THREADS EM 1.000.000 DE DOCUMENTOS (RAM: {:.1f} MB)".format(ram_mb()))
print("=" * 92)
print(f"  1 Thread  ({N_1T} queries)   -> QPS: {qps_1t:>8.1f} q/s | p50: {pct(lat_1t,0.50):6.2f} ms | p95: {pct(lat_1t,0.95):6.2f} ms | p99: {pct(lat_1t,0.99):6.2f} ms")
print(f" 16 Threads ({N_THREADS*POR_THREAD} queries) -> QPS: {qps_16t:>8.1f} q/s | p50: {pct(lat_16t,0.50):6.2f} ms | p95: {pct(lat_16t,0.95):6.2f} ms | p99: {pct(lat_16t,0.99):6.2f} ms")
print(f"  Speedup Concorrente (16t/1t) : {qps_16t / qps_1t:.2f}x")
print("=" * 92)