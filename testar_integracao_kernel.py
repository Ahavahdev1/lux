# -*- coding: utf-8 -*-
import mea # O seu __init__.py federado cuidará de tudo

def validar_integracao():
    print(f"=== AUDITORIA DE INTEGRAÇÃO DO KERNEL MEA v{mea.__version__} ===")
    
    try:
        # 1. Teste de Lazy Loading: O Kernel MEA consegue ver a nova classe?
        agente = mea.AgenteTradutorMEA()
        print(f"[OK] AgenteTradutorMEA instanciado com sucesso.")
        
        # 2. Teste de Ontologia: O dicionário está carregado?
        teste_pedido = "Quero corrigir meu fatorial agora"
        traducao = agente.traduzir(teste_pedido)
        
        print(f"\n[PEDIDO]: {teste_pedido}")
        print(f"[TRADUÇÃO]: {traducao}")
        
        if "REPARO_DIRIGIDO" in traducao:
            print("[SUCESSO] Tradutor funcionando e integrado ao Kernel.")
        else:
            print("[!] Falha: Tradutor não reconheceu o termo.")
            
    except AttributeError as e:
        print(f"[ERRO] O módulo não foi registrado no _LAZY_REGISTRY: {e}")
    except Exception as e:
        print(f"[ERRO] Falha inesperada: {e}")

if __name__ == "__main__":
    validar_integracao()