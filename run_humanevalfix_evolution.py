"""
====================================================================================================
 MEA RESEARCH — EVOLUÇÃO PARA O HUMANEVALFIX (DELEÇÃO DE LINHAS + ACUMULADORES + TYPE-AWARE)
====================================================================================================
"""

import argparse
import ast
import contextlib
import copy
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

import mea
from mea import QuantumFractalMemory1M, QuantumBrain
from mea.ast_coder import MEABugSurgeon

HEF_DIR = Path("_bench_humanevalfix")
JSONL_CACHE = HEF_DIR / "humanevalpack_python.jsonl"
PATCHES_HEF_DIR = Path("_patches_humanevalfix_v2")
QRAG_CACHE_V2 = Path("_mea_qrag_repair_cache_v2")

MAX_VARS_QUBO = 90
MAX_QUBO_ROUNDS = 60


def normalizar_ast_limpa(codigo: str) -> str:
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return codigo.strip()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            node.body = [
                st for st in node.body
                if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str))
            ]
    return ast.unparse(tree).strip()


def gerar_arquivo_teste(entry_point: str, mod_name: str, test_src: str) -> str:
    tree = ast.parse(test_src)
    setup_nodes = []
    check_fn = None
    for st in tree.body:
        if isinstance(st, ast.FunctionDef) and st.name == "check":
            check_fn = st
        elif (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and
              isinstance(st.value.func, ast.Name) and st.value.func.id == "check"):
            continue
        else:
            setup_nodes.append(st)

    lines = [f"from python_programs.{mod_name} import *"]
    for st in setup_nodes:
        lines.append(ast.unparse(st))

    if check_fn is not None:
        corpo = [s for s in check_fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
        if corpo and all(isinstance(s, ast.Assert) for s in corpo):
            cand_arg = check_fn.args.args[0].arg if check_fn.args.args else "candidate"
            for i, asrt in enumerate(corpo):
                asrt_cp = copy.deepcopy(asrt)
                for sub in ast.walk(asrt_cp):
                    if isinstance(sub, ast.Name) and sub.id == cand_arg:
                        sub.id = entry_point
                lines.append(f"\ndef test_case_{i}():")
                lines.append(f"    {ast.unparse(asrt_cp)}")
        else:
            lines.append("")
            lines.append(ast.unparse(check_fn))
            lines.append("\ndef test_check():")
            lines.append(f"    check({entry_point})")
    else:
        lines.append("\ndef test_raw():")
        for st in tree.body:
            lines.append(f"    {ast.unparse(st)}")
    return "\n".join(lines) + "\n"


def preparar_dataset() -> list[dict]:
    HEF_DIR.mkdir(parents=True, exist_ok=True)
    if not JSONL_CACHE.exists():
        try:
            from datasets import load_dataset
        except ImportError:
            print("Instale `datasets` antes: pip install datasets")
            sys.exit(1)
        print("Baixando HumanEvalFix (bigcode/humanevalpack, python)...", flush=True)
        ds = load_dataset("bigcode/humanevalpack", "python")["test"]
        with open(JSONL_CACHE, "w", encoding="utf-8") as f:
            for row in ds:
                f.write(json.dumps(dict(row), ensure_ascii=False) + "\n")

    itens = [json.loads(line) for line in JSONL_CACHE.read_text(encoding="utf-8").splitlines() if line.strip()]
    progs_dir, corr_dir, tests_dir = HEF_DIR / "python_programs", HEF_DIR / "correct_python_programs", HEF_DIR / "python_testcases"
    for d in (progs_dir, corr_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)
    (progs_dir / "__init__.py").write_text("", encoding="utf-8")
    (tests_dir / "__init__.py").write_text("", encoding="utf-8")

    meta_list = []
    for idx, row in enumerate(itens):
        mod_name = f"hef_{idx:03d}"
        decl = row["declaration"]
        if not decl.endswith("\n"):
            decl += "\n"
        buggy_code = decl + row["buggy_solution"]
        canon_code = decl + row["canonical_solution"]
        test_code = gerar_arquivo_teste(row["entry_point"], mod_name, row["test"])

        (progs_dir / f"{mod_name}.py").write_text(buggy_code, encoding="utf-8")
        (corr_dir / f"{mod_name}.py").write_text(canon_code, encoding="utf-8")
        (tests_dir / f"test_{mod_name}.py").write_text(test_code, encoding="utf-8")
        meta_list.append({"mod": mod_name, "task_id": row["task_id"], "entry": row["entry_point"], "bug_type": row.get("bug_type", "unknown")})
    return meta_list


# ==============================================================================
# MOTOR DE REPARO ADAPTADO COM DELEÇÃO E ACUMULADORES (ZERO-LLM)
# ==============================================================================
class SBPRTimeout(BaseException):
    pass


class MEABugSurgeonQuix(MEABugSurgeon):
    pass


def escrever_seguro(caminho: Path, conteudo: str) -> None:
    for i in range(8):
        try:
            with open(caminho, "w", encoding="utf-8", newline="\n") as f:
                f.write(conteudo)
            return
        except OSError:
            if i == 7:
                raise
            time.sleep(0.08 * (i + 1))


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


class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


class AvaliadorRapidoRAM:
    def __init__(self, pasta: Path, prog_path: Path, test_file: str):
        self.pasta = pasta
        self.prog_path = prog_path
        self.target_file = os.path.normcase(os.path.realpath(str(prog_path)))
        self.test_file = test_file
        self.suporta_ram = False
        self.casos = []
        self.target_mod = None
        self.test_mods = set()
        self._preparar()

    def _preparar(self) -> None:
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        try:
            import importlib, pytest
        except ImportError:
            return
        cwd_antigo = os.getcwd()
        pasta_str = str(self.pasta.resolve())
        if pasta_str not in sys.path:
            sys.path.insert(0, pasta_str)
        coletor = _ColetorPytest()
        try:
            os.chdir(pasta_str)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", self.test_file], plugins=[coletor])
        except Exception:
            return
        finally:
            os.chdir(cwd_antigo)
        if not coletor.items:
            return
        for mod in list(sys.modules.values()):
            mf = getattr(mod, "__file__", None)
            if mf and os.path.normcase(os.path.realpath(mf)) == self.target_file:
                self.target_mod = mod
                break
        if self.target_mod is None:
            try:
                self.target_mod = importlib.import_module(f"python_programs.{self.prog_path.stem}")
            except Exception:
                return
        for item in coletor.items:
            if getattr(item, "cls", None) is not None:
                return
            params = copy.deepcopy(item.callspec.params) if hasattr(item, "callspec") else {}
            if [f for f in getattr(item, "fixturenames", ()) if f not in params]:
                return
            self.casos.append((item.name, item.obj, params))
            self.test_mods.add(item.module)
        self.suporta_ram = len(self.casos) > 0

    def carregar_codigo_em_ram(self, codigo: str) -> bool:
        try:
            exec(compile(codigo, self.target_file, "exec"), self.target_mod.__dict__)
            for tmod in self.test_mods:
                for k, v in list(self.target_mod.__dict__.items()):
                    if not k.startswith("__") and k in tmod.__dict__:
                        tmod.__dict__[k] = v
            return True
        except Exception:
            return False

    def avaliar(self, codigo: str, coletar_sbfl: bool = False, budget_total: float = 2.0) -> dict:
        if not self.suporta_ram or not self.carregar_codigo_em_ram(codigo):
            return {"ok": False, "passed": 0, "total": len(self.casos), "fitness": 0.0, "sbfl": {}, "first_err": None, "had_timeout": False, "var_types": {}}

        t_inicio = time.perf_counter()
        passed = skipped = total_fail = 0
        soma_fit = 0.0
        total = len(self.casos)
        pass_ln, fail_ln = {}, {}
        first_err = None
        had_timeout = False
        var_types = {}

        for _, fn, params in self.casos:
            if (time.perf_counter() - t_inicio) > budget_total:
                had_timeout = True
                break
            deadline = min(t_inicio + budget_total, time.perf_counter() + 0.7)
            ticks = 0
            linhas_exec = set() if coletar_sbfl else None
            snap_tipos = {}

            def tracer_target(frame, event, arg):
                nonlocal ticks
                if event == "line":
                    ticks += 1
                    if ticks & 4095 == 0 and time.perf_counter() > deadline:
                        raise SBPRTimeout()
                    if linhas_exec is not None:
                        linhas_exec.add(frame.f_lineno)
                elif coletar_sbfl and event in ("return", "exception"):
                    for vk, vv in frame.f_locals.items():
                        if not vk.startswith("__"):
                            snap_tipos[vk] = type(vv).__name__
                return tracer_target

            def tracer(frame, event, arg):
                nonlocal ticks
                if event == "call":
                    ticks += 1
                    if ticks & 1023 == 0 and time.perf_counter() > deadline:
                        raise SBPRTimeout()
                    if frame.f_code.co_filename == self.target_file:
                        return tracer_target
                    return None
                return None

            args_copia = copy.deepcopy(params) if params else {}
            ok_caso = foi_skip = False
            try:
                sys.settrace(tracer)
                fn(**args_copia)
                ok_caso = True
            except SBPRTimeout:
                had_timeout = True
                if first_err is None:
                    first_err = ("TIMEOUT", None)
            except BaseException as exc:
                if type(exc).__name__ == "Skipped":
                    foi_skip = True
                else:
                    if first_err is None:
                        ln_err = None
                        tb = exc.__traceback__
                        while tb is not None:
                            if os.path.normcase(os.path.realpath(tb.tb_frame.f_code.co_filename)) == self.target_file:
                                ln_err = tb.tb_lineno
                            tb = tb.tb_next
                        first_err = (f"{type(exc).__name__}: {exc}", ln_err)
            finally:
                sys.settrace(None)

            if foi_skip:
                skipped += 1
            elif ok_caso:
                passed += 1
                soma_fit += 1.0
            else:
                total_fail += 1
                if snap_tipos:
                    var_types.update(snap_tipos)

        efetivos = max(0, total - skipped)
        return {
            "ok": passed == efetivos and efetivos > 0,
            "passed": passed,
            "total": efetivos,
            "fitness": (soma_fit / efetivos) if efetivos > 0 else 0.0,
            "sbfl": {},
            "first_err": first_err,
            "had_timeout": had_timeout,
            "var_types": var_types,
        }


# ==============================================================================
# MUTADORES COM DELEÇÃO CIRÚRGICA E ACUMULADORES (EVOLUTION)
# ==============================================================================
def _deletar_statement_body(n, k):
    """Pilar Evolution: Remove cirurgicamente a linha i-ésima do bloco (Excess Logic)."""
    if hasattr(n, "body") and len(n.body) > k:
        n.body.pop(k)


def _inserir_acumulador_topo(n, stmt_tpl):
    """Pilar Evolution: Inicia acumuladores padrão no topo da função (Missing Logic / UnboundLocal)."""
    n.body.insert(0, copy.deepcopy(stmt_tpl))


def _mut_block_evolution(node, idx, ctx):
    out = []
    if not hasattr(node, "body") or not isinstance(node.body, list):
        return out
    ln = getattr(node, "lineno", None)

    # 1. Deleção cirúrgica de statements (Excess Logic)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)) and len(node.body) >= 2:
        for k in range(len(node.body)):
            stmt = node.body[k]
            # Não remove docstrings
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                continue
            # Não remove o return final da função
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and isinstance(stmt, ast.Return) and k == len(node.body) - 1:
                continue
            stmt_ln = getattr(stmt, "lineno", ln)
            out.append((2, idx, stmt_ln, "stmt:delete", f"L{stmt_ln}: delete statement", lambda n, kk=k: _deletar_statement_body(n, kk)))

    # 2. Injeção de acumuladores padrão se houver UnboundLocalError ou Missing Logic
    if isinstance(node, ast.FunctionDef):
        inits_comuns = [
            (ast.Assign(targets=[ast.Name(id="res", ctx=ast.Store())], value=ast.List(elts=[], ctx=ast.Load())), "res = []"),
            (ast.Assign(targets=[ast.Name(id="total", ctx=ast.Store())], value=ast.Constant(value=0)), "total = 0"),
            (ast.Assign(targets=[ast.Name(id="count", ctx=ast.Store())], value=ast.Constant(value=0)), "count = 0"),
            (ast.Assign(targets=[ast.Name(id="ans", ctx=ast.Store())], value=ast.Constant(value=0)), "ans = 0"),
            (ast.Assign(targets=[ast.Name(id="found", ctx=ast.Store())], value=ast.Constant(value=False)), "found = False"),
        ]
        for st_tpl, txt in inits_comuns:
            out.append((1, idx, ln, "plast:init_accumulator", f"L{ln}: init {txt}", lambda n, st=st_tpl: _inserir_acumulador_topo(n, st)))

    return out


def _mut_block_plastic_ev(node, idx, ctx):
    return _mut_block_evolution(node, idx, ctx)


DISPATCH_EVOLUTION = {
    ast.FunctionDef: _mut_block_plastic_ev,
}


def resolver_caso_hef(qrag, pasta, prog_name, test_file):
    brain = QuantumBrain()
    brain.reset(math.pi / 2)
    cirurgiao = MEABugSurgeonQuix()
    t0 = time.perf_counter()
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    avaliador = AvaliadorRapidoRAM(pasta, prog_path, test_file)
    if not avaliador.suporta_ram:
        return {"ok": False, "tipo": "NO_RAM", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "fit": "0/?"}

    # Gera candidatos usando deleção de linhas e acumuladores
    tree = ast.parse(orig_code)
    nodes = list(ast.walk(tree))
    parent_map = {id(ch): p for p in nodes for ch in ast.iter_child_nodes(p)}

    def func_pai(n):
        if isinstance(n, ast.FunctionDef):
            return n
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    brutos = []
    for idx, node in enumerate(nodes):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
            ctx = {"func_pai": func_pai(node), "parent_map": parent_map, "codigo_src": orig_code}
            brutos.extend(_mut_block_evolution(node, idx, ctx))

    candidatos = []
    vistos = {orig_code.strip()}
    for tier, idx, ln, rid, desc, mut_fn in brutos:
        tree_mut = copy.deepcopy(tree)
        mut_fn(list(ast.walk(tree_mut))[idx])
        ast.fix_missing_locations(tree_mut)
        try:
            cand = cirurgiao._unparse_preservando_header(tree_mut, orig_code)
        except Exception:
            continue
        if cand.strip() in vistos:
            continue
        try:
            compile(cand, "<mut>", "exec")
        except SyntaxError:
            continue
        vistos.add(cand.strip())
        candidatos.append({"rid": rid, "desc": desc, "code": cand})

    melhor_passed = 0
    melhor_total = len(avaliador.casos) if avaliador.casos else "?"

    # Testa os candidatos gerados pelas novas regras de evolução
    for c in candidatos[:MAX_VARS_QUBO]:
        ev = avaliador.avaliar(c["code"], coletar_sbfl=False, budget_total=1.5)
        if ev["total"] > 0:
            melhor_total = ev["total"]
        if ev["passed"] > melhor_passed:
            melhor_passed = ev["passed"]
        if ev["ok"]:
            escrever_seguro(prog_path, c["code"])
            ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
            escrever_seguro(prog_path, orig_code)
            if ok_sub:
                return {"ok": True, "tipo": "EVOLUTION_FIX", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 1, "rule_id": c["rid"], "desc": c["desc"]}

    escrever_seguro(prog_path, orig_code)
    return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "fit": f"{melhor_passed}/{melhor_total}"}


def main():
    meta_list = preparar_dataset()[:30]  # Amostra de 30 problemas reais do HumanEvalFix

    qrag = None
    if QRAG_CACHE_V2.exists():
        qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(QRAG_CACHE_V2))
        qrag.warmup()

    print("=" * 115)
    print(f"🧬 TESTE DE EVOLUÇÃO NO HUMANEVALFIX ({len(meta_list)} CASOS) — DELEÇÃO DE LINHAS + ACUMULADORES")
    print("=" * 115, flush=True)

    ok_count = 0
    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "hef_evol"
        shutil.copytree(HEF_DIR, pasta_tmp)

        for idx, m in enumerate(meta_list, 1):
            mod, task, bt = m["mod"], m["task_id"], m["bug_type"]
            test_rel = f"python_testcases/test_{mod}.py"
            res = resolver_caso_hef(qrag, pasta_tmp, mod, test_rel)
            if res["ok"]:
                ok_count += 1
                print(f"[{idx:02d}/{len(meta_list)}] [{task:<25}] ✅ {res['tipo']} | {res['ms']:7.1f} ms | [{bt}] `{res['desc']}`", flush=True)
            else:
                print(f"[{idx:02d}/{len(meta_list)}] [{task:<25}] ❌ FALHA     | {res['ms']:7.1f} ms | [{bt}] Fit:{res['fit']}", flush=True)

    print("\n" + "=" * 115)
    print(f"📊 PLACAR DE EVOLUÇÃO NO HUMANEVALFIX: {ok_count}/{len(meta_list)} ({ok_count/len(meta_list)*100:.1f}%)")
    print("=" * 115)


if __name__ == "__main__":
    main()