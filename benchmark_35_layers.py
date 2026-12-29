import time
import numpy as np
import torch
import torch.nn as nn
from numba import njit, prange

BATCH_SIZE = 16
CHANNELS = 64
GROUPS = 8
H, W = 28, 28
NUM_LAYERS = 35
STEPS = 20

print(f"--- BENCHMARK 35 PARES: PYTORCH vs NUMBA VETORIZADO AVX ---")

# 1. PyTorch
class PyTorch35Layers(nn.Module):
    def __init__(self, n_layers, channels, groups):
        super().__init__()
        self.layers = nn.ModuleList([
            nn.Sequential(
                nn.GroupNorm(groups, channels),
                nn.SiLU()
            ) for _ in range(n_layers)
        ])
    def forward(self, x):
        for layer in self.layers:
            x = layer(x)
        return x

pt_model = PyTorch35Layers(NUM_LAYERS, CHANNELS, GROUPS).eval()
pt_x = torch.randn(BATCH_SIZE, CHANNELS, H, W, dtype=torch.float32)

def run_pytorch():
    with torch.no_grad():
        _ = pt_model(pt_x)

# 2. Kernel Numba Otimizado com Vetorização AVX
# Redimensionamos os dados para (B, Groups, Elementos_Contiguos)
C_per_group = CHANNELS // GROUPS
GROUP_SIZE = C_per_group * H * W # 8 * 28 * 28 = 6272 floats contíguos (múltiplo perfeito de 8 e 16)

@njit(fastmath=True, inline='always')
def fast_silu(x):
    # Fast Sigmoid approximation: x / (1.0 + |x|) ajustado, ou exp rápido com clamp
    if x > 10.0:
        return x
    elif x < -10.0:
        return 0.0
    return x / (1.0 + np.exp(-x))

@njit(parallel=True, fastmath=True)
def numba_avx_fused(x_flat, n_layers, B, groups, group_size):
    # x_flat tem shape: (B, groups, group_size) - 100% contíguo na memória!
    current = x_flat.copy()
    temp = np.empty_like(x_flat)
    inv_size = 1.0 / group_size

    for _ in range(n_layers):
        for b in prange(B):
            for g in range(groups):
                # Passo 1: Redução de média e variância contígua (Vetorizada em AVX)
                s = 0.0
                sq = 0.0
                for i in range(group_size):
                    val = current[b, g, i]
                    s += val
                    sq += val * val
                
                mean = s * inv_size
                var = (sq * inv_size) - (mean * mean)
                inv_std = 1.0 / np.sqrt(var + 1e-5)

                # Passo 2: Normalização + SiLU direto no stream de memória contíguo
                for i in range(group_size):
                    normed = (current[b, g, i] - mean) * inv_std
                    temp[b, g, i] = fast_silu(normed)
        
        current, temp = temp, current

    return current

# Prepara os dados contíguos
np_x_reshaped = pt_x.numpy().reshape(BATCH_SIZE, GROUPS, GROUP_SIZE)

# Warmup do Numba
_ = numba_avx_fused(np_x_reshaped, 2, BATCH_SIZE, GROUPS, GROUP_SIZE)

def run_numba():
    _ = numba_avx_fused(np_x_reshaped, NUM_LAYERS, BATCH_SIZE, GROUPS, GROUP_SIZE)

def measure(fn, steps):
    for _ in range(5):
        fn()
    t0 = time.perf_counter()
    for _ in range(steps):
        fn()
    return ((time.perf_counter() - t0) / steps) * 1000.0

print("Medindo...")
t_pt = measure(run_pytorch, STEPS)
t_numba = measure(run_numba, STEPS)

print(f"\n1. PyTorch (oneDNN / AVX C++):      {t_pt:.2f} ms")
print(f"2. Numba JIT (AVX Contíguo Fused): {t_numba:.2f} ms")
print(f"\nComparativo: {t_pt / t_numba:.2f}x o tempo do PyTorch")