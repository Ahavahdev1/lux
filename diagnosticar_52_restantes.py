# -*- coding: utf-8 -*-
"""
RAIO-X DAS FALHAS RESTANTES NO HUMANEVALFIX
Inspeciona o código original, o teste e o erro exato do pytest para os casos não resolvidos.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import run_humanevalfix_heldout as hef

PATCHES_DIR = Path("_patches_hef_v3_blind164")

def rodar_pytest(pasta: Path, test_rel: str) -> str:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_rel],
            cwd=str(pasta), env=env, capture_output=True, text=True, timeout=6.0
        )
        return (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT"

def main():
    todos = hef.preparar_dataset()
    ja_resolvidos = {p.stem.replace("_fixed", "") for p in PATCHES_DIR.glob("*.diff")}
    faltantes = [m for m in todos if m["mod"] not in ja_resolvidos]

    print("=" * 95)
    print(f"🔍 DIAGNÓSTICO PROFUNDO: {len(faltantes)} CASOS NÃO RESOLVIDOS")
    print("=" * 95)

    # Amostra cirúrgica dos casos mais importantes para inspecionarmos
    amostra_alvos = [
        "hef_019", # sort_numbers
        "hef_024", # largest_divisor
        "hef_044", # change_base
        "hef_068", # pluck
        "hef_077", # iscube
        "hef_084", # solve
        "hef_143", # words_in_sentence
        "hef_161", # solve (161)
        "hef_163", # generate_integers
    ]

    casos_para_ver = [m for m in faltantes if m["mod"] in amostra_alvos][:6]

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "diag"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for m in casos_para_ver:
            mod = m["mod"]
            task_id = m["task_id"]
            entry = m["entry"]
            bt = m["bug_type"]

            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"

            orig_code = prog_path.read_text(encoding="utf-8-sig")
            test_code = (pasta_tmp / test_rel).read_text(encoding="utf-8-sig")

            saida_erro = rodar_pytest(pasta_tmp, test_rel)

            print(f"\n{'#' * 90}")
            print(f"📌 CASO: {task_id} ({mod}) | Função: `{entry}` | Categoria: [{bt}]")
            print(f"{'#' * 90}")
            print(f"--- CÓDIGO ORIGINAL (BUGADO) ---\n{orig_code.strip()}")
            print(f"\n--- ERRO REAL NO PYTEST ---\n{saida_erro}")
            print(f"\n--- TESTES OFICIAIS (AMOSTRA) ---\n{test_code[:500]}...")

if __name__ == "__main__":
    main()