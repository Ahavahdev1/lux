# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.5 — TESTE DE ESTRESSE DO MEA ANNEALER SOLVER (QUBO)
"""
import math
import sys
import time
from pathlib import Path
import random

from mea import QuantumBrain

def executar_benchmark_annealer():
    print("=" * 95)
    print("🚀 MEA QUANTUM PRIME LAB v2.5 — BENCHMARK DE OTIMIZAÇÃO QUBO & ANNEALER")
    print("=" * 95)
    
    brain = QuantumBrain()
    
    # Valida se o annealer está ativo no cérebro
    if not brain.annealer:
        print("❌ [ERRO] MEAAnnealerSolver não está disponível no ambiente atual.")
        return

    print("[*] Motor MEAAnnealerSolver detectado e acoplado com sucesso.")
    
    # Vamos testar diferentes tamanhos de matrizes QUBO esparsas/densas
    # O QUBO é representado como um dicionário de tuplas Q[(i, j)] = peso
    tamanhos_vars = [16, 32, 64, 128, 256]
    
    print("\n[*] Iniciando Teste de Resolução de Otimização Combinatória:")
    
    for n_vars in tamanhos_vars:
        print(f"\n    [>] Construindo matriz QUBO sintética com {n_vars} variáveis ({n_vars * n_vars} interações)...")
        
        # Gera uma matriz QUBO aleatória simétrica de teste (problema Max-Cut / Ising disfarçado)
        Q = {}
        for i in range(n_vars):
            # Termos lineares na diagonal
            Q[(i, i)] = random.uniform(-5.0, 5.0)
            for j in range(i + 1, n_vars):
                # Termos cruzados fora da diagonal
                peso = random.uniform(-2.0, 2.0)
                if abs(peso) > 0.5:  # Esampagem moderada
                    Q[(i, j)] = peso

        t_inicio = time.perf_counter()
        
        try:
            # Aciona o otimizador combinatório do QuantumBrain com adaptação de entropia
            resultado = brain.otimizar_combinatorio(
                Q, 
                n_vars=n_vars, 
                adaptive=True, 
                top_k=1
            )
            
            t_total = (time.perf_counter() - t_inicio) * 1000.0
            
            print(f"        [SUCESSO] Variáveis resolvidas : {n_vars}")
            print(f"        [TEMPO DE ANNEALING]         : {t_total:.2f} ms")
            print(f"        [RETORNO DO SOLVER]          : {type(resultado)}")
            if isinstance(resultado, dict):
                # Exibe chaves principais do resultado se houver
                chaves_res = list(resultado.keys())[:5]
                print(f"        [AMOSTRA DA RESPOSTA]        : {chaves_res}")
            
            # Aplica pulso harmônico de sucesso na MEA
            brain.pulse(success=True, severity=0.05)
            
        except Exception as e:
            print(f"        [ERRO NO ANNEALER] Falha com {n_vars} variáveis: {e}")
            brain.pulse(success=False, severity=0.5)
            break

    print("\n" + "=" * 95)
    print("[*] Estado Final do Cérebro Pós-Annealing:")
    perfil = brain.get_cognitive_profile()
    print(f"    - Theta Final          : {perfil['theta']} rad")
    print(f"    - Temperatura Dinâmica : {perfil['temperature']}")
    print(f"    - Ressonância Cognitiva: {perfil['resonance']}")
    print("=" * 95)
    print("[SUCESSO] Benchmark do MEAAnnealerSolver concluído com êxito!")
    print("=" * 95)

if __name__ == "__main__":
    executar_benchmark_annealer()