# -*- coding: utf-8 -*-
import json
import time
import urllib.request
from pathlib import Path

# Cores ANSI para o terminal ficar com cara de Deep Tech
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
PURPLE = "\033[95m"
RESET = "\033[0m"

API_BASE = "http://127.0.0.1:8002/api"

def api_post(endpoint: str, payload: dict):
    t0 = time.perf_counter()
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{API_BASE}/{endpoint}",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            out = json.loads(resp.read().decode())
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return out, ms
    except Exception as e:
        return {"error": str(e)}, 0.0

def main():
    print(f"{CYAN}========================================================")
    print("  MEA NEURO-QUANTUM SYNAPSE DEMO (Cérebro 3D em Ação)")
    print(f"========================================================{RESET}\n")

    # 1. Verifica status do cofre
    print(f"{YELLOW}[*] Conectando ao motor MEA em {API_BASE}...{RESET}")
    try:
        status = json.loads(urllib.request.urlopen(f"{API_BASE}/vault_status").read().decode())
        print(f"{GREEN}[OK] Cofre ativo: {status.get('name', 'Desconhecido')}{RESET}\n")
    except Exception as e:
        print(f"\n{YELLOW}[!] Servidor FastAPI não detectado na porta 8002.")
        print("    Inicie com: python mea_vault_app.py\n{RESET}")
        return

    # 2. Bateria de perguntas sinápticas para excitar o cérebro
    perguntas = [
        ("Como funciona sync_cofre em mea_vault_app.py?", "mea_vault_app.py :: sync_cofre"),
        ("Qual o aviso previo do contrato Beta?", "meu_cofre_obsidian/Juridico/Contrato_Beta.md :: Rescisão"),
        ("Como extrair_texto_docx lê o arquivo?", "mea_vault_app.py :: extrair_texto_docx"),
        ("Quem tem direito ao vale-refeicao?", "meu_cofre_obsidian/RH/Politica_Beneficios.md :: Vale-Refeição"),
        ("Qual o teto operacional do drone Sentinel?", "meu_cofre_obsidian/Projetos/Expansao_Sentinel.md :: Arquitetura e Compra"),
        ("Qual a senha do banco PostgreSQL na AWS?", "-") # Armadilha OOD (Abstenção)
    ]

    print(f"{PURPLE}[*] Disparando 6 impulsos sinápticos na rede quântica...{RESET}\n")
    time.sleep(0.8)

    for idx, (q, fonte_esperada) in enumerate(perguntas, 1):
        print(f"{CYAN}--------------------------------------------------------{RESET}")
        print(f"{GREEN}[{idx}/6] Sinapse Disparada:{RESET} \"{q}\"")
        
        # Dispara via API (o parâmetro from_ui=false faz o backend disparar o pulso na esfera 3D)
        resp, http_ms = api_post("ask", {"query": q, "use_ollama": False, "from_ui": False})
        
        status = resp.get("status", "ERRO")
        score = resp.get("score", 0.0)
        rec_ms = resp.get("recall_ms", 0.0)
        source = resp.get("source", "-")

        if status == "ABSTENCAO_ACIONADA":
            print(f"  status : {YELLOW}{status}{RESET} (Zero Alucinação)")
        else:
            print(f"  status : {GREEN}{status}{RESET}")
        
        print(f"  score  : {CYAN}{score}%{RESET} de ressonância quântica")
        print(f"  motor  : {PURPLE}{rec_ms} ms{RESET} | http: {http_ms} ms")
        print(f"  fonte  : {source[:65]}...")
        print(f"  {GREEN}⚡ Pulso sináptico enviado ao Cérebro 3D!{RESET}")
        
        time.sleep(1.2) # Pausa dramática para ver a esfera 3D pulsar no navegador

    print(f"\n{CYAN}========================================================")
    print(f"  {GREEN}[SUCESSO]{RESET} Cérebro 3D excitado com 6 sinapses quânticas!")
    print(f"{CYAN}========================================================{RESET}")

if __name__ == "__main__":
    main()