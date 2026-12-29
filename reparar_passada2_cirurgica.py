# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA PASSADA 2: REPARO CIRÚRGICO GUIADO POR CONTRAEXEMPLO (CEGIS + SBFL)
 1. Disseca o erro do pytest (AssertionError / Exceptions / Inputs de quebra)
 2. Fase A: MEA tenta guarda determinística na AST sem LLM (ex: if not x: return None)
 3. Fase B: LLM recebe contraexemplo mastigado (Esperado vs Obtido)
 4. Validação formal em subprocesso isolado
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
from mea.distiller import _par_minimo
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
    """Extrai informações estruturadas da falha para guiar o reparo."""
    linhas = saida_pytest.splitlines()
    falha_assert = ""
    tipo_erro = "Erro de Execução"
    detalhes = []

    for ln in linhas:
        ln_s = ln.strip()
        if ln_s.startswith(">") and "assert" in ln_s:
            falha_assert = ln_s
        elif ln_s.startswith("E "):
            detalhes.append(ln_s[2:])
            if "Error" in ln_s or "Exception" in ln_s:
                tipo_erro = ln_s.split(":")[0].replace("E ", "").strip()

    info_contraexemplo = "\n".join(detalhes[-4:]) if detalhes else saida_pytest[-400:]
    return {
        "tipo_erro": tipo_erro,
        "assert_quebrado": falha_assert,
        "detalhes": info_contraexemplo,
    }


def tentar_guarda_deterministica(orig_code: str, prog_path: Path, test_rel: str, pasta_tmp: Path) -> str | None:
    """Fase A: MEA tenta inserir guarda de caso de borda na AST (sem LLM)."""
    try:
        tree = ast.parse(orig_code)
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef))
        if not fn.args.args:
            return None
        primeiro_arg = fn.args.args[0].arg

        # Candidatos determinísticos comuns em casos de borda
        guardas_candidatas = [
            f"if not {primeiro_arg}:\n    return None",
            f"if not {primeiro_arg}:\n    return []",
            f"if not {primeiro_arg}:\n    return ''",
            f"if not {primeiro_arg}:\n    return 0",
        ]

        for g in guardas_candidatas:
            g_ast = ast.parse(g).body[0]
            nova_tree = ast.parse(orig_code)
            fn_nova = next(n for n in nova_tree.body if isinstance(n, ast.FunctionDef))
            fn_nova.body.insert(0, g_ast)
            cand_cod = ast.unparse(nova_tree)

            prog_path.write_text(cand_cod, encoding="utf-8")
            ok, _ = rodar_pytest(pasta_tmp, test_rel)
            if ok:
                return cand_cod
    except Exception:
        pass
    finally:
        prog_path.write_text(orig_code, encoding="utf-8")
    return None


def main():
    print("=" * 105)
    print(f"🎯 MEA PASSADA 2: REPARO CIRÚRGICO GUIADO POR CONTRAEXEMPLOS PYTEST ({MODELO})")
    print(f"   Destino dos patches aprovados: {PATCHES_DIR.resolve()}")
    print("=" * 105)

    todos = hef.preparar_dataset()
    cirurgiao = MEABugSurgeon()
    PATCHES_DIR.mkdir(parents=True, exist_ok=True)

    ja_resolvidos = {
        p.stem.replace("_fixed", "")
        for p in PATCHES_DIR.glob("*.diff")
    }

    faltantes = [m for m in todos if m["mod"] not in ja_resolvidos]
    print(f"📊 Status Atual: {len(ja_resolvidos)}/164 já aprovados | {len(faltantes)} restantes para cirurgia.\n")

    if not faltantes:
        print("Todos os casos já estão resolvidos!")
        return

    recuperados_mea_pura = 0
    recuperados_hibrido = 0
    t_global_inicio = time.perf_counter()

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "hef_passada2"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for idx, m in enumerate(faltantes, 1):
            mod = m["mod"]
            task_id = m["task_id"]
            entry = m["entry"]
            bt = m["bug_type"]

            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"

            orig_code = prog_path.read_text(encoding="utf-8-sig")
            test_code = (pasta_tmp / test_rel).read_text(encoding="utf-8-sig")

            _, saida_inicial = rodar_pytest(pasta_tmp, test_rel)
            info_falha = dissecar_falha_pytest(saida_inicial)

            print(f"[{idx:02d}/{len(faltantes)}] {task_id:<12} | {entry:<24} | {info_falha['tipo_erro']:<18}", end="", flush=True)

            t0 = time.perf_counter()
            curado = False
            patch_vencedor = None
            origem_cura = ""

            # ------------------------------------------------------------------
            # FASE A: MEA Tenta Resolver Sozinha via Guarda AST Determinística
            # ------------------------------------------------------------------
            cura_deterministica = tentar_guarda_deterministica(orig_code, prog_path, test_rel, pasta_tmp)
            if cura_deterministica:
                curado = True
                patch_vencedor = cura_deterministica
                origem_cura = "MEA ZERO-LLM (Guarda AST)"
                recuperados_mea_pura += 1
                ms = round((time.perf_counter() - t0) * 1000, 1)
                print(f" -> ✅ APROVADO: {origem_cura} ({ms} ms)", flush=True)

            # ------------------------------------------------------------------
            # FASE B: Se não for guarda simples, LLM com Contraexemplo Cirúrgico
            # ------------------------------------------------------------------
            if not curado:
                feedback = ""
                for tent in range(1, 3):
                    prompt = (
                        f"You are a specialized software verification engineer.\n"
                        f"Fix the bug in the function `{entry}` so it passes the pytest assertion.\n\n"
                        f"CURRENT CODE:\n```python\n{orig_code}\n```\n\n"
                        f"DETERMINISTIC PYTEST FAILURE (CONTRAEXAMPLE):\n"
                        f"Failed Assertion: {info_falha['assert_quebrado']}\n"
                        f"Error Trace:\n{info_falha['detalhes']}\n"
                        f"{feedback}\n"
                        f"TASK: Make the minimal logical modification required to fix this counterexample without breaking other cases.\n"
                        f"Return ONLY the complete corrected Python code inside a single ```python block."
                    )

                    resp = chamar_ollama(prompt)
                    cand = extrair_bloco_codigo(resp)
                    if not cand:
                        continue

                    cand_curado, _, _, _ = cirurgiao.curar_codigo_iterativo(cand, max_iter=3, syntax_only=True)
                    prog_path.write_text(cand_curado, encoding="utf-8")

                    ok, saida_tentativa = rodar_pytest(pasta_tmp, test_rel)
                    if ok:
                        curado = True
                        patch_vencedor = cand_curado
                        origem_cura = f"MEA + {MODELO} (T{tent})"
                        recuperados_hibrido += 1
                        ms = round((time.perf_counter() - t0) * 1000, 1)
                        print(f" -> ✅ APROVADO: {origem_cura} ({ms} ms)", flush=True)
                        break
                    else:
                        info_tent = dissecar_falha_pytest(saida_tentativa)
                        feedback = f"\nYour fix still failed:\n{info_tent['assert_quebrado']}\n{info_tent['detalhes']}\nFix it specifically."

            # ------------------------------------------------------------------
            # SALVAMENTO DO PATCH APROVADO
            # ------------------------------------------------------------------
            if curado and patch_vencedor:
                try:
                    sa, sb = _par_minimo(ast.parse(orig_code), ast.parse(patch_vencedor))
                    a_txt = ast.unparse(sa).replace("\n", " ")[:60]
                    b_txt = ast.unparse(sb).replace("\n", " ")[:60]
                    diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ ... @@\n- {a_txt}\n+ {b_txt}\n"
                except Exception:
                    diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ full @@\n"

                (PATCHES_DIR / f"{mod}_fixed.py").write_text(patch_vencedor, encoding="utf-8")
                (PATCHES_DIR / f"{mod}.diff").write_text(diff_txt, encoding="utf-8")
            else:
                prog_path.write_text(orig_code, encoding="utf-8")
                print(" -> ❌ REJEITADO", flush=True)

    tempo_total = round(time.perf_counter() - t_global_inicio, 1)
    novos_totais = recuperados_mea_pura + recuperados_hibrido
    total_consolidado = len(ja_resolvidos) + novos_totais

    print("\n" + "=" * 105)
    print("🏆 PLACAR CONSOLIDADO APÓS PASSADA 2 (HUMANEVALFIX 164)")
    print("=" * 105)
    print(f"Tempo Total da Passada 2       : {tempo_total} s")
    print(f"Recuperados pela MEA Pura (AST): +{recuperados_mea_pura}")
    print(f"Recuperados via Contraexemplo  : +{recuperados_hibrido}")
    print(f"Base Anterior                  : {len(ja_resolvidos)}/164 ({len(ja_resolvidos)/164*100:.1f}%)")
    print(f"NOVO PLACAR TOTAL PYTEST       : {total_consolidado}/164 ({total_consolidado/164*100:.1f}%)")
    print("=" * 105)


if __name__ == "__main__":
    main()