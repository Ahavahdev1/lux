def taxa_conversao(vendas, visitantes):
    if visitantes == 0:
        return None  # ou pode retornar 0 se preferir
    else:
        return (vendas / visitantes) * 100

# Chamada em um dia sem visitantes
print(f"{taxa_conversao(10, 0)}%")
