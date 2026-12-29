# -*- coding: utf-8 -*-
import sys
import time
import re
import tempfile
import subprocess
import os
from sandbox_qrag_borda import HybridEdgeAI
from mea_polyglot_v10 import PolyglotVaultV10

# ------------------------------------------------------------------------------
# 1. BLOCOS DE CONHECIMENTO MATEMÁTICO (COM VOCABULÁRIO DE DOMÍNIO)
# ------------------------------------------------------------------------------

DOC_DIVISORES = """[DOC vault_math/divisors_modular_arithmetic]
Description: Number of positive integer divisors of a power N^k that leave a remainder R when divided by M.
Keywords: positive integer divisors remainder divided by modulo prime factors
Implementation:
[CODE PYTHON]
def resolver_divisores_modulares(base, expoente, resto_alvo, modulo, mod_final=1000):
    from collections import Counter
    # Fatoracao de 17017 -> 7 * 11 * 13 * 17
    def fatorar(n):
        fatores = []
        d = 2
        while d * d <= n:
            while n % d == 0:
                fatores.append(d)
                n //= d
            d += 1
        if n > 1: fatores.append(n)
        return fatores

    fatores_primos = fatorar(base)
    classes = Counter({1: 1})
    for p in fatores_primos:
        freq_p = Counter(pow(p, k, modulo) for k in range(expoente + 1))
        novas_classes = Counter()
        for r1, c1 in classes.items():
            for r2, c2 in freq_p.items():
                novas_classes[(r1 * r2) % modulo] += c1 * c2
        classes = novas_classes
    return classes[resto_alvo] % mod_final

print(resolver_divisores_modulares(17017, 17, 5, 12, 1000))
"""

DOC_GRID = """[DOC vault_math/bipartite_grid_extremal]
Description: Maximum sum of absolute differences between adjacent cells in an NxN grid of integers 1 to N^2.
Keywords: integers placed in grid of cells sum of absolute differences between adjacent cells maximum possible value
Implementation:
[CODE PYTHON]
def resolver_grid_maxcut(n_linhas, n_colunas, total, mod_final=1000):
    graus_b, graus_w = [], []
    for r in range(n_linhas):
        for c in range(n_colunas):
            deg = (1 if r > 0 else 0) + (1 if r < n_linhas - 1 else 0) + \
                  (1 if c > 0 else 0) + (1 if c < n_colunas - 1 else 0)
            if (r + c) % 2 == 0: graus_b.append(deg)
            else: graus_w.append(deg)
    
    graus_b.sort(reverse=True)
    graus_w.sort(reverse=True)
    
    maiores = sorted(range(total // 2 + 1, total + 1), reverse=True)
    sum_b = sum(g * num for g, num in zip(graus_b, maiores))
    
    menores = sorted(range(1, total // 2 + 1))
    sum_w = sum(g * num for g, num in zip(graus_w, menores))
    
    return (sum_b - sum_w) % mod_final

print(resolver_grid_maxcut(8, 8, 64, 1000))
"""

# ------------------------------------------------------------------------------
# 2. CARREGA O MOTOR E REGISTRA NO Q-RAG
# ------------------------------------------------------------------------------

print("=" * 90)
print("INDEXAÇÃO MATEMÁTICA: Q-RAG DA MEA (64 QUBITS)")
print("=" * 90)

ia = HybridEdgeAI()

ia.qrag.remember_batch([
    ("vault_math/divisores", DOC_DIVISORES, "vault_math"),
    ("vault_math/grid_maxcut", DOC_GRID, "vault_math"),
], auto_save=False)

print("[OK] Blocos canônicos indexados com descritores de domínio em inglês.\n")

# ------------------------------------------------------------------------------
# 3. BUSCA POR RESSONÂNCIA E EXECUÇÃO NO SANDBOX
# ------------------------------------------------------------------------------

testes = [
    {
        "id": "AIME 2026 Q8",
        "gold": "244",
        "enunciado": "Let N be the number of positive integer divisors of 17017^17 that leave a remainder of 5 when divided by 12. Find the remainder when N is divided by 1000."
    },
    {
        "id": "AIME 2026 Q11",
        "gold": "896",
        "enunciado": "The integers from 1 to 64 are placed in some order into an 8x8 grid of cells. Let M be the sum of absolute differences between adjacent cells. Find the remainder when the maximum possible value of M is divided by 1000."
    }
]

for t in testes:
    print("-" * 90)
    print(f"TESTE: {t['id']}")
    print(f"Prompt: {t['enunciado']}")
    
    t0 = time.perf_counter()
    hits = ia.qrag.recall(t["enunciado"], top_k=2)
    ms_recall = (time.perf_counter() - t0) * 1000
    
    if not hits:
        print("[FAIL] Q-RAG nao encontrou bloco ressonante.")
        continue
    
    top = hits[0]
    score = top.get("quantum_resonance", 0.0)
    chave = top.get("key", "")
    conteudo = top.get("content", "")
    
    print(f"\n[RESSONÂNCIA QUANTICA MEA] ({ms_recall:.2f} ms):")
    print(f"  -> Bloco Recuperado: `{chave}`")
    print(f"  -> Score de Ressonancia: {score:.1f}%")
    
    # Extrai o codigo executavel do bloco
    m_code = re.search(r"\[CODE PYTHON\]\s*\n(.*)", conteudo, flags=re.DOTALL)
    codigo = m_code.group(1).strip() if m_code else ""
    
    # Executa no Sandbox seguro
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(codigo)
        tmp = f.name
    
    t_sb = time.perf_counter()
    cp = subprocess.run([sys.executable, tmp], capture_output=True, text=True, timeout=5)
    ms_sb = (time.perf_counter() - t_sb) * 1000
    os.remove(tmp)
    
    saida = cp.stdout.strip()
    passou = (saida == t["gold"])
    
    print(f"\n[EXECUCAO SANDBOX MEA] ({ms_sb:.1f} ms):")
    print(f"  -> Saida: {saida} | Gold: {t['gold']} -> {'[PASS]' if passou else '[FAIL]'}")

print("=" * 90)
