def processar_pedido(itens):
    total = 0
    for item in itens:
        if 'valor' in item and item['valor'] > 0:
            total += int(item['preco']) + 10
    return total

print(processar_pedido([{"valor": 1, "preco": 100}]))
