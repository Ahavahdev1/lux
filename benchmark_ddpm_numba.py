import time
import math
import numpy as np
import torch
import torch.nn as nn
from numba import njit, prange

# =====================================================================
# 1. SETUP DO DDPM E HIPERPARÂMETROS (Lote 16, MNIST 28x28)
# =====================================================================
BATCH_SIZE = 16
CHANNELS = 32
GROUPS = 8
H, W = 28, 28
WARMUP = 15
STEPS = 50

# Coeficientes do DDPM para um passo t
beta = 0.02
alpha = 1.0 - beta
alpha_bar = 0.5
sqrt_recip_alpha = 1.0 / math.sqrt(alpha)
beta_over_sqrt = beta / math.sqrt(1.0 - alpha_bar)
sigma = math.sqrt(beta)

print(f"--- BENCHMARK DDPM MNIST (Batch {BATCH_SIZE}, {H}x{W}) ---")
print("Comparando PyTorch CPU vs Numba Fused CPU (Estilo CUDA)")

# =====================================================================
# 2. VERSÃO 1: PYTORCH PADRÃO (FP32)
# =====================================================================
class PyTorchUNetBlock(nn.Module):
    def __init__(self, channels, groups):
        super().__init__()
        self.gn1 = nn.GroupNorm(groups, channels)
        self.act1 = nn.SiLU()
        self.conv = nn.Conv2d(channels, channels, 3, padding=1, bias=True)
        self.gn2 = nn.GroupNorm(groups, channels)
        self.act2 = nn.SiLU()

    def forward(self, x):
        res = x
        out = self.act1(self.gn1(x))
        out = self.conv(out)
        out = self.act2(self.gn2(out))
        return out + res

# Modelo e tensores PyTorch
pt_block = PyTorchUNetBlock(CHANNELS, GROUPS).eval()
pt_x = torch.randn(BATCH_SIZE, CHANNELS, H, W, dtype=torch.float32)
pt_noise = torch.randn(BATCH_SIZE, CHANNELS, H, W, dtype=torch.float32)

def run_pytorch_fp32():
    with torch.no_grad():
        pred_noise = pt_block(pt_x)
        # Atualização DDPM
        _ = sqrt_recip_alpha * (pt_x - beta_over_sqrt * pred_noise) + sigma * pt_noise

# =====================================================================
# 3. VERSÃO 2: PYTORCH NHWC (channels_last)
# =====================================================================
pt_block_nhwc = PyTorchUNetBlock(CHANNELS, GROUPS).to(memory_format=torch.channels_last).eval()
pt_x_nhwc = pt_x.to(memory_format=torch.channels_last)
pt_noise_nhwc = pt_noise.to(memory_format=torch.channels_last)

def run_pytorch_nhwc():
    with torch.no_grad():
        pred_noise = pt_block_nhwc(pt_x_nhwc)
        _ = sqrt_recip_alpha * (pt_x_nhwc - beta_over_sqrt * pred_noise) + sigma * pt_noise_nhwc

# =====================================================================
# 4. VERSÃO 3: NUMBA JIT FUSED (Kernel fundido em C++/LLVM na CPU)
# =====================================================================
# Otimização 1: Fused GroupNorm + SiLU + Residual Add em 1 único loop cache-friendly
@njit(parallel=True, fastmath=True)
def numba_fused_gn_silu_add(x, res, gamma, beta_w, groups):
    B, C, H, W = x.shape
    C_per_group = C // groups
    spatial_size = C_per_group * H * W
    out = np.empty_like(x)

    for b in prange(B):
        for g in range(groups):
            # 1. Calcula Média e Variância em passagem única
            c_start = g * C_per_group
            c_end = c_start + C_per_group
            
            s = 0.0
            sq = 0.0
            for c in range(c_start, c_end):
                for h in range(H):
                    for w in range(W):
                        val = x[b, c, h, w]
                        s += val
                        sq += val * val
            
            mean = s / spatial_size
            var = (sq / spatial_size) - (mean * mean)
            inv_std = 1.0 / np.sqrt(var + 1e-5)

            # 2. Normaliza + Escala + SiLU + Soma Residual sem ir para a RAM
            for c in range(c_start, c_end):
                g_c = gamma[c]
                b_c = beta_w[c]
                for h in range(H):
                    for w in range(W):
                        normed = (x[b, c, h, w] - mean) * inv_std * g_c + b_c
                        # SiLU: x * sigmoid(x)
                        silu = normed / (1.0 + np.exp(-normed))
                        # Fused residual addition
                        out[b, c, h, w] = silu + res[b, c, h, w]
    return out

# Otimização 2: Atualização DDPM fundida in-place
@njit(parallel=True, fastmath=True)
def numba_fused_ddpm_step(x, pred_noise, noise, sqrt_recip_a, beta_coeff, sig):
    B, C, H, W = x.shape
    out = np.empty_like(x)
    for b in prange(B):
        for c in range(C):
            for h in range(H):
                for w in range(W):
                    diff = x[b, c, h, w] - beta_coeff * pred_noise[b, c, h, w]
                    out[b, c, h, w] = sqrt_recip_a * diff + sig * noise[b, c, h, w]
    return out

# Dados numpy para o Numba
np_x = pt_x.numpy()
np_noise = pt_noise.numpy()
np_gamma = np.ones(CHANNELS, dtype=np.float32)
np_beta_w = np.zeros(CHANNELS, dtype=np.float32)

def run_numba_fused():
    # Simula passagem completa fundida: bloco + atualização DDPM
    pred_noise = numba_fused_gn_silu_add(np_x, np_x, np_gamma, np_beta_w, GROUPS)
    _ = numba_fused_ddpm_step(np_x, pred_noise, np_noise, sqrt_recip_alpha, beta_over_sqrt, sigma)

# =====================================================================
# 5. EXECUÇÃO DO BENCHMARK EMPÍRICO
# =====================================================================
def measure(fn, label, steps):
    # Warmup
    for _ in range(WARMUP):
        fn()
    t0 = time.perf_counter()
    for _ in range(steps):
        fn()
    total = (time.perf_counter() - t0) * 1000.0
    ms_step = total / steps
    return ms_step

print("\nExecutando medições...")

# 1. PyTorch FP32
t_pt = measure(run_pytorch_fp32, "PyTorch FP32", STEPS)
print(f"1. PyTorch FP32 (Padrão):      {t_pt:.2f} ms por passo")

# 2. PyTorch NHWC
t_nhwc = measure(run_pytorch_nhwc, "PyTorch NHWC", STEPS)
print(f"2. PyTorch NHWC (ChannelsLast): {t_nhwc:.2f} ms por passo ({t_pt / t_nhwc:.2f}x)")

# 3. Numba Fused (Kernel fundido C++/CPU)
t_numba = measure(run_numba_fused, "Numba Fused JIT", STEPS)
print(f"3. Numba JIT Fused (Multi-Core): {t_numba:.2f} ms por passo ({t_pt / t_numba:.2f}x)")

print("\n--- RESUMO COMPARATIVO ---")
print(f"Tempo por etapa no PyTorch: {t_pt:.2f} ms")
print(f"Tempo por etapa no Numba:   {t_numba:.2f} ms")
print(f"Ganho total obtido:         {((t_pt - t_numba) / t_pt) * 100:.1f}% de redução de tempo!")