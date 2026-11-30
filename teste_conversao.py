def somar_valores_texto(lista_str):
    return sum(int(x) for x in lista_str if x.isdigit())

print(somar_valores_texto(["10", "20", "abc", "30"]))
