# -*- coding: utf-8 -*-
import subprocess
import json
import os
import shutil

def validar_ambiente_poliglota():
    print("[*] Iniciando auditoria de ambiente poliglota...")
    
    # 1. Checar se o Node.js está instalado e acessível
    node_path = shutil.which("node")
    if not node_path:
        return {"status": "erro", "msg": "Node.js (JavaScript) nao encontrado no PATH."}
    
    # 2. Criar um pequeno teste de execução
    codigo_js = 'console.log(JSON.stringify({ "linguagem": "javascript", "status": "ativo" }));'
    with open("temp_test.js", "w") as f:
        f.write(codigo_js)
        
    try:
        # Tenta executar o node
        resultado = subprocess.run([node_path, "temp_test.js"], capture_output=True, text=True, check=True)
        saida = json.loads(resultado.stdout.strip())
        return {"status": "ok", "detalhes": saida}
    except Exception as e:
        return {"status": "erro", "msg": f"Falha na execucao JS: {str(e)}"}
    finally:
        if os.path.exists("temp_test.js"):
            os.remove("temp_test.js")

if __name__ == "__main__":
    resultado = validar_ambiente_poliglota()
    print(f"\n[+] Resultado da Auditoria:\n{json.dumps(resultado, indent=4)}")