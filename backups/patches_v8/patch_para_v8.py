# -*- coding: utf-8 -*-
import sys
from pathlib import Path

# Arquivo base certificado
ALVO = Path("Chat_MEA_v6.py")
NOVO = Path("Chat_MEA_v8.py")

# Motor Poliglota para injeção
MOTOR_POLIGLOTA = r'''
    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import subprocess
        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]}
        }
        if linguagem not in config:
            return False, f"Linguagem {linguagem} nao suportada."
        
        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        try:
            res = subprocess.run(cfg["cmd"] + [str(temp_file)], capture_output=True, text=True, timeout=10)
            return res.returncode == 0, res.stdout + res.stderr
        except Exception as e:
            return False, str(e)
        finally:
            temp_file.unlink(missing_ok=True)
'''

def main():
    if not ALVO.exists():
        print(f"[-] Erro: {ALVO} nao encontrado.")
        return

    src = ALVO.read_text(encoding="utf-8")
    
    # Injeta o motor no AssistenteMEASoberano
    if "_executar_em_sandbox_dinamico" not in src:
        ancora = "    def processar_pedido(self, prompt: str) -> dict:"
        novo_src = src.replace(ancora, MOTOR_POLIGLOTA + "\n" + ancora)
        
        # Atualiza a versão no título
        novo_src = novo_src.replace("v6", "v8")
        
        NOVO.write_text(novo_src, encoding="utf-8")
        print(f"[+] MEA v8 gerado com sucesso: {NOVO}")
    else:
        print("[!] Já está na v8.")

if __name__ == "__main__":
    main()