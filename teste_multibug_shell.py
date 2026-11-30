import secrets
import hashlib

def gerar_auditoria(nome):
    if len(nome) == 0:
        return ('vazio', '')
    token = secrets.token_hex(8)
    assinatura = hashlib.sha256(nome.encode('utf-8')).hexdigest()
    return (token, assinatura)
soma = sum([10, 20, 30])
aprovamento = 100.0
print(f'Status ({aprovamento:.1f}% - Soma={soma}')
if aprovamento == 100.0:
    tk, sig = gerar_auditoria('MEA_SOBERANA')
    print(f'[OK] Token: {tk} | SHA256: {sig[:16]}...')
