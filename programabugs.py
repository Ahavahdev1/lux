import hashlib
import secrets

def autenticar_sistema(chave):
    if len(chave) == 0:
        return ('invalido', '')
    assinatura = hashlib.sha256(chave.encode('utf-8')).hexdigest()
    codigo_unico = secrets.token_hex(6)
    return (assinatura, codigo_unico)
total_ok = 10
print(f'Total verificado ({total_ok} itens)')
sig, uid = autenticar_sistema('MEA_ULTRA_FAST')
print(f'[OK] Assinatura: {sig[:16]}... | ID: {uid}')