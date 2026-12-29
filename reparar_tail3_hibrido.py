# -*- coding: utf-8 -*-
"""
==============================================================================
 REPARO HÍBRIDO DOS CASOS FINAIS COM VERIFICAÇÃO RIGOROSA MEA
 - Proposta: qwen2.5-coder:1.5b (Ollama local)
 - Validação: MEABugSurgeon + pytest subprocesso + DestiladorAST
==============================================================================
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
from mea.distiller import _par_minimo, _serializar_ast
import run_humanevalfix_heldout as hef

MODELO = "qwen2.5-coder:1.5b"
PATCHES_DESTINO = Path("_patches_hef_v3_blind164")


def chamar_ollama(prompt: str) -> str:
    payload = json.dumps({
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1, "num_ctx": 2048},
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        dados = json.loads(resp.read().decode("utf-8"))
        return dados.get("response", "")


def extrair_bloco_codigo(texto: str) -> str:
    blocos = re.findall(r"```(?:python)?\s*\n(.*?)```", texto, re.DOTALL | re.IGNORECASE)
    if blocos:
        return blocos[0].strip()
    return texto.strip()


def rodar_pytest(pasta: Path, test_rel: str) -> tuple[bool, str]:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_rel],
            cwd=str(pasta),
            env=env,
            capture_output=True,
            text=True,
            timeout=8.0,
        )
        saida = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, saida
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"


def main():
    print("=" * 95)
    print(f"MEA HÍBRIDA: REPARO DIRIGIDO A TESTES NOS CASOS 161, 162, 163 ({MODELO})")
    print("=" * 95)

    todos = hef.preparar_dataset()
    alvos = todos[161:164]  # hef_161 (solve), hef_162 (string_to_md5), hef_163 (generate_integers)
    cirurgiao = MEABugSurgeon()

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "hef_tail"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for m in alvos:
            mod = m["mod"]
            task_id = m["task_id"]
            entry = m["entry"]
            bt = m["bug_type"]

            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"

            orig_code = prog_path.read_text(encoding="utf-8-sig")
            test_code = (pasta_tmp / test_rel).read_text(encoding="utf-8-sig")

            _, err_inicial = rodar_pytest(pasta_tmp, test_rel)
            print(f"\n[ALVO] {task_id:<12} | {entry:<24} | Tipo: {bt}")

            curado = False
            feedback = ""
            t0 = time.perf_counter()

            for tent in range(1, 3):
                prompt = (
                    f"Fix the bug in the following Python function `{entry}`.\n"
                    f"BUGGY CODE:\n```python\n{orig_code}\n```\n\n"
                    f"PYTEST SUITE TO PASS:\n```python\n{test_code[:1500]}\n```\n\n"
                    f"PYTEST FAILURE:\n{err_inicial[-600:]}\n"
                    f"{feedback}\n"
                    f"Return ONLY the complete corrected Python code inside a single ```python block. No explanations."
                )

                resp = chamar_ollama(prompt)
                cand = extrair_bloco_codigo(resp)

                # 1. Filtro AST & Sintaxe MEA
                cand_curado, _, _, _ = cirurgiao.curar_codigo_iterativo(cand, max_iter=3, syntax_only=True)
                prog_path.write_text(cand_curado, encoding="utf-8")

                # 2. Execução Determinística Pytest
                ok, saida = rodar_pytest(pasta_tmp, test_rel)
                if ok:
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    curado = True
                    print(f"  ✅ APROVADO PELA MEA (Tentativa {tent} | {ms} ms)")

                    # 3. Extração da Regra Mínima e Salvamento do Patch
                    sa, sb = _par_minimo(ast.parse(orig_code), ast.parse(cand_curado))
                    a_txt = ast.unparse(sa).replace("\n", " ")[:80]
                    b_txt = ast.unparse(sb).replace("\n", " ")[:80]
                    print(f"  [REGRA DESTILADA]: `{a_txt}` -> `{b_txt}`")

                    # Salva artefato verificado no destino oficial
                    PATCHES_DESTINO.mkdir(parents=True, exist_ok=True)
                    (PATCHES_DESTINO / f"{mod}_fixed.py").write_text(cand_curado, encoding="utf-8")
                    diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ ... @@\n- {a_txt}\n+ {b_txt}\n"
                    (PATCHES_DESTINO / f"{mod}.diff").write_text(diff_txt, encoding="utf-8")
                    break
                else:
                    feedback = f"\nYour previous attempt failed pytest with:\n{saida[-400:]}\nFix it carefully."

            if not curado:
                prog_path.write_text(orig_code, encoding="utf-8")
                print("  ❌ MEA REJEITOU (Nenhuma proposta passou na suíte de testes)")

    print("\n" + "=" * 95)
    print("FIM DO REPARO DIRIGIDO MEA.")


if __name__ == "__main__":
    main()