# -*- coding: utf-8 -*-
import os
import random
import re
import subprocess
import time

# 1. Mede o Cold-Start usando o __init__.py (PEP 562 Lazy Loader)
t_init_0 = time.perf_counter()
from mea import QuantumFractalMemory1M as QuantumFractalMemory, __version__
lazy_init_ms = (time.perf_counter() - t_init_0) * 1000.0

# Verifica se ha suporte Numba JIT / fractalNumba disponivel no pacote
jit_status = "Nao instalado (Python puro)"
try:
    import numba
    jit_status = f"Numba {numba.__version__} instalado"
    try:
        from mea import fractalNumba  # noqa: F401
        jit_status += " + mea.fractalNumba detectado"
    except Exception:
        jit_status += " (qrag_1m usando Numba CSR + SQLite)"
except ImportError:
    pass

def get_ram_mb() -> float:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", f"PID eq {os.getpid()}", "/FO", "CSV", "/NH"],
            text=True, stderr=subprocess.DEVNULL
        ).strip()
        ultimo = out.split('","')[-1]
        kb = int(re.sub(r"\D", "", ultimo))
        return kb / 1024.0
    except Exception:
        return 0.0

def percentil(dados_ordenados, p):
    if not dados_ordenados:
        return 0.0
    idx = min(len(dados_ordenados) - 1, int(len(dados_ordenados) * p))
    return dados_ordenados[idx]

random.seed(42)

setores = ["rh", "suprimentos", "juridico", "seguranca", "financeiro", "ti", "logistica", "fiscal"]
substantivos = ["contrato", "fornecedor", "prazo", "valor", "acesso", "regra", "norma", "multa", "auditoria", "lote", "credito", "taxa", "beneficio", "equipamento"]
complementos = ["mensal", "anual", "operacional", "interno", "externo", "corporativo", "tecnico", "integral", "padrao", "vigente"]

docs_reais = [
    ("pol_vale_refeicao", "O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.", "rh"),
    ("pol_home_office", "O regime de home office exige no mínimo 6 meses de empresa e aprovação prévia do gestor direto.", "rh"),
    ("contrato_fornecedor_A", "O fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.", "suprimentos"),
    ("clausula_rescisao_beta", "A rescisão do contrato Beta exige aviso prévio exato de 30 dias, sob pena de multa equivalente a 1 fatura mensal.", "juridico"),
    ("norma_fabrica_01", "O acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo (capacete, óculos e bota com biqueira de aço). Visitantes são proibidos.", "seguranca"),
]

queries_raras = [
    "Visitantes podem entrar no setor de caldeiraria?",
    "Quem faz estágio ganha vale-alimentação?",
    "Quanto tempo antes preciso avisar para cancelar o acordo Beta?",
    "Qual o valor máximo por item que a Alpha pode cobrar?",
    "Posso trabalhar de casa no meu primeiro mês de contrato?",
    "Qual a temperatura média em Marte?",
    "Qual a cor do crachá exigida para diretores?",
]

queries_colisao = [
    "Qual a regra do contrato vigente sobre auditoria tecnica codigo_000500?",
    "Qual o prazo e valor da multa operacional codigo_000850?",
    "Qual o acesso e norma de equipamento mensal codigo_000123?",
]

qrag = QuantumFractalMemory(memory_file=None, n_qubits=64)
qrag.remember_batch(docs_reais, auto_save=False)

# Warm-up (aquece cache/JIT na primeira chamada)
_ = qrag.recall("Visitantes podem entrar no setor de caldeiraria?", top_k=1)

degraus = [1_000, 10_000, 100_000, 1_000_000]
total_atual = len(docs_reais)
t_global = time.perf_counter()

print("=" * 94)
print(f"BENCHMARK 1M ESCALA — MEA v{__version__} (PEP 562 Lazy Init: {lazy_init_ms:.2f} ms | {jit_status})")
print("=" * 94)
print(f"RAM inicial: {get_ram_mb():.1f} MB\n")

for alvo in degraus:
    faltam = alvo - total_atual
    bloco_tam = 25_000
    t_idx_ini = time.perf_counter()

    while faltam > 0:
        n = min(bloco_tam, faltam)
        lote = []
        for k in range(n):
            idx = total_atual + k
            s1, s2 = random.sample(substantivos, 2)
            c1 = random.choice(complementos)
            setor = setores[idx % len(setores)]
            texto = f"Diretriz {c1} do setor {setor} sobre {s1} e {s2} referente ao registro codigo_{idx:06d}."
            lote.append((f"reg_{idx:06d}", texto, setor))
        qrag.remember_batch(lote, auto_save=False)
        total_atual += n
        faltam -= n
        if alvo >= 100_000 and total_atual % 100_000 == 0:
            print(f"  ... indexados {total_atual:>9,} docs | RAM: {get_ram_mb():>7.1f} MB | tempo parcial: {time.perf_counter() - t_global:.1f}s")

    t_idx = time.perf_counter() - t_idx_ini
    docs_seg = (alvo / t_idx) if t_idx > 0 else 0

    tempos_raras = []
    for _ in range(3):
        for q in queries_raras:
            t0 = time.perf_counter()
            _ = qrag.recall(q, top_k=3)
            tempos_raras.append((time.perf_counter() - t0) * 1000.0)

    tempos_colisao = []
    for q in queries_colisao:
        t0 = time.perf_counter()
        _ = qrag.recall(q, top_k=3)
        tempos_colisao.append((time.perf_counter() - t0) * 1000.0)

    todos = sorted(tempos_raras + tempos_colisao)
    raras_ord = sorted(tempos_raras)
    col_ord = sorted(tempos_colisao)
    ram_mb = get_ram_mb()

    print(f"\n[ESCALA: {total_atual:>9,} DOCS] RAM: {ram_mb:>7.1f} MB | Index lote: {t_idx:>6.2f}s")
    print(f"  Termos Raros/OOD -> p50: {percentil(raras_ord, 0.50):7.2f} ms | p95: {percentil(raras_ord, 0.95):7.2f} ms")
    print(f"  Alta Colisao     -> p50: {percentil(col_ord, 0.50):7.2f} ms | Max: {max(col_ord):7.2f} ms")
    print(f"  Geral (Mix)      -> p50: {percentil(todos, 0.50):7.2f} ms | p95: {percentil(todos, 0.95):7.2f} ms | p99: {percentil(todos, 0.99):7.2f} ms")
    print("-" * 94)

print("\nBenchmark concluido!")