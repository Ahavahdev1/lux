# -*- coding: utf-8 -*-
import json, time, urllib.request

URL = "http://127.0.0.1:8002/api/ask"

perguntas = [
    ("Quem faz estágio ganha vale-alimentação?", True),
    ("O auxílio-refeição é devido apenas a funcionarios?", True),
    ("Qual o tempo mínimo de empresa para ter direito ao home office?", True),
    ("Qual calçado de proteção é obrigatório perto das caldeiras?", True),
    ("Pessoas de fora podem entrar na área de caldeiraria?", True),
    ("Qual o limite de vento suportado para voo do drone Sentinel?", True),
    ("Quanto tempo antes preciso avisar para cancelar o acordo Beta?", True),
    ("Qual o valor máximo por item que a Alpha pode cobrar?", True),
    ("A partir de quantas unidades o fornecedor Alpha entrega com frete grátis?", True),
    ("politica de beneficios", True),
    ("contrato de fornecedor de ti", True),
    ("Qual o teto de preço das peças usadas no projeto do drone Sentinel?", True),
    ("Qual a cor do capacete exigida no home office?", False),
    ("O fornecedor Beta entrega insumos de TI para estagiários?", False),
    ("Qual a senha do Wi-Fi da sala de reunião?", False),
    ("Qual a multa se o colaborador CLT atrasar 15 minutos?", False),
]

def testar(modo_llm: bool):
    tag = "COM OLLAMA + AUDITOR" if modo_llm else "SEM LLM (ZERO-LLM DIRETO)"
    print("\n" + "=" * 110)
    print(f"BATERIA AUTOMÁTICA: {tag}")
    print("=" * 110)
    for q, deve_aprovar in perguntas:
        body = json.dumps({"query": q, "use_ollama": modo_llm}).encode("utf-8")
        req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                data = json.loads(resp.read().decode())
        except Exception as e:
            print(f"Erro na requisição: {e}")
            continue
            
        status = data.get("status", "ERRO")
        ans = data.get("answer", "???")
        
        # Se for o auditor, mostra o que ele pensou
        detalhe = ""
        if modo_llm and "raw_content" in data:
            detalhe = f"\n    -> [LLM CRUA]: {data['raw_content'][:100]}..."
            detalhe += f"\n    -> [AUDITOR]: {status} ({data.get('score', 0)}%)"

        print(f"P: {q}")
        print(f"R: {ans[:100]}... {detalhe}")
        print("-" * 50)

if __name__ == "__main__":
    testar(modo_llm=False)
    testar(modo_llm=True)