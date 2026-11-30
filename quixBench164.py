# -*- coding: utf-8 -*-
"""
EXPERIMENTO COMPLETO: 164 CASOS AUDITADOS
"""
import time
from pathlib import Path
from mea import QuantumBrain, DestiladorAST, EpisodicQRAG, QuantumFractalMemory1M
import run_quixbugs_scientific_audit as rq

# CONFIGURAÇÃO DE AMBIENTE
# Certifique-se de que esta pasta contenha os 164 arquivos .py em /python_programs
# e os respectivos testes em /python_testcases
QUIX_DIR = Path("_bench_quixbugs_164") 

def auditoria_inicial(pasta: Path):
    """Verifica se a estrutura está íntegra antes de iniciar."""
    progs = list((pasta / "python_programs").glob("*.py"))
    tests = list((pasta / "python_testcases").glob("test_*.py"))
    print(f"[AUDITORIA] Encontrados {len(progs)} programas e {len(tests)} arquivos de teste.")
    return len(progs) > 0

def main_164():
    if not auditoria_inicial(QUIX_DIR):
        print("Erro: Estrutura de diretórios não encontrada.")
        return

    brain = QuantumBrain()
    cirurgiao = rq.MEABugSurgeonQuix()
    
    # Carrega todos os casos
    todos_os_casos = sorted([f.stem.replace('test_', '', 1) for f in (QUIX_DIR / "python_testcases").glob("test_*.py")])
    
    # Inicializa Memória
    qrag_m = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag_m.warmup()
    ep_m = EpisodicQRAG(base_qrag=qrag_m, db_path=Path("ep_164.json"))
    dist_m = DestiladorAST(db_path=Path("dist_164.json"))

    print(f"\nINICIANDO BENCHMARK COMPLETO: {len(todos_os_casos)} CASOS")
    print("=" * 80)
    
    resultados = []
    
    for i, prog_name in enumerate(todos_os_casos, 1):
        test_path = f"python_testcases/test_{prog_name}.py"
        
        print(f"[{i:03d}/{len(todos_os_casos)}] Processando {prog_name}...", end=" ", flush=True)
        
        # Auditoria: Reset do arquivo original antes de cada rodada
        # Isso garante que um erro de uma rodada anterior não contamine a próxima
        try:
            r = rodar_caso_gramatica(
                brain, cirurgiao, QUIX_DIR, prog_name, test_path, 
                usar_memoria=True, eqrag=ep_m, destilador=dist_m, qrag_mem=qrag_m
            )
            resultados.append(r)
            status = "OK" if r["ok"] else f"FALHA ({r.get('fit', '0/0')})"
            print(f"{status} | Anneals: {r['anneals']}")
        except Exception as e:
            print(f"ERRO CRÍTICO: {e}")

    # Relatório Final Consolidado
    sucessos = sum(1 for r in resultados if r["ok"])
    print("\n" + "=" * 80)
    print(f"RESULTADO FINAL (164 CASOS): {sucessos}/{len(todos_os_casos)} ({(sucessos/len(todos_os_casos))*100:.1f}%)")
    print("=" * 80)

if __name__ == "__main__":
    main_164()