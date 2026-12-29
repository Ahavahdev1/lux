# -*- coding: utf-8 -*-
"""
MEA QUANTUM PRIME LAB v2.4 — TESTE DE ESTRESSE DO MOTOR CLIFFORD & QUANTUM BRAIN
"""
import math
import sys
import time
from pathlib import Path

# Importa o QuantumBrain direto da sua estrutura federada MEA
from mea import QuantumBrain

def executar_benchmark_clifford():
    print("=" * 95)
    print("🚀 MEA QUANTUM PRIME LAB v2.4 — BENCHMARK MASSIVO DE ESTABILIZADORES CLIFFORD")
    print("=" * 95)
    
    brain = QuantumBrain()
    
    # Perfil cognitivo inicial
    perfil = brain.get_cognitive_profile()
    print(f"[*] Perfil Cognitivo Inicial:")
    print(f"    - Theta (Fase Harmônica): {perfil['theta']} rad")
    print(f"    - Estabilidade         : {perfil['stability_ratio']}%")
    print(f"    - Modo de Memória      : {perfil['memory_mode']}")
    print("-" * 95)

    # Escalas de Qubits para teste de estresse do VectorizedCliffordEngine
    escalas_qubits = [100, 250, 500, 1000, 2048]
    
    print("\n[*] Iniciando Teste de Emaranhamento GHZ Escalável (Gottesman-Knill):")
    
    for n in escalas_qubits:
        print(f"\n    [>] Alocando circuito com {n:,} Qubits...")
        t_inicio = time.perf_counter()
        
        try:
            # Instancia o motor diretamente via QuantumBrain
            engine = brain.criar_circuito(n)
            
            # Gera estado GHZ maximamente emaranhado
            t_ghz = engine.gerar_estado_ghz()
            
            # Executa medições projetivas nos extremos do registrador
            m0 = engine.medir_qubit(0)
            mfim = engine.medir_qubit(n - 1)
            epr_ok = (m0 == mfim)
            
            # Calcula uso de memória das tabelas booleanas de Clifford
            ram_bytes = engine.table_x.nbytes + engine.table_z.nbytes + engine.phases.nbytes
            ram_kb = ram_bytes / 1024.0
            ram_mb = ram_kb / 1024.0
            
            t_total = (time.perf_counter() - t_inicio) * 1000.0
            
            print(f"        [SUCESSO] Qubits processados : {n:,}")
            print(f"        [TEMPO GHZ]                 : {t_ghz:.2f} ms")
            print(f"        [TEMPO TOTAL]               : {t_total:.2f} ms")
            print(f"        [USO DE RAM CLIFFORD]       : {ram_mb:.3f} MB ({ram_kb:.1f} KB)")
            print(f"        [CORRELAÇÃO EPR (0 <-> {n-1})]: Q0={m0} <-> Q{n-1}={mfim} | Válido: {epr_ok}")
            
            # Aplica pulso harmônico de sucesso na MEA
            brain.pulse(success=True, severity=0.1)
            
        except Exception as e:
            print(f"        [ERRO/LIMITE ATINGIDO] Falha com {n} qubits: {e}")
            brain.pulse(success=False, severity=0.8)
            break

    print("\n" + "=" * 95)
    print("[*] Teste de Ressonância e Perfil Cognitivo Final:")
    perfil_final = brain.get_cognitive_profile()
    print(f"    - Theta Final          : {perfil_final['theta']} rad")
    print(f"    - Ressonância Cognitiva: {perfil_final['resonance']}")
    print("=" * 95)
    print("[SUCESSO] Benchmark do VectorizedCliffordEngine concluído com êxito!")
    print("=" * 95)

if __name__ == "__main__":
    executar_benchmark_clifford()