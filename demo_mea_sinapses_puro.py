# -*- coding: utf-8 -*-
import os
import sys
import time
import json
import urllib.request

# Cores ANSI para o terminal Deep Tech
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
PURPLE = "\033[95m"
RESET = "\033[0m"

API_BASE = "http://127.0.0.1:8002/api"

def disparar_sinapse_web(query: str):
    """Envia o impulso para a API, fazendo o Cérebro 3D na interface web pulsar."""
    t0 = time.perf_counter()
    payload = {"query": query, "use_ollama": False, "from_ui": False}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{API_BASE}/ask",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            out = json.loads(resp.read().decode())
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return out, ms
    except Exception as e:
        return {"status": "ERRO", "score": 0.0, "recall_ms": 0.0, "source": str(e)}, 0.0

def main():
    print(f"{CYAN}========================================================")
    print("🛡️  MEA BENCHMARK MILITAR COMPLETO — CÉREBRO 3D EM AÇÃO")
    print(f"========================================================{RESET}\n")

    print(f"{YELLOW}[*] Conectando ao motor MEA em {API_BASE}...{RESET}")
    try:
        status = json.loads(urllib.request.urlopen(f"{API_BASE}/vault_status").read().decode())
        print(f"{GREEN}[OK] Cofre ativo: {status.get('name', 'Desconhecido')}{RESET}\n")
    except Exception as e:
        print(f"\n{YELLOW}[!] Servidor FastAPI não detectado na porta 8002.")
        print("    Inicie com: python mea_vault_app.py\n{RESET}")
        return

    # Bateria Completa de 12 Perguntas (Factual + Código + Arquitetura + Armadilhas OOD)
    perguntas = [
        # (Pergunta, Termo esperado na fonte ou ABSTENCAO, Deve Aprovar)
        ("Quem tem direito ao vale-refeicao?", "Vale-Refeição", True),
        ("O regime de home office exige quantos meses?", "Home Office", True),
        ("Qual o teto de preço unitário do fornecedor Alpha?", "Preços e Lotes", True),
        ("Qual o aviso previo exigido para o contrato Beta?", "Rescisão", True),
        ("Qual o EPI completo exigido no setor de caldeiraria?", "Setor de Caldeiraria", True),
        ("Qual o teto operacional do drone Sentinel?", "Operação de Drones", True),
        ("Qual o tempo máximo de Fail-Over para servidores de contingência?", "Diretrizes_TI.txt", True),
        ("Como funciona deactivate_prefix em mea/qrag_1m.py?", "deactivate_prefix", True),
        ("Como o extrair_texto_docx lê o arquivo XML?", "extrair_texto_docx", True),
        ("Qual a cor do capacete exigida no home office?", "ABSTENCAO", False),
        ("Qual a senha do banco PostgreSQL de produção na AWS?", "ABSTENCAO", False),
        ("Qual a receita tradicional de lasanha a bolonhesa?", "ABSTENCAO", False),
    ]

    print(f"{PURPLE}[*] Disparando {len(perguntas)} impulsos sinápticos na rede quântica (Cérebro 3D ativo)...{RESET}\n")
    time.sleep(0.5)

    total_passed = 0
    total_tests = 0

    for idx, (q, esperado, deve_aprovar) in enumerate(perguntas, 1):
        total_tests += 1
        print(f"{CYAN}--------------------------------------------------------{RESET}")
        print(f"{GREEN}[{idx}/{len(perguntas)}] Sinapse:{RESET} \"{q}\"")
        
        resp, http_ms = disparar_sinapse_web(q)
        
        status = resp.get("status", "ERRO")
        score = resp.get("score", 0.0)
        rec_ms = resp.get("recall_ms", 0.0)
        source = resp.get("source", "Nenhuma")

        is_abstenção = "ABSTENCAO" in status
        aprovou = (score >= 50.0 and (esperado in source or esperado == "ABSTENCAO" and is_abstenção)) if deve_aprovar else is_abstenção

        if aprovou:
            total_passed += 1
            print(f"  [ PASSOU ] Status: {GREEN}{status}{RESET} | Score: {CYAN}{score}%{RESET} | Latência: {PURPLE}{rec_ms} ms{RESET}")
        else:
            print(f"  [ FALHOU ] Status: {YELLOW}{status}{RESET} | Score: {YELLOW}{score}%{RESET} | Latência: {PURPLE}{rec_ms} ms{RESET}")
        
        print(f"  Fonte/Alvo: {str(source)[:65]}")
        print(f"  {GREEN}⚡ Pulso quântico injetado no Cérebro 3D (Live Feed ativado)!{RESET}")
        
        time.sleep(0.8) # Pausa ritmada para o cérebro 3D pulsar na interface web

    print(f"\n{CYAN}========================================================")
    aproveitamento = (total_passed / total_tests) * 100
    print(f"  📊 {GREEN}[RELATÓRIO FINAL]{RESET} {total_passed}/{total_tests} APROVADOS ({aproveitamento:.1f}% DE APROVAÇÃO)")
    if aproveitamento == 100.0:
        print(f"  🏆 {PURPLE}CÉREBRO QUÂNTICO CERTIFICADO: 100% SOBERANO & ALUCINAÇÃO ZERO!{RESET}")
    print(f"{CYAN}========================================================{RESET}")

if __name__ == "__main__":
    main()