from mea.distiller import DestiladorAST
from pathlib import Path
import ast

def testar_destilador():
    d = DestiladorAST()
    # Exemplo de codigo simples que a MEA resolve e queremos abstrair
    codigo_original = """
def transformar(g, ctx):
    res = g.copy()
    res[g == 0] = 8
    return res
"""
    # Simulamos uma evolucao onde a cor 8 vira parametro
    codigo_novo = """
def transformar(g, ctx):
    res = g.copy()
    res[g == 0] = 5
    return res
"""
    print("Destilando padrao de preenchimento de fundo...")
    reg = d.destilar_e_salvar(codigo_original, codigo_novo, origem="test_preenchimento")
    
    if reg:
        print(f"Sucesso! Padrao extraido (RID: {reg['rid']})")
        print("Template A (Antes):", reg['exemplo_antes'])
        print("Template B (Depois):", reg['exemplo_depois'])
        
        # Teste de generalizacao: aplicar o padrao em um novo codigo
        codigo_teste = "def tarefa(g, ctx): res = g.copy(); res[g == 0] = 2; return res"
        cands = d.gerar_candidatos(codigo_teste)
        print(f"Candidatos gerados pelo Destilador: {len(cands)}")
        if cands:
            print("Novo codigo sintetizado:", cands[0][0])
    else:
        print("Falha na destilacao.")

if __name__ == "__main__":
    testar_destilador()