# -*- coding: utf-8 -*-
"""
ADAPTADOR OFICIAL: QuixBugs Benchmark (jkoppel/QuixBugs) x MEABugSurgeon v4.2 (Zero-LLM)
Isola plugins globais do pytest (PYTEST_DISABLE_PLUGIN_AUTOLOAD=1) e copia json_testcases/conftest.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"


def curar_com_pytest(cirurgiao: MEABugSurgeon, pasta_trabalho: Path, prog_name: str, test_file: str, max_tentativas: int = 8) -> dict:
    """Executa o loop atômico da MEA v4.2 usando o pytest oficial do QuixBugs como oráculo."""
    t0 = time.perf_counter()
    prog_path = pasta_trabalho / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")
    historico = []

    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"

    for tent in range(1, max_tentativas + 1):
        try:
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
                cwd=str(pasta_trabalho),
                env=env_limpo,
                capture_output=True,
                text=True,
                timeout=5.0
            )
        except subprocess.TimeoutExpired:
            prog_path.write_text(orig_code, encoding="utf-8")
            return {"status": "TIMEOUT", "ms": round((time.perf_counter() - t0) * 1000, 2), "historico": historico}

        if proc.returncode == 0:
            return {
                "status": "CURADO",
                "tentativas": tent - 1,
                "ms": round((time.perf_counter() - t0) * 1000, 2),
                "historico": historico,
            }

        saida = proc.stdout + "\n" + proc.stderr
        padrao = rf'{re.escape(prog_name)}\.py:(\d+):'
        matches = re.findall(padrao, saida)
        err_match = re.findall(r'^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$', saida, flags=re.MULTILINE)

        if not matches or not err_match:
            prog_path.write_text(orig_code, encoding="utf-8")
            tipo_erro = err_match[-1].split(":")[0] if err_match else "AssertionError"
            return {"status": "ABSTEVE_ROLLBACK", "motivo": tipo_erro, "ms": round((time.perf_counter() - t0) * 1000, 2), "historico": historico}

        ln_alvo = int(matches[-1])
        err_line = err_match[-1].strip()
        cod_atual = prog_path.read_text(encoding="utf-8-sig")

        novo_cod, diag = cirurgiao._curar_extremo_ast(cod_atual, err_line, ln_alvo)
        if not diag:
            exc_obj = cirurgiao._instanciar_excecao(err_line)
            if exc_obj:
                novo_cod, diag = cirurgiao._curar_runtime_ast(cod_atual, exc_obj, ln_alvo, {})

        if not diag or novo_cod == cod_atual:
            prog_path.write_text(orig_code, encoding="utf-8")
            return {"status": "ABSTEVE_ROLLBACK", "motivo": err_line[:45], "ms": round((time.perf_counter() - t0) * 1000, 2), "historico": historico}

        prog_path.write_text(novo_cod, encoding="utf-8")
        historico.append(f"T{tent} L{ln_alvo}: {diag}")

    prog_path.write_text(orig_code, encoding="utf-8")
    return {"status": "ABSTEVE_ROLLBACK", "motivo": "Max tentativas", "ms": round((time.perf_counter() - t0) * 1000, 2), "historico": historico}


def rodar_quixbugs():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada. Rode o git clone primeiro!")
        return

    print("=" * 92)
    print("🏛️ BENCHMARK OFICIAL: QuixBugs (40 Programas Python) x MEABugSurgeon v4.2 (Zero-LLM)")
    print("=" * 92)

    cirurgiao = MEABugSurgeon()
    testes = sorted(TESTS_DIR.glob("test_*.py"))

    curados = 0
    absteve = 0
    timeouts = 0
    ja_passavam = 0
    detalhes_curados = []

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix"
        # Copia o repositório completo (conftest.py, load_testdata.py, json_testcases, etc.)
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for tf in testes:
            prog_name = tf.stem.replace("test_", "", 1)
            prog_file = pasta_tmp / "python_programs" / f"{prog_name}.py"
            if not prog_file.exists():
                continue

            rel_test = f"python_testcases/{tf.name}"
            res = curar_com_pytest(cirurgiao, pasta_tmp, prog_name, rel_test)
            st = res["status"]

            if st == "CURADO":
                if res["tentativas"] == 0:
                    ja_passavam += 1
                    print(f"[{prog_name:<24}] ⚪ PASS_INIT | Já passava sem bug")
                else:
                    curados += 1
                    detalhes_curados.append((prog_name, res["ms"], res["historico"]))
                    print(f"[{prog_name:<24}] ✅ CURADO    | {res['ms']:6.2f} ms | {res['historico']}")
            elif st == "TIMEOUT":
                timeouts += 1
                print(f"[{prog_name:<24}] ⏱️ TIMEOUT   | Loop infinito algorítmico (Rollback OK)")
            else:
                absteve += 1
                print(f"[{prog_name:<24}] 🛡️ ABSTEVE   | {res.get('motivo', '')} (Rollback Atômico OK)")

    total_com_falha = curados + absteve + timeouts
    print("\n" + "=" * 92)
    print("📊 RESULTADO OFICIAL QUIXBUGS (ZERO-LLM)")
    print("=" * 92)
    print(f"📦 Total de Programas Avaliados:            {total_com_falha + ja_passavam}")
    print(f"✅ Curados 100% pelo MEABugSurgeon v4.2:    {curados}/{total_com_falha} ({(curados/max(1,total_com_falha))*100:.1f}%)")
    print(f"🛡️ Abstenções Seguras (Erros Lógicos/Pure): {absteve}/{total_com_falha} (0% de regressão/alucinação)")
    print(f"⏱️ Loops Infinitos Protegidos por Timeout:  {timeouts}/{total_com_falha}")
    if detalhes_curados:
        print("\n🏆 CASOS OFICIAIS RESOLVIDOS EM MILISSEGUNDOS:")
        for p, ms, hist in detalhes_curados:
            print(f"   • {p:<20} ({ms} ms) -> {hist}")
    print("=" * 92)


if __name__ == "__main__":
    rodar_quixbugs()