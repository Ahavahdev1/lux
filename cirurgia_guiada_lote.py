# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA CIRURGIA GUIADA EM LOTE (HUMANEVALFIX - CASOS RESTANTES)
 Aplica a técnica de contraexemplo cirúrgico e contenção de escopo em lote.
 Toda solução aprovada no pytest tem sua regra mínima destilada no cofre.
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
from mea.distiller import DestiladorAST, _par_minimo
import run_humanevalfix_heldout as hef

MODELO = "qwen2.5-coder:1.5b"
PATCHES_DIR = Path("_patches_hef_v3_blind164")
TIMEOUT_PYTEST = 6.0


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
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
            return dados.get("response", "")
    except Exception as e:
        print(f"      [AVISO OLLAMA] Erro na requisição: {e}")
        return ""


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
            timeout=TIMEOUT_PYTEST,
        )
        saida = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, saida
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"


def dissecar_falha_pytest(saida_pytest: str) -> dict:
    linhas = saida_pytest.splitlines()
    assert_linha = ""
    detalhes = []
    tipo_erro = "AssertionError"

    for ln in linhas:
        ln_s = ln.strip()
        if ln_s.startswith(">") and "assert" in ln_s:
            assert_linha = ln_s
        elif ln_s.startswith("E "):
            detalhes.append(ln_s[2:])
            if "Error" in ln_s or "Exception" in ln_s:
                tipo_erro = ln_s.split(":")[0].replace("E ", "").strip()

    detalhe_str = "\n".join(detalhes[-3:]) if detalhes else saida_pytest[-300:]
    return {
        "tipo": tipo_erro,
        "assert": assert_linha,
        "detalhe": detalhe_str,
    }


def main():
    print("=" * 105)
    print(f"🔬 MEA: CIRURGIA GUIADA EM LOTE COM CONTRAEXEMPLO CIRÚRGICO ({MODELO})")
    print(f"   Destino dos patches: {PATCHES_DIR.resolve()}")
    print("=" * 105)

    todos = hef.preparar_dataset()
    cirurgiao = MEABugSurgeon()
    destilador = DestiladorAST()
    regras_iniciais = len(destilador.padroes)

    ja_resolvidos = {
        p.stem.replace("_fixed", "")
        for p in PATCHES_DIR.glob("*.diff")
    }

    faltantes = [m for m in todos if m["mod"] not in ja_resolvidos]
    print(f"📊 Status Atual: {len(ja_resolvidos)}/164 aprovados | {len(faltantes)} restantes para cirurgia.\n")

    if not faltantes:
        print("Todos os 164 casos já estão resolvidos!")
        return

    recuperados = 0
    t_global = time.perf_counter()

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "cirurgia_lote"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for idx, m in enumerate(faltantes, 1):
            mod = m["mod"]
            task_id = m["task_id"]
            entry = m["entry"]
            bt = m["bug_type"]

            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            _, saida_inicial = rodar_pytest(pasta_tmp, test_rel)
            info = dissecar_falha_pytest(saida_inicial)

            print(f"[{idx:02d}/{len(faltantes)}] {task_id:<12} | {entry:<24} | {info['tipo']:<16}", end="", flush=True)

            curado = False
            feedback = ""
            t0 = time.perf_counter()

            for tent in range(1, 3):
                prompt = (
                    f"You are a specialized software verification engineer.\n"
                    f"Fix the bug in the function `{entry}` so it passes the pytest assertion.\n\n"
                    f"CURRENT CODE:\n```python\n{orig_code}\n```\n\n"
                    f"FAILED PYTEST ASSERTION (COUNTEREXAMPLE):\n"
                    f"Assert: {info['assert']}\n"
                    f"Trace: {info['detalhe']}\n"
                    f"{feedback}\n\n"
                    f"STRICT INSTRUCTIONS:\n"
                    f"1. Change ONLY the specific line or operator causing this assertion to fail.\n"
                    f"2. Keep the rest of the algorithm, variable names, and loop structures intact!\n"
                    f"3. Do NOT rewrite the entire function from scratch.\n"
                    f"Return ONLY the complete corrected Python code in a single ```python block."
                )

                resp = chamar_ollama(prompt)
                cand = extrair_bloco_codigo(resp)
                if not cand:
                    continue

                # 1. Higienização sintática
                cand_curado, _, _, _ = cirurgiao.curar_codigo_iterativo(cand, max_iter=3, syntax_only=True)
                prog_path.write_text(cand_curado, encoding="utf-8")

                # 2. Gatekeeper Pytest
                ok, saida_tent = rodar_pytest(pasta_tmp, test_rel)
                if ok:
                    curado = True
                    recuperados += 1
                    ms = round((time.perf_counter() - t0) * 1000, 1)

                    # 3. Destila a regra mínima na AST
                    regra_str = ""
                    try:
                        sa, sb = _par_minimo(ast.parse(orig_code), ast.parse(cand_curado))
                        a_txt = ast.unparse(sa).replace("\n", " ")[:50]
                        b_txt = ast.unparse(sb).replace("\n", " ")[:50]
                        diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ ... @@\n- {a_txt}\n+ {b_txt}\n"
                        regra = destilador.destilar_e_salvar(orig_code, cand_curado, origem=f"cirurgia:{MODELO}")
                        if regra:
                            regra_str = f" | Regra: `{a_txt}` -> `{b_txt}`"
                    except Exception:
                        diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ full @@\n"

                    # 4. Salva patch verificado
                    (PATCHES_DIR / f"{mod}_fixed.py").write_text(cand_curado, encoding="utf-8")
                    (PATCHES_DIR / f"{mod}.diff").write_text(diff_txt, encoding="utf-8")

                    print(f" -> ✅ APROVADO (T{tent} | {ms} ms){regra_str}", flush=True)
                    break
                else:
                    info_tent = dissecar_falha_pytest(saida_tent)
                    feedback = f"\nYour attempt failed:\nAssert: {info_tent['assert']}\nTrace: {info_tent['detalhe']}\nAdjust only the offending line."

            if not curado:
                prog_path.write_text(orig_code, encoding="utf-8")
                print(" -> ❌ REJEITADO", flush=True)

    tempo_total = round(time.perf_counter() - t_global, 1)
    total_final = len(ja_resolvidos) + recuperados
    novas_regras = len(destilador.padroes) - regras_iniciais

    print("\n" + "=" * 105)
    print("🏆 RESULTADO DA CIRURGIA GUIADA EM LOTE (HUMANEVALFIX 164)")
    print("=" * 105)
    print(f"Tempo Total                    : {tempo_total} s")
    print(f"Base Anterior Aprovada         : {len(ja_resolvidos)}/164 ({len(ja_resolvidos)/164*100:.1f}%)")
    print(f"Casos Novos Recuperados        : +{recuperados}")
    print(f"NOVO PLACAR TOTAL PYTEST       : {total_final}/164 ({total_final/164*100:.1f}%)")
    print(f"Novas Regras Destiladas no Cofre: +{novas_regras} (Total agora: {len(destilador.padroes)})")
    print("=" * 105)


if __name__ == "__main__":
    main()