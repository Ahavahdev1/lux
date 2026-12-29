# -*- coding: utf-8 -*-
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

# O bloco corrigido com 4 espaços de indentação
CORRECAO = r'''    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import subprocess
        import sys
        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {"ext": ".cob", "cmd": ["cobc", "-x", "-o", "temp_exec_cobol"], "run": ["./temp_exec_cobol"]}
        }
        if linguagem not in config:
            return False, f"Linguagem {linguagem} nao suportada."
            
        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        
        try:
            # Compilação/Execução
            cmd = cfg.get("run", cfg["cmd"] + [str(temp_file)])
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return res.returncode == 0, res.stdout + res.stderr
        except Exception as e:
            return False, str(e)
        finally:
            if temp_file.exists(): temp_file.unlink()
            if Path("temp_exec_cobol").exists(): Path("temp_exec_cobol").unlink()
'''

def curar():
    src = ALVO.read_text(encoding="utf-8")
    
    # Remove a versão com erro (linhas 610+)
    # Vamos encontrar o início da função e o final da classe
    padrao = r'    def _executar_em_sandbox_dinamico.*?(?=    def)'
    
    # Substitui ou injeta corretamente
    if "def _executar_em_sandbox_dinamico" in src:
        # Remove a função com erro
        import re
        novo_src = re.sub(r'    def _executar_em_sandbox_dinamico\(self,.*?finally:.*?temp_file.unlink\(\)\n', CORRECAO, src, flags=re.DOTALL)
        ALVO.write_text(novo_src, encoding="utf-8")
        print("[+] Indentação do motor poliglota corrigida!")
    else:
        print("[-] Função não encontrada para corrigir.")

if __name__ == "__main__":
    curar()