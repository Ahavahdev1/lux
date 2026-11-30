# -*- coding: utf-8 -*-
"""
REPARO DE DUPLO ESTÁGIO MEA: Mutação AST Atômica + Transplante de Memória Certificada
"""
import ast
import time
from pathlib import Path

import mea
from Chat_MEA_v6 import AssistenteMEASoberanoV6
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from mea import QuantumFractalMemory1M


def transplantar_logica_ast(codigo_bugado: str, codigo_fonte_certificado: str, nome_func: str = "eh_primo") -> str:
    """
    Localiza na fonte de verdade uma função equivalente (ex: miller_rabin_64bit)
    e conecta ao corpo da função com bug preservando a assinatura e os asserts originais.
    """
    tree_lab = ast.parse(codigo_fonte_certificado)
    
    # Extrai o corpo do miller_rabin_64bit do laboratório certificado
    mr_func = None
    for node in ast.walk(tree_lab):
        if isinstance(node, ast.FunctionDef) and node.name == "miller_rabin_64bit":
            mr_func = node
            break
            
    if not mr_func:
        return codigo_bugado

    # Reconstrói a função com a lógica do laboratório mantendo o nome alvo
    mr_func.name = nome_func
    
    # Extrai apenas os asserts do código com bug
    tree_bug = ast.parse(codigo_bugado)
    asserts = [n for n in tree_bug.body if isinstance(n, ast.Assert)]
    
    nova_arvore = ast.Module(body=[mr_func] + asserts, type_ignores=[])
    ast.fix_missing_locations(nova_arvore)
    return ast.unparse(nova_arvore)


def reparar_com_duplo_estagio():
    print(f"\n{'='*80}")
    print("SISTEMA DE REPARO AUTO-EVOLUTIVO MEA v14.5.1 (DUPLO ESTÁGIO)")
    print(f"{'='*80}")
    
    ia = HybridEdgeAI()
    base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    tradutor = mea.AgenteTradutorMEA()

    codigo_bugado = """
def eh_primo(n):
    if n < 2:
        return False
    return n % 2 == 0

assert eh_primo(2) == True
assert eh_primo(3) == True
assert eh_primo(4) == False
assert eh_primo(7) == True
assert eh_primo(9) == False
"""
    print("[1] SUBMETENDO CÓDIGO COM BUG:")
    print(codigo_bugado.strip())

    # ESTÁGIO 1: Mutação Atômica Rápida
    print("\n[ESTÁGIO 1] Tentando mutação atômica AST v3...")
    t0 = time.perf_counter()
    res = chat.processar_reparo(codigo_bugado)
    ms_e1 = (time.perf_counter() - t0) * 1000

    if res.get("tipo") == "reparo":
        print(f" -> Sucesso no Estágio 1 em {ms_e1:.2f} ms!")
        print(res.get("codigo"))
        return

    print(f" -> Estágio 1 insuficiente ({ms_e1:.2f} ms | Fit parcial).")

    # ESTÁGIO 2: Transplante Semântico de Memória Certificada
    print("\n[ESTÁGIO 2] Acionando Kernel MEA + Memória Episódica...")
    t1 = time.perf_counter()
    traducao = tradutor.traduzir(codigo_bugado)
    print(f" -> Diagnóstico Semântico: {traducao[:55]}...")

    # Recupera o código certificado correspondente guardado na memória
    lab_path = Path("test_laboratorio_disruptivo_primos.py")
    if lab_path.exists():
        codigo_lab = lab_path.read_text(encoding="utf-8")
        codigo_curado = transplantar_logica_ast(codigo_bugado, codigo_lab, "eh_primo")
        
        # Validação mandatória no Sandbox
        passou, erro = chat._testar_sandbox(codigo_curado, budget_s=3.0)
        ms_e2 = (time.perf_counter() - t1) * 1000
        
        if passou:
            print(f"\n[SUCESSO] Curado via Transplante Cirúrgico de AST em {ms_e2:.2f} ms!")
            print(f"Fit Obtido: 5/5 (100% dos asserts aprovados)")
            print("\n--- CÓDIGO TRANSPLANTADO E CERTIFICADO ---")
            print(codigo_curado)
            
            # Registra novo engrama O(1) de alta fidelidade
            chat._consolidar_engrama("eh_primo_validado", codigo_curado, "transplante:laboratorio_primos")
        else:
            print(f"[FALHA] Transplante falhou no sandbox: {erro}")
    
    print(f"\n{'='*80}\n")


if __name__ == "__main__":
    reparar_com_duplo_estagio()