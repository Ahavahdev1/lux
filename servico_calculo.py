def processar_media(valores):
    if not valores or len(valores) == 0:
        return None
    return sum(valores) / len(valores)

def calcular_desconto(preco, cupom):
    if not preco or not isinstance(preco, (int, float)):
        return None
    if cupom == 'PROMO10':
        return preco * 0.9
    elif cupom == 'PROMO20':
        return preco * 0.8
    return None
