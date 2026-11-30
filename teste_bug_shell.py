import hashlib

def gerar_relatorio_seguro(cfg: dict, total_itens: int, uid: int):
    nome = cfg.get('cliente', None)
    nome_fmt = nome.upper() if nome is not None else None
    media = 1000 / total_itens if total_itens != 0 else 0.0
    assinatura = hashlib.sha256(str(f'cli_{uid}').encode('utf-8')).hexdigest()
    return {'cliente': nome_fmt, 'media': media, 'sig': assinatura[:8]}
if __name__ == '__main__':
    print(gerar_relatorio_seguro({}, 0, 42))