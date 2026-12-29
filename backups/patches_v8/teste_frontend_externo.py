# -*- coding: utf-8 -*-
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path


class ValidadorHTMLSimples(HTMLParser):
    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self):
        super().__init__()
        self.pilha = []
        self.erros = []
        self.scripts = []
        self._em_script = False
        self._script_buf = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t == "script":
            self._em_script = True
            self._script_buf = []
        if t not in self.VOID_TAGS:
            self.pilha.append((t, self.getpos()[0]))

    def handle_endtag(self, tag):
        t = tag.lower()
        if t == "script" and self._em_script:
            self._em_script = False
            self.scripts.append("".join(self._script_buf))
        if t in self.VOID_TAGS:
            return
        if not self.pilha:
            self.erros.append(f"Tag de fechamento </{t}> sem abertura (linha {self.getpos()[0]})")
            return
        topo, ln = self.pilha[-1]
        if topo == t:
            self.pilha.pop()
        else:
            self.erros.append(f"Esperado </{topo}> (aberto na linha {ln}), encontrado </{t}> (linha {self.getpos()[0]})")

    def handle_data(self, data):
        if self._em_script:
            self._script_buf.append(data)

    def finalizar(self):
        for tag, ln in reversed(self.pilha):
            self.erros.append(f"Tag <{tag}> aberta na linha {ln} nao foi fechada")
        return self.erros


def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except Exception as e:
        return False, str(e)


def main():
    print("=" * 70)
    print("AUDITORIA FRONT-END EMPIRICA (SEM ALTERAR O CHAT MEA)")
    print("=" * 70)

    # 1. Ferramentas Front-End no PATH
    ferramentas = ["node", "npm", "npx", "tsc", "tsx", "esbuild", "vite", "eslint"]
    print("\n[1] Ferramentas no PATH:")
    achados = {}
    for f in ferramentas:
        p = shutil.which(f)
        achados[f] = p
        if p:
            ok, ver = run_cmd([p, "--version"]) if f != "npx" else (True, "disponivel")
            print(f"  + {f:8}: {ver if ok else 'erro'} ({p})")
        else:
            print(f"  - {f:8}: nao encontrado")

    # 2. Teste TypeScript nativo no Node
    print("\n[2] Teste TypeScript via Node:")
    if achados.get("node"):
        ts_file = Path("_tmp_test_fe.ts")
        ts_file.write_text('const n: number = 42; console.log("TS_OK:" + n);\n', encoding="utf-8")
        try:
            for label, args in [
                ("node direto", [achados["node"], str(ts_file)]),
                ("node --experimental-strip-types", [achados["node"], "--experimental-strip-types", str(ts_file)]),
            ]:
                ok, out = run_cmd(args)
                print(f"  - {label:32}: {'PASSOU' if ok else 'FALHOU'} | {out!r}")
        finally:
            ts_file.unlink(missing_ok=True)

    # 3. Teste validador HTML + JS inline (node --check)
    print("\n[3] Teste Validador HTML + <script> inline:")
    html_sample = """<!DOCTYPE html>
<html>
<head><title>MEA</title></head>
<body>
  <div id="app">OK</div>
  <script>
    const total = [1, 2, 3].reduce((a, b) => a + b, 0);
    console.log(total);
  </script>
</body>
</html>"""
    val = ValidadorHTMLSimples()
    val.feed(html_sample)
    erros_html = val.finalizar()
    print(f"  - Erros estruturais HTML: {len(erros_html)}")
    if achados.get("node") and val.scripts:
        js_tmp = Path("_tmp_inline.js")
        js_tmp.write_text(val.scripts[0], encoding="utf-8")
        try:
            ok, out = run_cmd([achados["node"], "--check", str(js_tmp)])
            print(f"  - Sintaxe JS inline (node --check): {'PASSOU' if ok else 'FALHOU'} {out}")
        finally:
            js_tmp.unlink(missing_ok=True)

    # 4. Inspecao das pastas locais do cofre
    print("\n[4] Conteudo de meu_cofre_mea e pastas locais:")
    for pasta in [Path("meu_cofre_mea"), Path("templates"), Path("static"), Path("public")]:
        if pasta.exists():
            subs = [x.name for x in list(pasta.iterdir())[:15]]
            print(f"  + {pasta}: {subs}")
        else:
            print(f"  - {pasta}: nao existe aqui")


if __name__ == "__main__":
    main()