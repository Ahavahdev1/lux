def calcular_imposto(valor):
    return valor * obter_aliquota()

def obter_aliquota():
    # Implemente aqui a lógica para retornar a aliquota
    return 0.15  # Exemplo: imposto de 15%

print(calcular_imposto(100))
