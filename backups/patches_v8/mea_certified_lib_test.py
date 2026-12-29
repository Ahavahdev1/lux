def padrao_filtro_robusto(dados):
    """Prompt: filtro
Origem: teste_manual"""
    return [x for x in dados if x < 1000]

def salvar_hash(txt):
    """Prompt: hash
Origem: qrag_engine"""
    return hashlib.sha256(txt.encode()).hexdigest()