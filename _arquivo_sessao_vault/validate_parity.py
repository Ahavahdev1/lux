import subprocess
from pathlib import Path
import json

# Definimos o alvo da validação (o módulo que eles sugeriram auditar)
module = "ACCTMGMT"
cob_src = Path("bankPoC/cobol-banking-system/src") / (module + ".cob")
go_src = Path("scripts_gerados/vault_cbs_go_v9") / (module.lower() + ".go")

print(f"=== INICIANDO VALIDAÇÃO DE PARIDADE (SHADOW RUN): {module} ===")

# 1. Executa COBOL original (usando cobc -x)
# Se não houver cobc, o teste de paridade precisará ser feito via simulador interno
cob_bin = Path(module + ".exe")
compile_cobol = subprocess.run(["cobc", "-x", "-o", str(cob_bin), str(cob_src)], capture_output=True, text=True)

if compile_cobol.returncode != 0:
    print("[-] Erro ao compilar COBOL original. Verifique se cobc está instalado.")
else:
    # Captura log do COBOL
    cob_log = subprocess.run([str(cob_bin)], capture_output=True, text=True)
    print(f"[COBOL LOG]: {cob_log.stdout.strip()}")

# 2. Executa Go da MEA
# Usamos o runner de teste que já criamos anteriormente
go_log = subprocess.run(["go", "run", str(go_src)], capture_output=True, text=True)
print(f"[GO LOG]: {go_log.stdout.strip()}")

# 3. Validação Empírica: Comparação dos logs
if cob_log.stdout.strip() == go_log.stdout.strip():
    print("\n✅ PARIDADE FUNCIONAL COMPROVADA!")
else:
    print("\n⚠️ DISCREPÂNCIA DETECTADA!")
    print("A sugestão do CISO estava certa: o rastro de execução difere.")
