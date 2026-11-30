def formatar_titulo(texto):
    # Quebra aqui se o texto for None
    if texto is None:
        return "Produto não encontrado"
    else:
        return texto.strip().title()
print(f"Produto: {formatar_titulo(produto)}")
