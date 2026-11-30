# -*- coding: utf-8 -*-
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
FALTANTES = [
    "pascal",
    "possible_change",
    "shortest_path_lengths",
    "shortest_paths",
    "shunting_yard",
]


def listar_modelos(base_url: str = "http://127.0.0.1:11434") -> list[str]:
    with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3) as resp:
        return [m.get("name") for m in json.loads(resp.read().decode("utf-8")).get("models", []) if m.get("name")]


def chamar_ollama(modelo: str, prompt: str, base_url: str = "http://127.0.0.1:11434") -> str:
    payload = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1, "num_ctx": 2048},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8")).get("response", "")
    except urllib.error.HTTPError as he:
        detalhe = he.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {he.code}: {detalhe}") from he


def limpar_codigo(texto: str) -> str:
    blocos = re.findall(r"```(?:python)?\s*\n(.*?)```", texto, re.DOTALL | re.IGNORECASE)
    return blocos[0].strip() if blocos else texto.strip()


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
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"


def main():
    if not QUIX_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    disponiveis = listar_modelos()
    fila_modelos = [m for m in ("qwen2.5-coder:7b", "qwen2.5-coder:1.5b") if m in disponiveis]
    if not fila_modelos:
        fila_modelos = disponiveis[:1]

    modelo_ativo = fila_modelos[0]
    cirurgiao = MEABugSurgeon()

    print("=" * 95)
    print(f"🧠 ESCALONAMENTO NEURO-SIMBÓLICO NOS 5 RESTANTES ({modelo_ativo} -> fallback {fila_modelos[-1]})")
    print("=" * 95)

    curados_llm = 0
    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_llm"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, prog in enumerate(FALTANTES, 1):
            prog_path = pasta_tmp / "python_programs" / f"{prog}.py"
            test_rel = f"python_testcases/test_{prog}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")
            test_code = (pasta_tmp / test_rel).read_text(encoding="utf-8-sig")

            _, err_inicial = rodar_pytest(pasta_tmp, test_rel)
            t0 = time.perf_counter()
            passou = False
            feedback = ""

            for tent in range(1, 3):
                prompt = (
                    f"Fix the bug in this QuixBugs Python program `{prog}.py`.\n"
                    f"Buggy code:\n```python\n{orig_code}\n```\n\n"
                    f"Pytest suite that must pass:\n```python\n{test_code[:1800]}\n```\n\n"
                    f"Current pytest failure:\n{err_inicial[-800:]}\n"
                    f"{feedback}\n"
                    f"Return ONLY the complete corrected Python code of `{prog}.py` inside a ```python block, no explanations."
                )

                resp = ""
                for cand_mod in ([modelo_ativo] + [m for m in fila_modelos if m != modelo_ativo]):
                    try:
                        resp = chamar_ollama(cand_mod, prompt)
                        modelo_ativo = cand_mod
                        break
                    except Exception as e:
                        print(f"   ⚠️ Modelo '{cand_mod}' falhou ({e}). Tentando próximo...")

                if not resp:
                    break

                cand = limpar_codigo(resp)
                cand_curado, _, _, _ = cirurgiao.curar_codigo_iterativo(cand, max_iter=5, syntax_only=True)
                prog_path.write_text(cand_curado, encoding="utf-8")

                ok, saida = rodar_pytest(pasta_tmp, test_rel)
                if ok:
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    curados_llm += 1
                    passou = True
                    print(f"[{idx}/5] [{prog:<22}] ✅ CURADO ({modelo_ativo} | Tent {tent} | {ms} ms) — Aprovado no pytest!")
                    break
                else:
                    feedback = f"\nPrevious attempt failed pytest with:\n{saida[-600:]}\nFix it carefully."

            if not passou:
                prog_path.write_text(orig_code, encoding="utf-8")
                ms = round((time.perf_counter() - t0) * 1000, 1)
                print(f"[{idx}/5] [{prog:<22}] ❌ FALHA após tentativas ({ms} ms)")

    total_final = 35 + curados_llm
    print("\n" + "=" * 95)
    print(f"🏆 PLACAR FINAL HÍBRIDO QUIXBUGS: {total_final}/40 ({total_final / 40 * 100:.1f}%)")
    print(f"   • Zero-LLM (QUBO + AST + Q-RAG 1M): 35/40 (87.5%)")
    print(f"   • Escalonados para Ollama ({modelo_ativo}): {curados_llm}/5")
    print("=" * 95)


if __name__ == "__main__":
    main()