# -*- coding: utf-8 -*-
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

def aplicar_patch_poliglota():
    if not ALVO.exists():
        print("[-] Chat_MEA_v8.py não encontrado.")
        return

    src = ALVO.read_text(encoding="utf-8")
    
    # O novo dicionário expandido
    NOVO_CONFIG = r'''        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {"ext": ".cob", "cmd": ["cobc", "-x", "-o", "temp_exec_cobol"], "run": ["./temp_exec_cobol"]}
        }'''
    
    # Substitui a configuração antiga pela nova
    old_config = r'''        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]}
        }'''
    
    # Caso especial para COBOL (que precisa de um passo de execução extra)
    # Vamos modificar levemente o orquestrador para lidar com 'run' se existir
    NOVO_ORQUESTRADOR = r'''    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import subprocess
        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {"ext": ".cob", "cmd": ["cobc", "-x", "-o", "temp_exec_cobol"], "run": ["./temp_exec_cobol"]}
        }
        if linguagem not in config: return False, "Linguagem nao suportada."
        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        try:
            # Compilação/Preparação
            subprocess.run(cfg["cmd"] + [str(temp_file)], capture_output=True, text=True, check=True)
            # Execução (usa 'run' se definido, senão usa o próprio 'cmd')
            exec_cmd = cfg.get("run", cfg["cmd"] + [str(temp_file)])
            res = subprocess.run(exec_cmd, capture_output=True, text=True, timeout=10)
            return res.returncode == 0, res.stdout + res.stderr
        except Exception as e:
            return False, str(e)
        finally:
            temp_file.unlink(missing_ok=True)
            if Path("temp_exec_cobol").exists(): Path("temp_exec_cobol").unlink()
'''

    # Aplica a substituição
    novo_src = re.sub(r'def _executar_em_sandbox_dinamico.*?finally:.*?temp_file.unlink\(missing_ok=True\)\n', NOVO_ORQUESTRADOR, src, flags=re.DOTALL)
    
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Patch Poliglota Universal aplicado com sucesso!")

import re
if __name__ == "__main__":
    aplicar_patch_poliglota()