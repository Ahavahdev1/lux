# -*- coding: utf-8 -*-
"""
AUDITORIA DIFERENCIAL REAL: PATCHES MEA vs. GABARITO OFICIAL (VIA PYTEST OFICIAL)
Compara se o patch gerado pela MEA passa exatamente na suite de testes oficial do QuixBugs.
"""

import ast
import difflib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PATCHES_DIR = Path("_patches_gerados")
CORRECT_DIR = Path("_bench_quixbugs/correct_python_programs")
QUIX_DIR = Path("_bench_quixbugs")


def normalizar_ast(codigo: str) -> str:
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return codigo.strip()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            if (node.body and isinstance(node.body[0], ast.Expr) and
                    isinstance(node.body[0].value, ast.Constant) and
                    isinstance(node.body[0].value.value, str)):
                node.body.pop(0)
    return ast.unparse(tree).strip()


def rodar_pytest_subprocesso(pasta: Path, test_file: str, timeout_s: float = 6.0) -> tuple[bool, str, bool]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta), env=env_limpo, capture_output=True, text=True, timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip(), False
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT", True


def main():
    if not PATCHES_DIR.exists() or not CORRECT_DIR.exists():
        print("❌ Pastas _patches_gerados ou correct_python_programs nao encontradas.")
        return

    diffs = sorted(PATCHES_DIR.glob("*.diff"))
    if not diffs:
        print("❌ Nenhum patch encontrado em _patches_gerados/.")
        return

    print("=" * 115)
    print(f"AUDITORIA DIFERENCIAL DE EQUIVALENCIA COM O GABARITO ({len(diffs)} PATCHES)")
    print("=" * 115, flush=True)

    identicos = 0
    equivalentes_funcionais = 0
    divergentes_reais = 0
    sem_gabarito = 0

    with tempfile.TemporaryDirectory() as tmp:
        for df in diffs:
            prog = df.stem
            fixed_py = PATCHES_DIR / f"{prog}_fixed.py"
            correct_py = CORRECT_DIR / f"{prog}.py"
            test_file_rel = f"python_testcases/test_{prog}.py"

            if not correct_py.exists():
                print(f"[{prog:<25}] ⚠️ Sem gabarito em correct_python_programs/")
                sem_gabarito += 1
                continue

            # 1. Checagem de AST identica ou equivalente ao gabarito oficial
            code_fix = fixed_py.read_text(encoding="utf-8")
            code_gab = correct_py.read_text(encoding="utf-8-sig")

            if normalizar_ast(code_fix) == normalizar_ast(code_gab):
                identicos += 1
                print(f"[{prog:<25}] [GENUINO IDENTICO]    | AST perfeitamente igual ao gabarito oficial")
                continue

            # 2. Teste Diferencial via Subprocesso Pytest substituindo o programa pelo patch da MEA
            passou_com_patch = False
            with tempfile.TemporaryDirectory() as sub_tmp:
                sub_p = Path(sub_tmp) / "quix_sub"
                shutil.copytree(QUIX_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))
                
                # Substitui pelo arquivo corrigido pela MEA
                (sub_p / "python_programs" / f"{prog}.py").write_text(code_fix, encoding="utf-8")
                
                if rodar_pytest_subprocesso(sub_p, test_file_rel, timeout_s=5.0)[0]:
                    passou_com_patch = True

            if passou_com_patch:
                equivalentes_funcionais += 1
                print(f"[{prog:<25}] [GENUINO EQUIVALENTE]  | Sintaxe alternativa, mas passa 100% na suite oficial!")
            else:
                divergentes_reais += 1
                print(f"[{prog:<25}] [DIVERGENTE REAL]       | Falhou na validacao diferencial estrita")

    total_genuinos = identicos + equivalentes_funcionais
    total_avaliados = len(diffs)

    print("\n" + "=" * 115)
    print("RESULTADO CONSOLIDADO DA AUDITORIA DIFERENCIAL (VIA PYTEST OFICIAL)")
    print("=" * 115)
    print(f"Total de Patches Genuinos Comprovados: {total_genuinos}/{total_avaliados} ({(total_genuinos/max(1,total_avaliados))*100:.1f}%)")
    print(f"   ├── Identicos na AST ao Gabarito    : {identicos}")
    print(f"   └── Equivalentes Funcionais (Pytest): {equivalentes_funcionais} (Logica correta verificada!)")
    print(f"Patches Divergentes / Rejeitados     : {divergentes_reais}")
    print("=" * 115)


if __name__ == "__main__":
    main()