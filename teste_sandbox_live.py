def calcular_total(lista):
    if len(lista) < 5:
        return None  # Retorna None se a lista tiver menos de 5 elementos
    return lista[4] + obter_bonus()

print(calcular_total([10, 20]))
