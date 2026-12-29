# -*- coding: utf-8 -*-
import ast
import datetime
import re
import shutil
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

METODO_CORRIGIDO = r'''    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import subprocess
        import sys
        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {
                "ext": ".cob",
                "compile": ["cobc", "-x", "-o", "temp_exec_cobol.exe"],
                "run": [str(Path("temp_exec_cobol.exe").resolve())],
            },
        }
        linguagem = linguagem.lower().strip()
        if linguagem not in config:
            return False, f"Linguagem '{linguagem}' nao suportada."

        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        exe_cobol = Path("temp_exec_cobol.exe")

        try:
            if "compile" in cfg:
                comp = subprocess.run(
                    cfg["compile"] + [str(temp_file)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if comp.returncode != 0:
                    return False, f"[COMPILACAO] {comp.stdout}\n{comp.stderr}".strip()
                cmd_exec = cfg["run"]
            else:
                cmd_exec = cfg["cmd"] + [str(temp_file)]

            res = subprocess.run(cmd_exec, capture_output=True, text=True, timeout=10)
            return res.returncode == 0, (res.stdout + res.stderr).strip()
        except FileNotFoundError:
            ferramenta = cfg.get("compile", cfg["cmd"])[0]
            return False, f"Ferramenta '{ferramenta}' nao encontrada no PATH do sistema."
        except Exception as e:
            return False, str(e)
        finally:
            temp_file.unlink(missing_ok=True)
            exe_cobol.unlink(missing_ok=True)

'''

def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        return

    src = ALVO.read_text(encoding="utf-8")

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy2(ALVO, bkp_dir / f"{ALVO.stem}_pre_fix_{ts}.py")

    padrao = r"[ \t]*def _executar_em_sandbox_dinamico\(.*?(?=[ \t]*def processar_pedido\(self)"
    if not re.search(padrao, src, flags=re.DOTALL):
        print("[-] Bloco alvo nao encontrado. Nada foi alterado.")
        return

    # lambda evita que re.sub interprete \n na substituicao
    novo_src = re.sub(padrao, lambda _: METODO_CORRIGIDO, src, count=1, flags=re.DOTALL)

    try:
        ast.parse(novo_src)
    except SyntaxError as e:
        print(f"[-] Erro de sintaxe apos correcao (linha {e.lineno}): {e.msg}")
        return

    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Chat_MEA_v8.py corrigido e validado via ast.parse()!")

if __name__ == "__main__":
    main()