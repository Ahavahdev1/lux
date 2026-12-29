# -*- coding: utf-8 -*-
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

# O código que vamos injetar após o 'chat = AssistenteMEASoberanoV6(ia, eqrag)'
# e antes do 'print(f"Engramas Chat:...")'
TESTE_INJECTION = r'''
    # --- TESTE CIRURGICO DE ENGINE POLIGLOTA ---
    try:
        passou, out = chat._executar_em_sandbox_dinamico('console.log("HELLO_JS_OK");', "js")
        print(f"\n[!] AEI Poliglota Engine: {passou} | Saida: {out.strip()}")
    except Exception as e:
        print(f"\n[!] Falha na Engine Poliglota: {e}")
    # ------------------------------------------
'''

def aplicar_cirurgia():
    if not ALVO.exists():
        print(f"[-] Erro: {ALVO} nao encontrado.")
        return

    src = ALVO.read_text(encoding="utf-8")
    ancora = 'print(f"Engramas Chat: {len(chat.memoria_engramas)} | Regras Episodicas Reparo: {len(eqrag.entries)}")'
    
    if "AEI Poliglota Engine" in src:
        print("[!] Cirurgia ja realizada anteriormente.")
        return

    if ancora in src:
        novo_src = src.replace(ancora, ancora + TESTE_INJECTION)
        ALVO.write_text(novo_src, encoding="utf-8")
        print("[+] Cirurgia concluida! Rode o Chat v8 e veja o log no inicio.")
    else:
        print("[-] Ancora nao encontrada. O arquivo Chat_MEA_v8.py foi modificado manualmente?")

if __name__ == "__main__":
    aplicar_cirurgia()