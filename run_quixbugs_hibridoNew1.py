# -*- coding: utf-8 -*-
"""
BENCHMARK OFICIAL QUIXBUGS (40 CASOS) — MODO HÍBRIDO NEURO-SIMBÓLICO RÁPIDO (MEA + Ollama)
• Estágio 1: MEABugSurgeon Zero-LLM (crashes + Set changed size)
• Estágio 2: LLM local em 2 níveis (Round 1 direto rápido; Rounds 2-3 com candidato anterior + trace)
• Estágio 3: MEA audita AST, cura sintaxe, valida no pytest e faz Rollback Atômico em falhas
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

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
MODELO_OLLAMA = "qwen2.5-coder:7b"


class MEABugSurgeonQuix(MEABugSurgeon):
    """Adiciona guarda Zero-LLM para RuntimeError: Set/Dict changed size during iteration."""

    def _curar_extremo_ast(self, codigo: str, trace: str, ln_err: int | None) -> tuple[str, str | None]:
        novo, diag = super()._curar_extremo_ast(codigo, trace, ln_err)
        if diag and novo != codigo:
            return novo, diag

        if ln_err is not None and "changed size during iteration" in trace:
            try:
                tree = ast.parse(codigo)
            except SyntaxError:
                return codigo, None

            class SetIterGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_For(self, node):
                    node = self.generic_visit(node)
                    if not self.aplicado and getattr(node, "lineno", None) == ln_err:
                        if not (isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "list"):
                            self.aplicado = True
                            node.iter = ast.Call(func=ast.Name(id="list", ctx=ast.Load()), args=[node.iter], keywords=[])
                    return node

            tr = SetIterGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Envolveu iterador em list(...) contra mutacao em loop"

        return codigo, None


def verificar_ollama() -> str | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2.0) as r:
            modelos = [m["name"] for m in json.loads(r.read().decode()).get("models", [])]
        if MODELO_OLLAMA in modelos:
            return MODELO_OLLAMA
        for m in modelos:
            if "coder" in m:
                return m
        return modelos[0] if modelos else None
    except Exception:
        return None


def consultar_llm_patch(
    modelo: str,
    prog_name: str,
    codigo_original: str,
    erro_pytest: str,
    tentativa: int,
    codigo_anterior: str | None = None,
) -> str | None:
    fence = "`" * 3
    if tentativa == 1:
        inst = (
            f"Identify the exact logical/algorithmic bug causing the failure or timeout.\n"
            f"Keep the exact function name ({prog_name}), parameter signature, and module imports intact.\n"
            f"Return ONLY the complete, valid corrected Python file inside a single {fence}python ... {fence} code block. Do not explain."
        )
        temp = 0.0
        num_pred = 1024
    else:
        inst = (
            f"1. Briefly trace why the previous attempt failed in 2 to 5 concise lines to pinpoint the exact single-line logical, boundary, graph, or termination bug.\n"
            f"2. Keep the exact function name ({prog_name}), parameter signature, and module imports intact.\n"
            f"3. End your response with the complete, valid corrected Python file inside a single {fence}python ... {fence} code block."
        )
        temp = 0.0 if tentativa == 2 else 0.3
        num_pred = 1536

    bloco_anterior = ""
    if tentativa > 1 and codigo_anterior:
        bloco_anterior = f"""
Previous rejected candidate (Attempt {tentativa - 1}):
{fence}python
{codigo_anterior}
{fence}
"""

    prompt = f"""You are fixing a classic single-line bug in the QuixBugs Python benchmark.
Target function name: `{prog_name}`

Original Python code (`python_programs/{prog_name}.py`):
{fence}python
{codigo_original}
{fence}
{bloco_anterior}
Failure output (Attempt {tentativa}):
{fence}text
{erro_pytest[-1800:]}
{fence}

Instructions:
{inst}"""

    body = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "15m",
        "options": {"temperature": temp, "num_predict": num_pred}
    }).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=body,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
            txt = json.loads(resp.read().decode()).get("response", "")
            blocos = re.findall(rf"{fence}(?:python)?\s*([\s\S]*?){fence}", txt)
            return blocos[-1].strip() if blocos else txt.strip()
    except Exception:
        return None


def rodar_pytest_isolado(pasta: Path, test_file: str) -> tuple[bool, str, bool]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta),
            env=env_limpo,
            capture_output=True,
            text=True,
            timeout=4.0
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip(), False
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT: Execution exceeded 4.0s (probable infinite loop in while/recursion).", True


def resolver_caso_hibrido(cirurgiao: MEABugSurgeonQuix, modelo: str, pasta: Path, prog_name: str, test_file: str) -> dict:
    t0 = time.perf_counter()
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # ==========================================================================
    # ESTÁGIO 1: TRIAGEM DETERMINÍSTICA ZERO-LLM (MEA PURA)
    # ==========================================================================
    ultimo_erro = ""
    modificou_estagio1 = False

    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_isolado(pasta, test_file)
        if ok:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"status": "ZERO_LLM", "ms": ms, "rounds": t_mea - 1}

        ultimo_erro = saida
        if timed_out:
            break

        matches = re.findall(rf'{re.escape(prog_name)}\.py:(\d+):', saida)
        err_match = re.findall(r'^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$', saida, flags=re.MULTILINE)
        if not matches or not err_match:
            break

        ln_alvo = int(matches[-1])
        err_line = err_match[-1].strip()
        cod_atual = prog_path.read_text(encoding="utf-8-sig")

        novo_cod, diag = cirurgiao._curar_extremo_ast(cod_atual, err_line, ln_alvo)
        if not diag:
            exc_obj = cirurgiao._instanciar_excecao(err_line)
            if exc_obj:
                novo_cod, diag = cirurgiao._curar_runtime_ast(cod_atual, exc_obj, ln_alvo, {})

        if not diag or novo_cod == cod_atual:
            break

        prog_path.write_text(novo_cod, encoding="utf-8")
        modificou_estagio1 = True

    # Só restaura e retesta se o Estágio 1 realmente alterou o arquivo sem resolver
    if modificou_estagio1:
        prog_path.write_text(orig_code, encoding="utf-8")
        _, ultimo_erro, _ = rodar_pytest_isolado(pasta, test_file)

    # ==========================================================================
    # ESTÁGIO 2 & 3: LOOP HÍBRIDO (LLM PROPÕE -> MEA AUDITA/CURA -> PYTEST VETA/APROVA)
    # ==========================================================================
    vetos_ast = 0
    vetos_pytest = 0
    ultimo_cand: str | None = None

    for round_llm in range(1, 4):
        cand_code = consultar_llm_patch(
            modelo,
            prog_name,
            orig_code,
            ultimo_erro,
            round_llm,
            codigo_anterior=ultimo_cand,
        )
        if not cand_code:
            vetos_ast += 1
            ultimo_erro = "Empty response or Ollama timeout."
            continue

        # VETO MEA 1: Verifica assinatura/função alvo na AST + cura sintaxe se necessário
        cand_curado, diags_ast, sintaxe_ok, msg_sint = cirurgiao.curar_codigo_iterativo(cand_code, syntax_only=True)
        if not sintaxe_ok:
            vetos_ast += 1
            ultimo_cand = cand_code
            ultimo_erro = f"MEA AST VETO (SyntaxError): {msg_sint}"
            continue

        try:
            tree = ast.parse(cand_curado)
            tem_func = any(isinstance(n, ast.FunctionDef) and n.name == prog_name for n in ast.walk(tree))
            if not tem_func:
                vetos_ast += 1
                ultimo_cand = cand_curado
                ultimo_erro = f"MEA AST VETO: Function `{prog_name}` was removed or renamed."
                continue
        except SyntaxError as e:
            vetos_ast += 1
            ultimo_cand = cand_curado
            ultimo_erro = f"MEA AST VETO: {e}"
            continue

        # Grava o candidato aprovado pela AST e submete ao Oráculo pytest
        prog_path.write_text(cand_curado, encoding="utf-8")
        ok, saida_pos, _ = rodar_pytest_isolado(pasta, test_file)

        if ok:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "status": "HIBRIDO_OK",
                "ms": ms,
                "round": round_llm,
                "vetos": vetos_ast + vetos_pytest,
                "vetos_ast": vetos_ast,
                "vetos_pytest": vetos_pytest,
                "curas_ast": len(diags_ast),
            }

        # VETO MEA 2: Falhou no pytest -> devolve candidato + contraexemplo para a próxima tentativa
        vetos_pytest += 1
        ultimo_cand = cand_curado
        ultimo_erro = saida_pos

    # Rollback Atômico final se todas as rodadas falharem
    prog_path.write_text(orig_code, encoding="utf-8")
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "status": "VETADO_ROLLBACK",
        "ms": ms,
        "vetos": vetos_ast + vetos_pytest,
        "vetos_ast": vetos_ast,
        "vetos_pytest": vetos_pytest,
    }


def main():
    modelo = verificar_ollama()
    if not modelo:
        print("❌ Ollama não está respondendo em http://127.0.0.1:11434. Inicie o Ollama primeiro!")
        return

    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    print("=" * 95)
    print(f"🧠⚡ BENCHMARK HÍBRIDO QUIXBUGS: MEA v4.2 (Juiz AST) + Ollama ({modelo})")
    print("=" * 95, flush=True)

    cirurgiao = MEABugSurgeonQuix()
    testes = sorted(TESTS_DIR.glob("test_*.py"))

    zero_llm_ok = 0
    hibrido_ok = 0
    vetados = 0
    total_vetos_ast = 0
    total_vetos_pytest = 0
    total = 0

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_hibrido"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for tf in testes:
            prog_name = tf.stem.replace("test_", "", 1)
            if not (pasta_tmp / "python_programs" / f"{prog_name}.py").exists():
                continue

            total += 1
            res = resolver_caso_hibrido(cirurgiao, modelo, pasta_tmp, prog_name, f"python_testcases/{tf.name}")
            st = res["status"]

            if st == "ZERO_LLM":
                zero_llm_ok += 1
                print(f"[{total:02d}/40] [{prog_name:<25}] ⚡ ZERO-LLM OK  | {res['ms']:8.2f} ms | 0 tokens", flush=True)
            elif st == "HIBRIDO_OK":
                hibrido_ok += 1
                total_vetos_ast += res["vetos_ast"]
                total_vetos_pytest += res["vetos_pytest"]
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] 🧠 HÍBRIDO OK   | {res['ms']:8.2f} ms | "
                    f"Round {res['round']} | Vetos superados: {res['vetos']} (AST:{res['vetos_ast']} Pytest:{res['vetos_pytest']})",
                    flush=True
                )
            else:
                vetados += 1
                total_vetos_ast += res["vetos_ast"]
                total_vetos_pytest += res["vetos_pytest"]
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] 🛡️ VETADO FINAL | {res['ms']:8.2f} ms | "
                    f"Vetos: {res['vetos']} (AST:{res['vetos_ast']} Pytest:{res['vetos_pytest']}) (Rollback OK)",
                    flush=True
                )

    total_resolvidos = zero_llm_ok + hibrido_ok
    total_vetos = total_vetos_ast + total_vetos_pytest
    print("\n" + "=" * 95)
    print("📊 PLACAR FINAL HÍBRIDO QUIXBUGS (MEA AST + OLLAMA LOCAL)")
    print("=" * 95)
    print(f"🏆 Taxa de Resolução Oficial:      {total_resolvidos}/{total} ({(total_resolvidos/max(1,total))*100:.1f}%)")
    print(f"   ├── ⚡ Resolvidos 100% Zero-LLM: {zero_llm_ok}/{total} (MEA pura em ms)")
    print(f"   └── 🧠 Resolvidos via Híbrido:   {hibrido_ok}/{total} (Ollama + Oráculo MEA)")
    print(f"🛡️ Vetos MEA Aplicados:            {total_vetos} (AST/Sintaxe: {total_vetos_ast} | Pytest: {total_vetos_pytest})")
    print(f"🔒 Casos Não Resolvidos (Rollback): {vetados}/{total} (0% de código quebrado aceito)")
    print("=" * 95)


if __name__ == "__main__":
    main()