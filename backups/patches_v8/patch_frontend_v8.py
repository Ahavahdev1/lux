# -*- coding: utf-8 -*-
import ast
import datetime
import re
import shutil
import sys
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

NOVO_METODO_POLIGLOTA = r'''    def _validar_css_basico(self, css: str) -> tuple[bool, str]:
        limpo = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        limpo = re.sub(r'"[^"]*"|\'[^\']*\'', '""', limpo)
        saldo = 0
        for idx, ch in enumerate(limpo):
            if ch == "{":
                saldo += 1
            elif ch == "}":
                saldo -= 1
                if saldo < 0:
                    return False, f"Chave '}}' sobrando na posicao {idx}"
        if saldo != 0:
            return False, f"Faltam {saldo} chave(s) '}}' de fechamento"
        if "{" not in limpo or ":" not in limpo:
            return False, "Nenhuma regra CSS valida (bloco { propriedade: valor; }) encontrada"
        return True, "CSS valido estruturalmente"

    def _validar_html_completo(self, html_txt: str) -> tuple[bool, str]:
        import shutil
        import subprocess
        from html.parser import HTMLParser

        class _ValHTML(HTMLParser):
            VOID = {
                "area", "base", "br", "col", "embed", "hr", "img", "input",
                "link", "meta", "param", "source", "track", "wbr",
            }
            def __init__(self):
                super().__init__()
                self.pilha = []
                self.erros = []
                self.scripts = []
                self.styles = []
                self._modo = None
                self._buf = []

            def handle_starttag(self, tag, attrs):
                t = tag.lower()
                attr_map = {k.lower(): (v or "").lower() for k, v in attrs}
                if t == "script":
                    tp = attr_map.get("type", "")
                    if tp in ("", "text/javascript", "application/javascript", "module"):
                        self._modo = "script"
                        self._buf = []
                elif t == "style":
                    self._modo = "style"
                    self._buf = []
                if t not in self.VOID:
                    self.pilha.append((t, self.getpos()[0]))

            def handle_endtag(self, tag):
                t = tag.lower()
                if t == "script" and self._modo == "script":
                    self._modo = None
                    txt = "".join(self._buf).strip()
                    if txt:
                        self.scripts.append(txt)
                elif t == "style" and self._modo == "style":
                    self._modo = None
                    txt = "".join(self._buf).strip()
                    if txt:
                        self.styles.append(txt)
                if t in self.VOID:
                    return
                if not self.pilha:
                    self.erros.append(f"Tag </{t}> sem abertura (linha {self.getpos()[0]})")
                    return
                topo, ln = self.pilha[-1]
                if topo == t:
                    self.pilha.pop()
                else:
                    self.erros.append(f"Esperado </{topo}> (linha {ln}), encontrado </{t}> (linha {self.getpos()[0]})")

            def handle_data(self, data):
                if self._modo:
                    self._buf.append(data)

            def finalizar(self):
                for tag, ln in reversed(self.pilha):
                    self.erros.append(f"Tag <{tag}> (linha {ln}) nao foi fechada")
                return self.erros

        parser = _ValHTML()
        parser.feed(html_txt)
        erros = parser.finalizar()
        if erros:
            return False, "[HTML]\n" + "\n".join(erros)

        for idx, css_bloco in enumerate(parser.styles, 1):
            ok_css, msg_css = self._validar_css_basico(css_bloco)
            if not ok_css:
                return False, f"[HTML <style> #{idx}] {msg_css}"

        node_exe = shutil.which("node")
        if node_exe and parser.scripts:
            for idx, js_bloco in enumerate(parser.scripts, 1):
                tmp_js = Path(f"_sandbox_inline_{idx}.js")
                tmp_js.write_text(js_bloco, encoding="utf-8")
                try:
                    r = subprocess.run([node_exe, "--check", str(tmp_js)], capture_output=True, text=True, timeout=8)
                    if r.returncode != 0:
                        return False, f"[HTML <script> #{idx}]\n{(r.stdout + r.stderr).strip()}"
                finally:
                    tmp_js.unlink(missing_ok=True)

        return True, (
            f"HTML valido | {len(parser.styles)} bloco(s) <style> OK | "
            f"{len(parser.scripts)} bloco(s) <script> OK"
        )

    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import shutil
        import subprocess
        import sys

        linguagem = linguagem.lower().strip()
        if linguagem == "html":
            return self._validar_html_completo(codigo)
        if linguagem == "css":
            return self._validar_css_basico(codigo)

        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ts":     {"ext": ".ts", "typecheck": ["tsc", "--noEmit", "--target", "ES2022"], "cmd": ["node"]},
            "tsx":    {"ext": ".tsx", "cmd": ["tsx"]},
            "jsx":    {"ext": ".jsx", "cmd": ["tsx"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {
                "ext": ".cob",
                "compile": ["cobc", "-x", "-o", "temp_exec_cobol.exe"],
                "run": [str(Path("temp_exec_cobol.exe").resolve())],
            },
        }
        if linguagem not in config:
            return False, f"Linguagem '{linguagem}' nao suportada."

        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        exe_cobol = Path("temp_exec_cobol.exe")

        def _resolve(cmd_list):
            head = cmd_list[0]
            if Path(head).exists():
                return cmd_list
            resolved = shutil.which(head)
            if not resolved:
                raise FileNotFoundError(head)
            return [resolved] + cmd_list[1:]

        try:
            if "typecheck" in cfg:
                tc_bin = shutil.which(cfg["typecheck"][0])
                if tc_bin:
                    tc = subprocess.run(
                        [tc_bin] + cfg["typecheck"][1:] + [str(temp_file)],
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    if tc.returncode != 0:
                        return False, f"[TSC TYPECHECK]\n{(tc.stdout + tc.stderr).strip()}"

            if "compile" in cfg:
                comp = subprocess.run(
                    _resolve(cfg["compile"]) + [str(temp_file)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if comp.returncode != 0:
                    return False, f"[COMPILACAO]\n{(comp.stdout + comp.stderr).strip()}"
                cmd_exec = cfg["run"]
            else:
                cmd_exec = _resolve(cfg["cmd"]) + [str(temp_file)]

            res = subprocess.run(cmd_exec, capture_output=True, text=True, timeout=10)
            return res.returncode == 0, (res.stdout + res.stderr).strip()
        except FileNotFoundError as e:
            ferramenta = e.args[0] if e.args else (cfg.get("compile") or cfg.get("cmd"))[0]
            return False, f"Ferramenta '{ferramenta}' nao encontrada no PATH do sistema."
        except Exception as e:
            return False, str(e)
        finally:
            temp_file.unlink(missing_ok=True)
            exe_cobol.unlink(missing_ok=True)

'''

ANTIGO_BOOT = """    # --- DETECCAO DE RUNTIMES POLIGLOTAS ---
    import shutil as _sh
    _bins = {"python": sys.executable, "js": "node", "go": "go", "ruby": "ruby", "cobol": "cobc"}
    _ativos = [k for k, v in _bins.items() if (Path(v).exists() if k == "python" else _sh.which(v))]
    print(f"Runtimes Poliglotas ativos: {', '.join(_ativos)}")
    # ----------------------------------------"""

NOVO_BOOT = """    # --- DETECCAO DE RUNTIMES POLIGLOTAS ---
    import shutil as _sh
    _bins = {
        "python": sys.executable, "js": "node", "ts": "tsc", "tsx": "tsx",
        "html": "built-in", "css": "built-in", "go": "go", "ruby": "ruby", "cobol": "cobc",
    }
    _ativos = [
        k for k, v in _bins.items()
        if v == "built-in" or (Path(v).exists() if k == "python" else _sh.which(v))
    ]
    print(f"Runtimes Poliglotas ativos: {', '.join(_ativos)}")
    # ----------------------------------------"""

AJUDA_ANTIGA = "  /exec <python|js|go|ruby|cobol>     -> Executa codigo direto no sandbox poliglota"
AJUDA_NOVA   = "  /exec <py|js|ts|tsx|html|css|go..>  -> Executa/valida codigo no sandbox poliglota"


def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        sys.exit(1)

    src = ALVO.read_text(encoding="utf-8")

    padrao = r"[ \t]*def _executar_em_sandbox_dinamico\(.*?(?=[ \t]*def processar_pedido\(self)"
    if not re.search(padrao, src, flags=re.DOTALL):
        print("[-] Metodo _executar_em_sandbox_dinamico nao encontrado.")
        sys.exit(1)
    if ANTIGO_BOOT not in src or AJUDA_ANTIGA not in src:
        print("[-] Ancora de boot ou ajuda nao encontrada.")
        sys.exit(1)

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = bkp_dir / f"{ALVO.stem}_pre_fe_{ts}.py"
    shutil.copy2(ALVO, bkp)
    print(f"[+] Backup salvo em: {bkp}")

    novo_src = re.sub(padrao, lambda _: NOVO_METODO_POLIGLOTA, src, count=1, flags=re.DOTALL)
    novo_src = novo_src.replace(ANTIGO_BOOT, NOVO_BOOT, 1)
    novo_src = novo_src.replace(AJUDA_ANTIGA, AJUDA_NOVA, 1)

    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Front-End (TS, TSX/JSX, HTML, CSS) integrado e validado via ast.parse()!")


if __name__ == "__main__":
    main()