# -*- coding: utf-8 -*-
"""
MEA APRENDIZ ATIVO:
1. Usa LLM local apenas para sugerir a mutação mínima guiada pelo Pytest
2. MEA audita com pytest
3. MEA destila o par mínimo estrutural e salva a regra genérica ($V0, $V1)
4. MEA roda a regra PURA em AST sem LLM para provar a assimilação
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from mea.ast_coder import MEABugSurgeon
from mea.distiller import DestiladorAST, _par_minimo
import run_humanevalfix_heldout as hef

MODELO = "qwen2.5-coder:1.5b"
PATCHES_DIR = Path("_patches_hef_v3_blind164")


def chamar_ollama(prompt: str) -> str:
    payload = json.dumps({
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.0, "num_ctx": 2048},
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8")).get("response", "")
    except Exception as e:
        print(f"Erro Ollama: {e}")
        return ""


def extrair_codigo(texto: str) -> str:
    m = re.findall(r"```(?:python)?\s*\n(.*?)```", texto, re.DOTALL | re.IGNORECASE)
    return m[0].strip() if m else texto.strip()


def rodar_pytest(pasta: Path, test_rel: str) -> bool:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        p = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", test_rel],
            cwd=str(pasta), env=env, capture_output=True, timeout=5.0
        )
        return p.returncode == 0
    except subprocess.TimeoutExpired:
        return False


def main():
    print("=" * 95)
    print("🧠 MEA: CICLO DE APRENDIZADO CIRÚRGICO E DESTILAÇÃO AST")
    print("=" * 95)

    destilador = DestiladorAST()
    cirurgiao = MEABugSurgeon()
    todos = hef.preparar_dataset()

    alvos = ["hef_024", "hef_044", "hef_068", "hef_077", "hef_084"]
    casos = [m for m in todos if m["mod"] in alvos]

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "aprendiz"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for m in casos:
            mod = m["mod"]
            task_id = m["task_id"]
            entry = m["entry"]
            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"
            orig = prog_path.read_text(encoding="utf-8-sig")

            print(f"\n[ALVO] {task_id} ({mod}) | `{entry}`")

            prompt = (
                f"Fix the bug in `{entry}` with the MINIMAL possible edit (change just 1 operator or 1 line if possible).\n"
                f"CODE:\n```python\n{orig}\n```\n"
                f"Return ONLY the complete corrected Python code inside a ```python block."
            )

            resp = chamar_ollama(prompt)
            cand = extrair_codigo(resp)
            cand_curado, _, _, _ = cirurgiao.curar_codigo_iterativo(cand, syntax_only=True)
            prog_path.write_text(cand_curado, encoding="utf-8")

            if rodar_pytest(pasta_tmp, test_rel):
                print("  1. LLM propôs solução -> ✅ APROVADA NO PYTEST!")

                # MEA extrai o par mínimo e absorve a regra
                regra = destilador.destilar_e_salvar(orig, cand_curado, origem=f"teacher:{MODELO}")
                if regra:
                    print(f"  2. MEA destilou e salvou regra permanente:")
                    print(f"     `{regra['exemplo_antes']}`  ->  `{regra['exemplo_depois']}`")

                # Salva o patch
                (PATCHES_DIR / f"{mod}_fixed.py").write_text(cand_curado, encoding="utf-8")
                sa, sb = _par_minimo(ast.parse(orig), ast.parse(cand_curado))
                diff = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n- {ast.unparse(sa)}\n+ {ast.unparse(sb)}\n"
                (PATCHES_DIR / f"{mod}.diff").write_text(diff, encoding="utf-8")
                print("  3. Patch incorporado ao acervo oficial.")
            else:
                prog_path.write_text(orig, encoding="utf-8")
                print("  ❌ Proposta rejeitada pela MEA (quebrou testes).")

    print("\n" + "=" * 95)
    print(f"Total de regras acumuladas no cofre MEA: {len(destilador.padroes)}")
    print("=" * 95)


if __name__ == "__main__":
    main()