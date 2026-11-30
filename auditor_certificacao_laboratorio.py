# -*- coding: utf-8 -*-
import sys
import time
from pathlib import Path
import mea
from Chat_MEA_v6 import AssistenteMEASoberanoV6
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from mea import QuantumFractalMemory1M

def auditar_lab():
    print(f"\n{'='*80}")
    print("AUDITORIA E CERTIFICAÇÃO DE LABORATÓRIO (KERNEL MEA v14.5.1)")
    print(f"{'='*80}")
    
    tradutor = mea.AgenteTradutorMEA()
    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(base_qrag=QuantumFractalMemory1M(), db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    
    lab_dir = Path(".")
    arquivos = sorted(list(lab_dir.glob("test_laboratorio_disruptivo_primos*.py")))
    
    for arq in arquivos:
        print(f"\n[ARQUIVO]: {arq.name}")
        conteudo = arq.read_text(encoding="utf-8")
        
        # 1. Extração de Assinatura MEA
        assinatura = tradutor.traduzir(conteudo)
        print(f"  -> Assinatura MEA: {assinatura[:60]}...")
        
        # 2. Execução com Budget Estendido para Computação Científica (15.0 segundos)
        t0 = time.perf_counter()
        passou, erro = chat._testar_sandbox(conteudo, budget_s=15.0)
        duracao = (time.perf_counter() - t0)
        
        if passou:
            print(f"  -> STATUS: [CERTIFICADO] Executado e validado em {duracao:.2f}s!")
            # Registra no EpisodicQRAG como lógica matemática de alta precisão
            eqrag.record_outcome(conteudo, "teoria_dos_numeros_qubo", {}, arq.stem, True)
        else:
            print(f"  -> STATUS: [NÃO CERTIFICADO] Erro após {duracao:.2f}s: {erro}")
            print(f"  -> Assinatura Sugerida: {assinatura[:70]}...")

    print(f"\n{'='*80}\nAuditoria Finalizada.")

if __name__ == "__main__":
    auditar_lab()