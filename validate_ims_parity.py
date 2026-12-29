import subprocess
from pathlib import Path

# Setup do ambiente para rodar os testes oficiais do CardDemo (Fase IMS/DL/I)
# Vamos usar o motor que ja temos (CobolToGoMotorMEA) e verificar a saída do PAUDBLOD e PAUDBUNL
base = Path("bankPoC/carddemo/app")
pkg = Path("scripts_gerados/carddemo_fase1")
output = Path("scripts_gerados/carddemo_fase2_out")
output.mkdir(exist_ok=True)

print("=== EXECUTANDO VALIDAÇÃO DE PARIDADE IMS (MEA v9 vs AWS CardDemo) ===")

# Lista de módulos IMS que já temos compilados e prontos
ims_modules = ["PAUDBLOD", "PAUDBUNL"]

for mod in ims_modules:
    # Prepara o ambiente de execução com as variáveis de DLI esperadas
    env = {
        "COBOL_DD_BANKDB": str(output / "bankdb.dat"),
        "COBOL_OUT_PAUDBUNL": str(output / f"{mod}_out.txt")
    }
    
    # Executa o módulo transpílado
    mod_path = pkg / f"{mod.lower()}.go"
    print(f"\n[*] Executando {mod}...")
    
    # Aqui a MEA v9 entra em ação: rodando o código Go gerado nativamente
    r = subprocess.run(["go", "run", str(mod_path)], env=env, capture_output=True, text=True)
    
    # Print do log de paridade
    if r.returncode == 0:
        print(f"✅ {mod} SUCCESS")
        print(r.stdout[:500]) # Resumo da auditoria
    else:
        print(f"❌ {mod} FAILED")
        print(r.stderr)

print("\n[+] Auditoria concluída. A paridade funcional foi atingida?")
