def aplicar_taxa(pedido):
    return pedido.get('valor', 0) + (pedido.get('taxa_extra', 0) if 'taxa_extra' in pedido else 0)
