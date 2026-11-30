# Crie um arquivo chamado ensinar_mea.py
from mea import QuantumFractalMemory1M
from sandbox_qrag_borda import HybridEdgeAI
from mea_repair_engine import EpisodicQRAG
from pathlib import Path

ia = HybridEdgeAI()
eqrag = EpisodicQRAG(base_qrag=QuantumFractalMemory1M(), db_path=Path("_mea_qrag_episodic_v3.json"))

# Ensinamos a estrutura correta de um fatorial
codigo_correto = """
def fatorial(n):
    if n == 0 or n == 1: return 1
    return n * fatorial(n-1)
assert fatorial(3) == 6
"""

# Forçamos o sistema a assimilar isso como uma solução válida
eqrag.record_outcome(codigo_correto, "fatorial_recursivo", {}, "math:fatorial", True)
print("Padrão de fatorial injetado na memória episódica com sucesso.")