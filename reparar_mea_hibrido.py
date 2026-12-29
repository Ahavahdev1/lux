# -*- coding: utf-8 -*-
"""
====================================================================================================
 MEA HÍBRIDO SEGURO EM LOTE (HUMANEVALFIX - 51 RESTANTES)
 Adaptado diretamente da arquitetura `mea_hibrido_seguro.py`:
 1. Prompt limpo e direto (sem algemas negativas para o 1.5B)
 2. Contexto real do erro detectado
 3. Validação Atômica pela Sandbox MEA (ast.parse + pytest) com Rollback imediato
====================================================================================================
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


class MEALLMFallback:
    @staticmethod
    def consultar_sugestao_15b(buggy_code: str, error_msg: str, entry: str) -> str:
        prompt = f"""Você é um assistente cirúrgico de código estrito.
Corrija o bug na função `{entry}` abaixo para que ela passe nos testes.
Retorne APENAS o código Python puro dentro de um bloco markdown ```python ... ```, sem explicações.

Código com erro:
{buggy_code}

Traceback / Erro detectado:
{error_msg}
"""
        payload = json.dumps({
            "model": MODELO,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1, "num_ctx": 2048},
        }).encode("utf-8")

        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=35) as response:
                res_json = json.loads(response.read().decode("utf-8"))
                texto = res_json.get("response", "")
                if "```python" in texto:
                    return texto.split("```python")[1].split("```")[0].strip()
                elif "```" in texto:
                    return texto.split("```")[1].split("```")[0].strip()
                return texto.strip()
        except Exception as e:
            print(f" [!] Erro Ollama: {e}")
            return ""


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


def extrair_erro_conciso(saida_pytest: str) -> str:
    linhas = saida_pytest.splitlines()
    assert_linha = ""
    detalhes = []
    for ln in linhas:
        ln_s = ln.strip()
        if ln_s.startswith(">") and "assert" in ln_s:
            assert_linha = ln_s
        elif ln_s.startswith("E "):
            detalhes.append(ln_s[2:])
    res = []
    if assert_linha:
        res.append(assert_linha)
    if detalhes:
        res.extend(detalhes[-3:])
    return "\n".join(res) if res else saida_pytest[-300:]


def main():
    print("=" * 105)
    print(f"🛡️ MEA HÍBRIDO SEGURO: PROCESSANDO RESTANTES COM {MODELO}")
    print(f"   Destino: {PATCHES_DIR.resolve()}")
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
    print(f"📊 Status Atual: {len(ja_resolvidos)}/164 já aprovados | {len(faltantes)} restantes para tentar.\n")

    if not faltantes:
        print("Todos os casos já estão resolvidos!")
        return

    recuperados = 0
    t_global = time.perf_counter()

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "hef_seguro"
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
            erro_msg = extrair_erro_conciso(saida_inicial)

            print(f"[{idx:02d}/{len(faltantes)}] {task_id:<12} | {entry:<24} | {bt:<15}", end="", flush=True)

            t0 = time.perf_counter()
            sugestao = MEALLMFallback.consultar_sugestao_15b(orig_code, erro_msg, entry)
            ms = round((time.perf_counter() - t0) * 1000, 1)

            if not sugestao:
                print(" -> ❌ REJEITADO (Sem resposta da LLM)", flush=True)
                continue

            # 1. Higienização sintática da MEA
            sugestao_curada, _, _, _ = cirurgiao.curar_codigo_iterativo(sugestao, max_iter=3, syntax_only=True)

            # 2. Validação AST
            try:
                ast.parse(sugestao_curada)
            except SyntaxError:
                print(f" -> ❌ REJEITADO (Erro de Sintaxe | {ms} ms)", flush=True)
                continue

            # 3. Sandbox Atômico com Rollback (Pytest Oficial)
            prog_path.write_text(sugestao_curada, encoding="utf-8")
            ok, _ = rodar_pytest(pasta_tmp, test_rel)

            if ok:
                recuperados += 1
                regra_str = ""
                try:
                    sa, sb = _par_minimo(ast.parse(orig_code), ast.parse(sugestao_curada))
                    a_txt = ast.unparse(sa).replace("\n", " ")[:45]
                    b_txt = ast.unparse(sb).replace("\n", " ")[:45]
                    diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ ... @@\n- {a_txt}\n+ {b_txt}\n"
                    regra = destilador.destilar_e_salvar(orig_code, sugestao_curada, origem=f"hibrido:{MODELO}")
                    if regra:
                        regra_str = f" | Regra: `{a_txt}` -> `{b_txt}`"
                except Exception:
                    diff_txt = f"--- buggy/{mod}.py\n+++ patch/{mod}.py\n@@ full @@\n"

                (PATCHES_DIR / f"{mod}_fixed.py").write_text(sugestao_curada, encoding="utf-8")
                (PATCHES_DIR / f"{mod}.diff").write_text(diff_txt, encoding="utf-8")

                print(f" -> ✅ APROVADO MEA ({ms} ms){regra_str}", flush=True)
            else:
                # Rollback atômico
                prog_path.write_text(orig_code, encoding="utf-8")
                print(f" -> ❌ REJEITADO (Falhou no Teste | Rollback executado)", flush=True)

    tempo_total = round(time.perf_counter() - t_global, 1)
    total_final = len(ja_resolvidos) + recuperados
    novas_regras = len(destilador.padroes) - regras_iniciais

    print("\n" + "=" * 105)
    print("🏆 RESULTADO DO PIPELINE MEA HÍBRIDO SEGURO")
    print("=" * 105)
    print(f"Tempo Total                    : {tempo_total} s")
    print(f"Base Anterior Aprovada         : {len(ja_resolvidos)}/164 ({len(ja_resolvidos)/164*100:.1f}%)")
    print(f"Casos Novos Recuperados        : +{recuperados}")
    print(f"NOVO PLACAR TOTAL PYTEST       : {total_final}/164 ({total_final/164*100:.1f}%)")
    print(f"Novas Regras Destiladas no Cofre: +{novas_regras} (Total: {len(destilador.padroes)})")
    print("=" * 105)


if __name__ == "__main__":
    main()