# -*- coding: utf-8 -*-
import shutil
import subprocess
from pathlib import Path


def run_tool(name, args):
    exe = shutil.which(name)
    if not exe:
        return False, f"'{name}' nao encontrado"
    r = subprocess.run([exe] + args, capture_output=True, text=True, timeout=15)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def validar_css_basico(css: str) -> tuple[bool, str]:
    # Remove comentarios /* ... */ e strings antes de validar chaves
    import re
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


def main():
    print("=" * 70)
    print("AUDITORIA AVANCADA: TSC v7 + TSX + CSS + COFRE/linguagem")
    print("=" * 70)

    # 1. Pasta linguagem
    ling = Path("meu_cofre_mea/linguagem")
    print("\n[1] Conteudo de meu_cofre_mea/linguagem:")
    if ling.exists():
        print(" ", [p.name for p in list(ling.iterdir())[:30]])
    else:
        print("  (nao existe)")

    # 2. tsc --noEmit (valido vs erro de tipo)
    print("\n[2] Teste tsc --noEmit:")
    ts_ok = Path("_tmp_ok.ts")
    ts_bad = Path("_tmp_bad.ts")
    ts_ok.write_text("const soma = (a: number, b: number): number => a + b;\nconsole.log(soma(2, 3));\n", encoding="utf-8")
    ts_bad.write_text('const x: number = "nao_sou_numero";\n', encoding="utf-8")
    try:
        ok1, out1 = run_tool("tsc", ["--noEmit", "--target", "ES2022", str(ts_ok)])
        ok2, out2 = run_tool("tsc", ["--noEmit", "--target", "ES2022", str(ts_bad)])
        print(f"  - TS valido  : {'PASSOU' if ok1 else 'FALHOU'} | {out1!r}")
        print(f"  - TS invalido: {'BARROU (esperado)' if not ok2 else 'NAO BARROU'} | {out2[:140]!r}")
    finally:
        ts_ok.unlink(missing_ok=True)
        ts_bad.unlink(missing_ok=True)

    # 3. tsx com JSX simples (sem React instalado)
    print("\n[3] Teste tsx com JSX:")
    tsx_file = Path("_tmp_comp.tsx")
    tsx_file.write_text(
        'const h = (tag: string, _props: any, ...children: any[]) => `<${tag}>${children.join("")}</${tag}>`;\n'
        '/** @jsx h */\n'
        'const App = () => <div id="mea">Front-End OK</div>;\n'
        'console.log(App());\n',
        encoding="utf-8",
    )
    try:
        ok_tsx, out_tsx = run_tool("tsx", [str(tsx_file)])
        print(f"  - TSX via tsx: {'PASSOU' if ok_tsx else 'FALHOU'} | {out_tsx!r}")
    finally:
        tsx_file.unlink(missing_ok=True)

    # 4. CSS deterministico
    print("\n[4] Teste Validador CSS:")
    print("  - CSS valido  :", validar_css_basico("body { color: #fff; background: #111; }"))
    print("  - CSS quebrado:", validar_css_basico("body { color: #fff;"))


if __name__ == "__main__":
    main()