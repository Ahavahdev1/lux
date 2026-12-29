import time
import numpy as np
from numba import njit, prange

# Dimensões da simulação (uma matriz de processamento 2D/3D típica)
N = 1000
ITERATIONS = 50

# 1. Python Puro (loops padrão)
def python_step(matrix):
    rows, cols = matrix.shape
    out = np.zeros_like(matrix)
    for i in range(1, rows - 1):
        for j in range(1, cols - 1):
            # Simula um filtro/convolução e ativação não-linear (estilo SiLU/Sigmoid)
            val = (matrix[i-1, j] + matrix[i+1, j] + matrix[i, j-1] + matrix[i, j+1]) * 0.25
            out[i, j] = val / (1.0 + np.exp(-val))
    return out

# 2. NumPy (Vetorizado em C)
def numpy_step(matrix):
    val = (matrix[:-2, 1:-1] + matrix[2:, 1:-1] + matrix[1:-1, :-2] + matrix[1:-1, 2:]) * 0.25
    out = np.zeros_like(matrix)
    out[1:-1, 1:-1] = val / (1.0 + np.exp(-val))
    return out

# 3. Numba JIT (Single Thread - Compilação LLVM)
@njit(fastmath=True)
def numba_step(matrix):
    rows, cols = matrix.shape
    out = np.zeros_like(matrix)
    for i in range(1, rows - 1):
        for j in range(1, cols - 1):
            val = (matrix[i-1, j] + matrix[i+1, j] + matrix[i, j-1] + matrix[i, j+1]) * 0.25
            out[i, j] = val / (1.0 + np.exp(-val))
    return out

# 4. Numba JIT Paralelo (Usa TODOS os núcleos da CPU com prange)
@njit(parallel=True, fastmath=True)
def numba_parallel_step(matrix):
    rows, cols = matrix.shape
    out = np.zeros_like(matrix)
    for i in prange(1, rows - 1):
        for j in range(1, cols - 1):
            val = (matrix[i-1, j] + matrix[i+1, j] + matrix[i, j-1] + matrix[i, j+1]) * 0.25
            out[i, j] = val / (1.0 + np.exp(-val))
    return out

# Dados de teste
data = np.random.randn(N, N).astype(np.float32)

print(f"--- Benchmark CPU em Matriz {N}x{N} ({ITERATIONS} iterações) ---")

# Warmup do Numba (compilação JIT inicial)
_ = numba_step(data)
_ = numba_parallel_step(data)

# Teste 1: Python Puro (rodando apenas 2 iterações por ser muito lento)
t0 = time.perf_counter()
for _ in range(2):
    _ = python_step(data)
py_time = ((time.perf_counter() - t0) / 2) * 1000
print(f"1. Python Puro:            {py_time:.2f} ms por passo")

# Teste 2: NumPy
t0 = time.perf_counter()
for _ in range(ITERATIONS):
    _ = numpy_step(data)
np_time = ((time.perf_counter() - t0) / ITERATIONS) * 1000
print(f"2. NumPy Vetorizado:       {np_time:.2f} ms por passo ({py_time/np_time:.1f}x mais rápido)")

# Teste 3: Numba JIT (1 Núcleo)
t0 = time.perf_counter()
for _ in range(ITERATIONS):
    _ = numba_step(data)
numba_time = ((time.perf_counter() - t0) / ITERATIONS) * 1000
print(f"3. Numba JIT (Single Core): {numba_time:.2f} ms por passo ({py_time/numba_time:.1f}x mais rápido)")

# Teste 4: Numba JIT (Todos os Núcleos da CPU)
t0 = time.perf_counter()
for _ in range(ITERATIONS):
    _ = numba_parallel_step(data)
numba_par_time = ((time.perf_counter() - t0) / ITERATIONS) * 1000
print(f"4. Numba JIT (Multi-Core): {numba_par_time:.2f} ms por passo ({py_time/numba_par_time:.1f}x mais rápido)")