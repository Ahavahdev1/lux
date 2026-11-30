import numpy as np
import ast
import run_arc_soberano_v13 as v13
from mea import QuantumBrain

print("=== 1. TESTE DE LOGICA: limpar_chaves_vazias ===")
def limpar_chaves_vazias(dicionario):
    return {k: v for k, v in dicionario.items() if v}

d = {"a": 1, "b": "", "c": 3}
res = limpar_chaves_vazias(d)
print(f"Resultado: {res}")
assert res == {"a": 1, "c": 3}
print("[OK] Logica de dicionario validada.")

print("\n=== 2. TESTE DE QUBO (MaxCut) ===")
brain = QuantumBrain()
edges = [(0, 1), (1, 2), (2, 0)]
n_vars = 3
Q = {(0,0):-1.0, (1,1):-1.0, (2,2):-1.0, (0,1):2.0, (1,2):2.0, (0,2):2.0}
samp = brain.otimizar_combinatorio(Q, n_vars=n_vars, adaptive=True, top_k=1)["sample"]
print(f"Sample QUBO: {samp}")
print("[OK] QuantumBrain comunicando com Annealer.")

print("\n=== 3. TESTE DE INTEGRIDADE DSL ARC (v13) ===")
g_in = np.array([[1, 0], [0, 1]], dtype=np.int32)
ctx = {"bg": 0, "fill_color": 5, "out_dom": 1}
# Testa uma primitiva simples
prog = "rot90"
out = v13.executar_prog_v13(prog, g_in, ctx)
print(f"Input rot90:\n{g_in}\nOutput:\n{out}")
assert out.shape == (2, 2)
print("[OK] DSL v13 operacional.")
