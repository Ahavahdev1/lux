# -*- coding: utf-8 -*-
"""
====================================================================================================
 MEA v14.5 — FUNIL HIERÁRQUICO ZERO-LLM: DIAGNÓSTICO + Q-RAG 1M + QUANTUM QUBO ANNEALER
====================================================================================================
 Arquitetura de 4 Estágios:
   [1] Diagnóstico de Sintoma no Log (first_err em RAM)
   [2] Filtro Semântico no Q-RAG 1M (Numba LLVM SimHash/Fractal em ~1.6ms) -> Poda para Top-10 Regras
   [3] Matriz QUBO Condensada (8-16 vars) minimizada pelo MEAAnnealerSolver (16-threads)
   [4] Avaliador Rápido em RAM (com suporte a pytest.skip) + Selo Oficial via Subprocesso Pytest
====================================================================================================
"""

import ast
import contextlib
import copy
import difflib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import mea
from mea import QuantumFractalMemory1M
from mea.ast_coder import MEABugSurgeon

# Carregamento federado do QuantumBrain
SRC_QUANTUM_MEA = Path(r"C:\Mea_bot_git_Qauntum100%\mea")
if str(SRC_QUANTUM_MEA) not in sys.path:
    sys.path.insert(0, str(SRC_QUANTUM_MEA))
try:
    mea.__path__.append(str(SRC_QUANTUM_MEA))
except Exception:
    mea.__path__ = list(mea.__path__) + [str(SRC_QUANTUM_MEA)]

from mea.quantum_brain import QuantumBrain

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
QRAG_CACHE_DIR = Path("_mea_qrag_repair_cache")
MEMORY_PATH = Path("mea_funnel_memory.json")

MAX_VARS_QUBO = 36          # Espaço condensado: foco em precisão e convergência rápida
MAX_QUBO_ROUNDS = 50        # Orçamento máximo de anneals

# ==============================================================================
# AFINIDADE DE REGRAS BASE POR SINTOMA (Salvaguardas que nunca são podadas)
# ==============================================================================
REGRAS_BASE_POR_SINTOMA = {
    "TIMEOUT": {
        "aug:BitXor->BitAnd", "while:cond_var", "call_arg:+1", "call_arg:-1",
        "cmp:Lt->LtE", "cmp:LtE->Lt", "unary:add_not"
    },
    "OFF_BY_ONE": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:Gt->GtE", "cmp:GtE->Gt",
        "const:1->0", "const:0->1", "call_arg:+1", "call_arg:-1",
        "call_arg:strip1", "assign:var+1", "assign:var-1", "assign:strip1",
        "slice:+1", "slice:-1", "tuple_idx:+1", "tuple_idx:-1"
    },
    "ORDER_MISMATCH": {
        "bin:swap_operands", "call_arg:swap", "tuple_idx:swap",
        "tpl:pop_to_pop0", "var:swap"
    },
    "BOOL_FLIP": {
        "bool:And->Or", "bool:Or->And", "unary:add_not", "unary:remove_not",
        "ret:var_eq_0", "const:True->False", "const:False->True"
    },
    "STRUCT_NESTING": {
        "for:slice_from_arg", "tpl:for_enum_var_swap", "tpl_method:append->extend",
        "tpl_method:extend->append", "tpl:pop_to_pop0", "call:any->all", "call:all->any"
    },
    "RUNTIME_EXC": {
        "cmp:eq0_to_le1", "cmp:Lt->LtE", "cmp:LtE->Lt", "for:slice_from_arg",
        "var:swap", "tuple_idx:swap", "call_arg:+1"
    },
    "ASSERT_OTHER": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:eq0_to_le1", "cmp:Eq->NotEq",
        "bin:Add->Sub", "bin:Sub->Add", "bin:swap_operands", "var:swap",
        "call_arg:swap", "call_arg:+1", "const:1->0"
    }
}


class SBPRTimeout(BaseException):
    pass


class MEABugSurgeonQuix(MEABugSurgeon):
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
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: list(...) em loop"
        return codigo, None


def escrever_seguro(caminho: Path, conteudo: str, tentativas: int = 8) -> None:
    for i in range(tentativas):
        try:
            with open(caminho, "w", encoding="utf-8", newline="\n") as f:
                f.write(conteudo)
            return
        except OSError:
            if i == tentativas - 1:
                raise
            time.sleep(0.08 * (i + 1))


def carregar_memoria() -> dict:
    if MEMORY_PATH.exists():
        try:
            data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
            data.setdefault("regras_vencedoras", {})
            data.setdefault("historico_sintomas", {})
            return data
        except Exception:
            pass
    return {"regras_vencedoras": {}, "historico_sintomas": {}}


def registrar_vitoria(memoria: dict, prog_name: str, sintoma: str, rule_id: str, desc: str, orig_code: str, fixed_code: str) -> None:
    memoria["regras_vencedoras"][rule_id] = memoria["regras_vencedoras"].get(rule_id, 0) + 1
    ctx = memoria["historico_sintomas"].setdefault(sintoma, {})
    ctx[rule_id] = ctx.get(rule_id, 0) + 1

    diff_txt = "\n".join(
        difflib.unified_diff(orig_code.splitlines(), fixed_code.splitlines(), fromfile="buggy.py", tofile="fixed.py", n=1, lineterm="")
    )
    memoria.setdefault("descobertas", {})[prog_name] = {
        "sintoma": sintoma, "rule_id": rule_id, "desc": desc, "diff": diff_txt
    }
    MEMORY_PATH.write_text(json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8")


# ==============================================================================
# ESTÁGIO 1: DIAGNÓSTICO DE SINTOMA NO LOG (first_err em RAM)
# ==============================================================================
def diagnosticar_sintoma_log(first_err: tuple[str, int | None] | None) -> str:
    if not first_err:
        return "ASSERT_OTHER"
    err_txt, _ = first_err
    if err_txt == "TIMEOUT" or "TIMEOUT" in err_txt:
        return "TIMEOUT"

    linha0 = err_txt.splitlines()[0].strip() if err_txt else ""
    m = re.match(r'^AssertionError:\s*assert\s+(.+?)\s*==\s*(.+)$', linha0)
    if not m:
        if any(k in linha0 for k in ("IndexError", "KeyError", "TypeError", "AttributeError", "ZeroDivisionError", "ValueError")):
            return "RUNTIME_EXC"
        return "ASSERT_OTHER"

    try:
        got = ast.literal_eval(m.group(1).strip())
        exp = ast.literal_eval(m.group(2).strip())
    except Exception:
        return "ASSERT_OTHER"

    if isinstance(got, bool) and isinstance(exp, bool):
        return "BOOL_FLIP"
    if isinstance(got, (int, float)) and isinstance(exp, (int, float)) and not isinstance(got, bool) and not isinstance(exp, bool):
        if abs(got - exp) <= 2:
            return "OFF_BY_ONE"
    if isinstance(got, (str, list, tuple)) and isinstance(exp, (str, list, tuple)):
        if len(got) == len(exp):
            try:
                if Counter(got) == Counter(exp) and got != exp:
                    return "ORDER_MISMATCH"
            except TypeError:
                pass
        else:
            return "STRUCT_NESTING"
    return "ASSERT_OTHER"


# ==============================================================================
# ESTÁGIO 2: FILTRO SEMÂNTICO NO Q-RAG 1M (PODA DE ESPAÇO)
# ==============================================================================
def extrair_tokens_ast(codigo: str, sintoma: str) -> str:
    toks = [f"err_{sintoma.lower()}", f"err_{sintoma.lower()}"]
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return " ".join(toks)

    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for n in ast.walk(tree):
        if isinstance(n, ast.While):
            toks.append("ast_while_loop")
            if isinstance(n.test, ast.Constant) and n.test.value is True:
                toks.append("ast_while_true")
        elif isinstance(n, ast.For):
            toks.append("ast_for_loop")
            if isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "enumerate":
                toks.append("ast_for_enumerate")
            elif isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "range":
                toks.append("ast_for_range")
        elif isinstance(n, ast.If):
            toks.append("ast_if_branch")
        elif isinstance(n, ast.Compare) and len(n.ops) == 1:
            toks.append(f"ast_cmp_{type(n.ops[0]).__name__.lower()}")
        elif isinstance(n, ast.BinOp):
            toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.AugAssign):
            toks.append(f"ast_aug_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.BoolOp):
            toks.append(f"ast_bool_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, bool):
            toks.append("ast_return_bool")
        elif isinstance(n, ast.Subscript):
            if isinstance(n.slice, ast.Tuple):
                toks.append("ast_tuple_subscript")
            elif isinstance(n.slice, ast.Slice):
                toks.append("ast_slice")
            else:
                toks.append("ast_subscript")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in funcs:
                toks.append("ast_recursion")
            elif n.func.id in ("min", "max", "any", "all"):
                toks.append(f"ast_builtin_{n.func.id}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr in ("append", "extend", "pop"):
                toks.append(f"ast_method_{n.func.attr}")
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            toks.append("ast_generator")

    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:16])


def consultar_qrag_funil(
    qrag: QuantumFractalMemory1M | None,
    codigo: str,
    sintoma: str,
    top_k_regras: int = 10
) -> tuple[dict[str, float], set[str], float]:
    """
    Funil Semântico: Consulta o Q-RAG 1M e une as Top-K regras mineradas mais ressonantes
    com as salvaguardas base do sintoma, podando ruídos irrelevantes.
    """
    regras_admitidas = set(REGRAS_BASE_POR_SINTOMA.get(sintoma, REGRAS_BASE_POR_SINTOMA["ASSERT_OTHER"]))
    ressonancia_map: dict[str, float] = {}
    recall_ms = 0.0

    if qrag is not None:
        t0 = time.perf_counter()
        query_ast = extrair_tokens_ast(codigo, sintoma)
        hits = qrag.recall(query_ast, top_k=16)
        recall_ms = (time.perf_counter() - t0) * 1000.0

        candidatos_qrag = []
        for h in hits:
            m = re.search(r"\|\|RULE=([^|]+)\|\|", str(h.get("content", "")))
            if m:
                rid = m.group(1)
                sc = float(h.get("quantum_resonance", 0.0)) / 100.0
                candidatos_qrag.append((rid, sc))

        # Ordena e seleciona o Top-K externo
        candidatos_qrag.sort(key=lambda x: x[1], reverse=True)
        for rid, sc in candidatos_qrag[:top_k_regras]:
            regras_admitidas.add(rid)
            ressonancia_map[rid] = max(ressonancia_map.get(rid, 0.0), sc)

    return ressonancia_map, regras_admitidas, round(recall_ms, 2)


# ==============================================================================
# ESTÁGIO 4: AVALIADOR EM RAM (COM TRATAMENTO DE SKIPPED)
# ==============================================================================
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
        self.motivo_fallback = ""
        self.casos: list[tuple[str, object, dict]] = []
        self.target_mod = None
        self.test_mods: set = set()
        self._preparar()

    def _preparar(self) -> None:
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        try:
            import importlib
            import pytest
        except ImportError as e:
            self.motivo_fallback = f"no_pytest:{e}"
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
        except Exception as e:
            self.motivo_fallback = f"collect_err:{type(e).__name__}"
            return
        finally:
            os.chdir(cwd_antigo)

        if not coletor.items:
            self.motivo_fallback = "no_items"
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
                self.motivo_fallback = "no_target_mod"
                return

        for item in coletor.items:
            if getattr(item, "cls", None) is not None:
                self.motivo_fallback = "unittest_cls"
                return
            params = copy.deepcopy(item.callspec.params) if hasattr(item, "callspec") else {}
            extras = [f for f in getattr(item, "fixturenames", ()) if f not in params]
            if extras:
                self.motivo_fallback = f"fixtures:{','.join(extras)}"
                return
            self.casos.append((item.name, item.obj, params))
            self.test_mods.add(item.module)

        self.suporta_ram = len(self.casos) > 0

    def carregar_codigo_em_ram(self, codigo: str) -> bool:
        try:
            code_obj = compile(codigo, self.target_file, "exec")
            exec(code_obj, self.target_mod.__dict__)
            for tmod in self.test_mods:
                for k, v in list(self.target_mod.__dict__.items()):
                    if not k.startswith("__") and k in tmod.__dict__:
                        tmod.__dict__[k] = v
            return True
        except Exception:
            return False

    def avaliar(self, codigo: str, coletar_sbfl: bool = False, budget_total: float = 2.0) -> dict:
        if not self.suporta_ram:
            return {"ok": False, "passed": 0, "total": 0, "sbfl": {}, "first_err": None, "had_timeout": False}

        if not self.carregar_codigo_em_ram(codigo):
            return {"ok": False, "passed": 0, "total": len(self.casos), "sbfl": {}, "first_err": None, "had_timeout": False}

        t_inicio = time.perf_counter()
        passed = 0
        skipped = 0
        total = len(self.casos)
        total_fail = 0
        pass_ln: dict[int, int] = {}
        fail_ln: dict[int, int] = {}
        first_err: tuple[str, int | None] | None = None
        had_timeout = False
        timeout_caso = 1.2 if coletar_sbfl else 0.8

        for _, fn, params in self.casos:
            if (time.perf_counter() - t_inicio) > budget_total:
                had_timeout = True
                break

            deadline = min(t_inicio + budget_total, time.perf_counter() + timeout_caso)
            ticks = 0
            linhas_exec: set[int] = set() if coletar_sbfl else None

            def tracer_target(frame, event, arg):
                nonlocal ticks
                if event == "line":
                    ticks += 1
                    if ticks & 4095 == 0 and time.perf_counter() > deadline:
                        raise SBPRTimeout()
                    if linhas_exec is not None:
                        linhas_exec.add(frame.f_lineno)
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
            ok_caso = False
            foi_skip = False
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
                elif first_err is None:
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
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        pass_ln[ln] = pass_ln.get(ln, 0) + 1
            else:
                total_fail += 1
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        fail_ln[ln] = fail_ln.get(ln, 0) + 1

        sbfl: dict[int, float] = {}
        if coletar_sbfl and total_fail > 0:
            for ln in set(fail_ln) | set(pass_ln):
                ef = fail_ln.get(ln, 0)
                ep = pass_ln.get(ln, 0)
                denom = math.sqrt(total_fail * (ef + ep))
                sbfl[ln] = (ef / denom) if denom > 0 else 0.0

        efetivos = max(0, total - skipped)
        return {
            "ok": passed == efetivos and efetivos > 0,
            "passed": passed,
            "total": efetivos,
            "sbfl": sbfl,
            "first_err": first_err,
            "had_timeout": had_timeout,
        }


def rodar_pytest_subprocesso(pasta: Path, test_file: str, timeout_s: float = 4.0) -> tuple[bool, str, bool]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta),
            env=env_limpo,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip(), False
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT: Execution exceeded {timeout_s}s", True


# ==============================================================================
# DESPACHO DECLARATIVO DE MUTAÇÕES AST
# ==============================================================================
CMP_SWAPS = {
    ast.Lt: [(ast.LtE, "< -> <=", 1), (ast.Gt, "< -> >", 2)],
    ast.LtE: [(ast.Lt, "<= -> <", 1), (ast.GtE, "<= -> >=", 2)],
    ast.Gt: [(ast.GtE, "> -> >=", 1), (ast.Lt, "> -> <", 2)],
    ast.GtE: [(ast.Gt, ">= -> >", 1), (ast.LtE, ">= -> <=", 2)],
    ast.Eq: [(ast.NotEq, "== -> !=", 1)],
    ast.NotEq: [(ast.Eq, "!= -> ==", 1)],
    ast.Is: [(ast.IsNot, "is -> is not", 1)],
    ast.IsNot: [(ast.Is, "is not -> is", 1)],
    ast.In: [(ast.NotIn, "in -> not in", 1)],
    ast.NotIn: [(ast.In, "not in -> in", 1)],
}

BIN_SWAPS = {
    ast.Add: [(ast.Sub, "+ -> -")],
    ast.Sub: [(ast.Add, "- -> +")],
    ast.Div: [(ast.FloorDiv, "/ -> //")],
    ast.FloorDiv: [(ast.Div, "// -> /")],
    ast.BitXor: [(ast.BitAnd, "^ -> &"), (ast.BitOr, "^ -> |")],
    ast.BitAnd: [(ast.BitXor, "& -> ^"), (ast.BitOr, "& -> |")],
    ast.BitOr: [(ast.BitAnd, "| -> &"), (ast.BitXor, "| -> ^")],
}

BOOL_SWAPS = {ast.And: (ast.Or, "and -> or"), ast.Or: (ast.And, "or -> and")}
CALL_SWAPS = {"min": "max", "max": "min", "any": "all", "all": "any"}
BUILTINS_IGNORAR = {
    "len", "range", "enumerate", "min", "max", "sum", "any", "all",
    "int", "float", "str", "list", "dict", "set", "tuple", "bool",
    "sorted", "reversed", "abs", "zip", "map", "filter", "isinstance",
    "None", "True", "False",
}


def _swap_bin_operands(n):
    n.left, n.right = n.right, n.left


def _cmp_eq0_to_le1(n):
    n.ops = [ast.LtE()]
    n.comparators = [ast.Constant(value=1)]


def _ret_var_eq_0(n, v):
    n.value = ast.Compare(left=ast.Name(id=v, ctx=ast.Load()), ops=[ast.Eq()], comparators=[ast.Constant(value=0)])


def _for_slice_from(n, seq_v, bound_v):
    n.iter = ast.Subscript(
        value=ast.Name(id=seq_v, ctx=ast.Load()),
        slice=ast.Slice(lower=ast.Name(id=bound_v, ctx=ast.Load()), upper=None, step=None),
        ctx=ast.Load(),
    )


def _mut_tuple_elt(n, ei, mode):
    elts = list(n.slice.elts)
    cur = elts[ei]
    if mode == "+1":
        elts[ei] = ast.BinOp(left=cur, op=ast.Add(), right=ast.Constant(value=1))
    elif mode == "-1":
        elts[ei] = ast.BinOp(left=cur, op=ast.Sub(), right=ast.Constant(value=1))
    elif mode == "strip1":
        elts[ei] = cur.left
    n.slice.elts = elts


def _swap_tuple_2(n):
    e0, e1 = n.slice.elts[0], n.slice.elts[1]
    n.slice.elts = [e1, e0]


def _mut_compare(node, idx, ctx):
    if len(node.ops) != 1:
        return []
    op_cls = type(node.ops[0])
    ln = getattr(node, "lineno", None)
    out = [
        (tier, idx, ln, f"cmp:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "ops", [c()]))
        for nc, rot, tier in CMP_SWAPS.get(op_cls, [])
    ]
    if isinstance(node.ops[0], ast.Eq) and len(node.comparators) == 1 and isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value == 0:
        out.append((2, idx, ln, "cmp:eq0_to_le1", f"L{ln}: == 0 -> <= 1", _cmp_eq0_to_le1))
    return out


def _mut_bin_ou_aug(node, idx, ctx):
    op_cls = type(node.op)
    ln = getattr(node, "lineno", None)
    pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
    suf = "=" if isinstance(node, ast.AugAssign) else ""
    out = [
        (1, idx, ln, f"{pref}:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}{suf}", lambda n, c=nc: setattr(n, "op", c()))
        for nc, rot in BIN_SWAPS.get(op_cls, [])
    ]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Div, ast.FloorDiv)) and ast.dump(node.left) != ast.dump(node.right):
        out.append((2, idx, ln, "bin:swap_operands", f"L{ln}: swap operands", _swap_bin_operands))
    return out


def _mut_boolop(node, idx, ctx):
    op_cls = type(node.op)
    alvo = BOOL_SWAPS.get(op_cls)
    if not alvo:
        return []
    nc, rot = alvo
    ln = getattr(node, "lineno", None)
    return [(1, idx, ln, f"bool:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "op", c()))]


def _mut_attr(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    for de, para in (("append", "extend"), ("extend", "append")):
        if node.attr == de:
            out.append((2, idx, ln, f"tpl_method:{de}->{para}", f"L{ln}: .{de}() -> .{para}()", lambda n, p=para: setattr(n, "attr", p)))
    return out


def _mut_call(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.func, ast.Attribute) and node.func.attr == "pop" and not node.args:
        out.append((2, idx, ln, "tpl:pop_to_pop0", f"L{ln}: .pop() -> .pop(0)", lambda n: setattr(n, "args", [ast.Constant(value=0)])))
        return out
    if not isinstance(node.func, ast.Name):
        return out
    fn = node.func.id
    if fn in CALL_SWAPS:
        nf = CALL_SWAPS[fn]
        out.append((1, idx, ln, f"call:{fn}->{nf}", f"L{ln}: {fn} -> {nf}", lambda n, x=nf: setattr(n.func, "id", x)))
    if fn in ("range", ctx["func_pai"].name):
        for ai, arg in enumerate(node.args):
            if isinstance(arg, ast.Name):
                out.append((2, idx, ln, "call_arg:+1", f"L{ln}: {fn}(..{arg.id}+1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Add(), right=ast.Constant(value=1)))))
                out.append((2, idx, ln, "call_arg:-1", f"L{ln}: {fn}(..{arg.id}-1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Sub(), right=ast.Constant(value=1)))))
            elif isinstance(arg, ast.BinOp) and isinstance(arg.right, ast.Constant) and type(arg.right.value) is int and arg.right.value == 1 and isinstance(arg.op, (ast.Add, ast.Sub)):
                out.append((2, idx, ln, "call_arg:strip1", f"L{ln}: {fn}(..strip1..)", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))
        if fn == ctx["func_pai"].name and len(node.args) >= 2:
            for ai in range(len(node.args) - 1):
                out.append((2, idx, ln, "call_arg:swap", f"L{ln}: {fn}(swap args {ai},{ai+1})", lambda n, i=ai: n.args.__setitem__(slice(i, i + 2), [n.args[i + 1], n.args[i]])))
    return out


def _mut_for(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "enumerate":
        if node.iter.args and isinstance(node.iter.args[0], ast.Name):
            atual = node.iter.args[0].id
            for outro in ctx["vars_func"]:
                if outro != atual:
                    out.append((2, idx, ln, "tpl:for_enum_var_swap", f"L{ln}: enumerate({atual}) -> enumerate({outro})", lambda n, v=outro: setattr(n.iter.args[0], "id", v)))
    elif isinstance(node.iter, ast.Name):
        seq_v = node.iter.id
        for arg_v in ctx["arg_vars"]:
            if arg_v != seq_v:
                out.append((2, idx, ln, "for:slice_from_arg", f"L{ln}: {seq_v} -> {seq_v}[{arg_v}:]", lambda n, s=seq_v, b=arg_v: _for_slice_from(n, s, b)))
    return out


def _mut_constant(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    if isinstance(node.value, bool):
        if isinstance(ctx["parent_map"].get(id(node)), ast.Return):
            return []
        nb = not node.value
        return [(1, idx, ln, f"const:{node.value}->{nb}", f"L{ln}: {node.value} -> {nb}", lambda n, v=nb: setattr(n, "value", v))]
    if type(node.value) is int and node.value in (0, 1):
        pai = ctx["parent_map"].get(id(node))
        em_range = isinstance(pai, ast.Call) and isinstance(pai.func, ast.Name) and pai.func.id == "range"
        if em_range or isinstance(pai, (ast.Subscript, ast.Slice, ast.BinOp, ast.Compare, ast.Return)):
            ni = 1 - node.value
            return [(2, idx, ln, f"const:{node.value}->{ni}", f"L{ln}: {node.value} -> {ni}", lambda n, v=ni: setattr(n, "value", v))]
    return []


def _mut_cond_branch(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
        return [(2, idx, ln, "while:cond_var", f"L{ln}: while True -> while {v}", lambda n, vv=v: setattr(n, "test", ast.Name(id=vv, ctx=ast.Load()))) for v in ctx["vars_func"]]
    if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
        return [(2, idx, ln, "unary:remove_not", f"L{ln}: remove 'not'", lambda n: setattr(n, "test", n.test.operand))]
    return [(2, idx, ln, "unary:add_not", f"L{ln}: add 'not'", lambda n: setattr(n, "test", ast.UnaryOp(op=ast.Not(), operand=n.test)))]


def _mut_return(node, idx, ctx):
    if not (isinstance(node.value, ast.Constant) and isinstance(node.value.value, bool)):
        return []
    ln = getattr(node, "lineno", None)
    nb = not node.value.value
    out = [(1, idx, ln, f"const:{node.value.value}->{nb}", f"L{ln}: return {node.value.value} -> {nb}", lambda n, v=nb: setattr(n, "value", ast.Constant(value=v)))]
    for v in ctx["vars_func"]:
        out.append((2, idx, ln, "ret:var_eq_0", f"L{ln}: return {v} == 0", lambda n, vv=v: _ret_var_eq_0(n, vv)))
    return out


def _mut_assign(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    if isinstance(node.value, ast.Name):
        return [
            (2, idx, ln, "assign:var-1", f"L{ln}: {node.value.id} -> {node.value.id} - 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Sub(), right=ast.Constant(value=1)))),
            (2, idx, ln, "assign:var+1", f"L{ln}: {node.value.id} -> {node.value.id} + 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Add(), right=ast.Constant(value=1)))),
        ]
    if isinstance(node.value, ast.BinOp) and isinstance(node.value.right, ast.Constant) and type(node.value.right.value) is int and node.value.right.value == 1 and isinstance(node.value.op, (ast.Add, ast.Sub)):
        return [(2, idx, ln, "assign:strip1", f"L{ln}: remove +/- 1", lambda n: setattr(n, "value", n.value.left))]
    return []


def _mut_subscript(node, idx, ctx):
    if not isinstance(node.slice, ast.Tuple):
        return []
    ln = getattr(node, "lineno", None)
    out = []
    elts = node.slice.elts
    for ei, elt in enumerate(elts):
        if isinstance(elt, ast.Name):
            out.append((2, idx, ln, "tuple_idx:+1", f"L{ln}: idx[{ei}] {elt.id}+1", lambda n, e=ei: _mut_tuple_elt(n, e, "+1")))
            out.append((2, idx, ln, "tuple_idx:-1", f"L{ln}: idx[{ei}] {elt.id}-1", lambda n, e=ei: _mut_tuple_elt(n, e, "-1")))
        elif isinstance(elt, ast.BinOp) and isinstance(elt.right, ast.Constant) and type(elt.right.value) is int and elt.right.value == 1 and isinstance(elt.op, (ast.Add, ast.Sub)):
            out.append((2, idx, ln, "tuple_idx:strip1", f"L{ln}: idx[{ei}] strip +/-1", lambda n, e=ei: _mut_tuple_elt(n, e, "strip1")))
    if len(elts) == 2 and ast.dump(elts[0]) != ast.dump(elts[1]):
        out.append((2, idx, ln, "tuple_idx:swap", f"L{ln}: swap tuple idx", _swap_tuple_2))
    return out


def _mut_name_swap(node, idx, ctx):
    if not isinstance(node.ctx, ast.Load):
        return []
    pai = ctx["parent_map"].get(id(node))
    em_alvo = (
        (isinstance(pai, ast.For) and node is pai.iter)
        or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
        or (isinstance(pai, ast.Call) and node in pai.args)
        or (isinstance(pai, ast.Return) and node is pai.value)
    )
    if not em_alvo or node.id not in ctx["vars_func"] or not (2 <= len(ctx["vars_func"]) <= 10):
        return []
    ln = getattr(node, "lineno", None)
    return [(3, idx, ln, "var:swap", f"L{ln}: var '{node.id}' -> '{outro}'", lambda n, v=outro: setattr(n, "id", v)) for outro in ctx["vars_func"] if outro != node.id]


DISPATCH_MUTADORES = {
    ast.Compare: _mut_compare,
    ast.BinOp: _mut_bin_ou_aug,
    ast.AugAssign: _mut_bin_ou_aug,
    ast.BoolOp: _mut_boolop,
    ast.Attribute: _mut_attr,
    ast.Call: _mut_call,
    ast.For: _mut_for,
    ast.Constant: _mut_constant,
    ast.If: _mut_cond_branch,
    ast.While: _mut_cond_branch,
    ast.Return: _mut_return,
    ast.Assign: _mut_assign,
    ast.Subscript: _mut_subscript,
    ast.Name: _mut_name_swap,
}


def extrair_candidatos_funil(
    cirurgiao: MEABugSurgeonQuix,
    orig_code: str,
    regras_permitidas: set[str],
    ressonancia_qrag: dict[str, float],
    sbfl_scores: dict[int, float] | None = None,
    ln_prioritaria: int | None = None,
    limite: int = MAX_VARS_QUBO
) -> tuple[ast.Module | None, list[dict]]:
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return None, []

    nodes = list(ast.walk(tree))
    node_to_idx = {id(n): i for i, n in enumerate(nodes)}
    parent_map = {id(ch): p for p in nodes for ch in ast.iter_child_nodes(p)}

    vars_por_func, args_por_func = {}, {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            args_f = [a.arg for a in n.args.args]
            vs = list(args_f)
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vs:
                    vs.append(sub.id)
            args_por_func[id(n)] = [v for v in args_f if v not in BUILTINS_IGNORAR]
            vars_por_func[id(n)] = [v for v in vs if v not in BUILTINS_IGNORAR]

    def func_pai(n):
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    brutos = []
    for idx, node in enumerate(nodes):
        handler = DISPATCH_MUTADORES.get(type(node))
        f_pai = func_pai(node) if handler else None
        if f_pai is None:
            continue
        ctx = {
            "func_pai": f_pai,
            "arg_vars": args_por_func.get(id(f_pai), []),
            "vars_func": vars_por_func.get(id(f_pai), []),
            "parent_map": parent_map,
        }
        for item in handler(node, idx, ctx):
            if item[3] in regras_permitidas:
                brutos.append(item)

    def score_inicial(item):
        tier, idx, ln, rid, _, _ = item
        sbfl = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        res = ressonancia_qrag.get(rid, 0.0)
        return (tier - min(1.6, res * 2.0), -sbfl, -res, idx)

    brutos.sort(key=score_inicial)

    candidatos = []
    vistos = {orig_code.strip()}
    for tier, idx, ln, rid, desc, mut_fn in brutos:
        if len(candidatos) >= limite:
            break
        tree_mut = copy.deepcopy(tree)
        mut_fn(list(ast.walk(tree_mut))[idx])
        ast.fix_missing_locations(tree_mut)
        try:
            cand = cirurgiao._unparse_preservando_header(tree_mut, orig_code)
        except Exception:
            cand = ast.unparse(tree_mut)
        chave = cand.strip()
        if chave in vistos:
            continue
        try:
            compile(cand, "<mut>", "exec")
        except SyntaxError:
            continue
        vistos.add(chave)

        anc = set()
        cur = nodes[idx]
        while cur is not None:
            anc.add(node_to_idx[id(cur)])
            cur = parent_map.get(id(cur))

        sbfl_val = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        candidatos.append({
            "idx": idx, "ln": ln, "tier": tier, "rid": rid, "desc": desc, "mut_fn": mut_fn,
            "code": cand, "sbfl": sbfl_val, "res": ressonancia_qrag.get(rid, 0.0), "ancestors": anc,
        })
    return tree, candidatos


def compor_mutacoes_qubo(cirurgiao, tree_base, orig_code, candidatos, ativos):
    if len(ativos) == 1:
        return candidatos[ativos[0]]["code"]
    tree_mut = copy.deepcopy(tree_base)
    nodes_mut = list(ast.walk(tree_mut))
    for obj, fn in [(nodes_mut[candidatos[i]["idx"]], candidatos[i]["mut_fn"]) for i in ativos]:
        fn(obj)
    ast.fix_missing_locations(tree_mut)
    try:
        cand = cirurgiao._unparse_preservando_header(tree_mut, orig_code)
    except Exception:
        cand = ast.unparse(tree_mut)
    try:
        compile(cand, "<qubo_combo>", "exec")
        return cand
    except SyntaxError:
        return None


# ==============================================================================
# ESTÁGIO 3: RESOLVEDOR FUNIL + ANNEALER QUBO
# ==============================================================================
def resolver_caso_funil(
    brain: QuantumBrain,
    cirurgiao: MEABugSurgeonQuix,
    qrag: QuantumFractalMemory1M | None,
    memoria: dict,
    pasta: Path,
    prog_name: str,
    test_file: str
) -> dict:
    t0 = time.perf_counter()
    brain.reset(math.pi / 2)
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # -------------------------------------------------------------------------
    # TIER 1: GIBBERLINK RAM (Busca de vacina exata em microssegundos)
    # -------------------------------------------------------------------------
    try:
        from mea.memory import UnifiedMemoryManager
        memory_manager = UnifiedMemoryManager()
        ok_init, saida_init, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=3.0)
        if not ok_init:
            vaccines = memory_manager.long_term.fetch_vaccines(saida_init, theta=brain.theta)
            if isinstance(vaccines, dict) and vaccines:
                for _, data in vaccines.items():
                    patch_ram = data.get("vaccine", "") if isinstance(data, dict) else data
                    if isinstance(patch_ram, str) and len(patch_ram) > 10:
                        prog_path.write_text(patch_ram, encoding="utf-8")
                        ok_ram, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                        prog_path.write_text(orig_code, encoding="utf-8")
                        if ok_ram:
                            return {
                                "ok": True, "tipo": "TIER-1 RAM", 
                                "ms": round((time.perf_counter() - t0) * 1000, 2), 
                                "anneals": 0, "recall_ms": 0.0, 
                                "sintoma": "RAM_VACCINE", "rule_id": "ram_vaccine", "desc": "Gibberlink RAM"
                            }
    except Exception:
        pass

    # 1. Crash AST
    modificou = False
    ln_prioritaria = None
    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
        if ok:
            fixed = prog_path.read_text(encoding="utf-8-sig")
            escrever_seguro(prog_path, orig_code)
            if t_mea > 1:
                registrar_vitoria(memoria, prog_name, "RUNTIME_EXC", "crash:runtime_ast", "Crash AST", orig_code, fixed)
            return {"ok": True, "tipo": "CRASH", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": 0.0, "sintoma": "RUNTIME_EXC", "rule_id": "crash:runtime_ast", "desc": "Crash AST"}
        matches = re.findall(rf'{re.escape(prog_name)}\.py:(\d+):', saida)
        if matches and ln_prioritaria is None:
            ln_prioritaria = int(matches[-1])
        if timed_out:
            break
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
        escrever_seguro(prog_path, novo_cod)
        modificou = True

    if modificou:
        escrever_seguro(prog_path, orig_code)

    avaliador = AvaliadorRapidoRAM(pasta, prog_path, test_file)
    if not avaliador.suporta_ram:
        return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": 0.0, "sintoma": "NO_RAM", "fit": "0/?"}

    # Avaliação diagnóstica inicial
    base_ev = avaliador.avaliar(orig_code, coletar_sbfl=True, budget_total=2.0)
    sbfl_scores = base_ev["sbfl"]
    best_passed = base_ev["passed"]
    total_casos = base_ev["total"]
    if base_ev["first_err"] and base_ev["first_err"][1] is not None:
        ln_prioritaria = base_ev["first_err"][1]

    # Estágio 1: Sintoma
    sintoma = diagnosticar_sintoma_log(base_ev["first_err"])

    # Estágio 2: Funil Semântico Q-RAG 1M
    res_qrag, regras_permitidas, recall_ms = consultar_qrag_funil(qrag, orig_code, sintoma, top_k_regras=10)

    # Extração de candidatos focados
    tree_base, cands = extrair_candidatos_funil(
        cirurgiao, orig_code, regras_permitidas, res_qrag,
        sbfl_scores=sbfl_scores, ln_prioritaria=ln_prioritaria, limite=MAX_VARS_QUBO
    )
    n_vars = len(cands)
    if tree_base is None or n_vars == 0:
        return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": recall_ms, "sintoma": sintoma, "fit": f"{best_passed}/{total_casos}"}

    # Estágio 3: QUBO Condensado (Energia orientada por SBFL + Q-RAG + Sintoma)
    Q: dict[tuple[int, int], float] = {}
    conflitos: set[tuple[int, int]] = set()
    for i, ci in enumerate(cands):
        Q[(i, i)] = round(0.5 * ci["tier"] - 2.4 * ci["sbfl"] - 2.2 * ci["res"], 4)

    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            ci, cj = cands[i], cands[j]
            if (ci["idx"] in cj["ancestors"]) or (cj["idx"] in ci["ancestors"]):
                Q[(i, j)] = 50.0
                conflitos.add((i, j))
            elif ci["ln"] == cj["ln"]:
                Q[(i, j)] = 10.0
            else:
                Q[(i, j)] = 4.2

    testados_single = set()
    testados_combos = set()
    qubo_calls = 0

    for _ in range(MAX_QUBO_ROUNDS):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1 and i < n_vars)
        if not ativos:
            break

        chave_combo = tuple(ativos)
        # Anti-estagnação
        if all(i in testados_single for i in ativos) and (len(ativos) == 1 or chave_combo in testados_combos):
            for i in ativos:
                Q[(i, i)] += 14.0
            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0
            continue

        # Avaliação de 1-Step
        for i in ativos:
            if i in testados_single:
                continue
            testados_single.add(i)
            ev = avaliador.avaliar(cands[i]["code"], coletar_sbfl=False, budget_total=1.5)
            quase_timeout = ev.get("had_timeout") and ev["passed"] >= max(1, total_casos - 1)

            if ev["ok"] or quase_timeout:
                escrever_seguro(prog_path, cands[i]["code"])
                ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                escrever_seguro(prog_path, orig_code)
                if ok_sub:
                    brain.pulse(True, severity=0.1)
                    registrar_vitoria(memoria, prog_name, sintoma, cands[i]["rid"], cands[i]["desc"], orig_code, cands[i]["code"])
                    ms = round((time.perf_counter() - t0) * 1000, 2)
                    return {
                        "ok": True, "tipo": "QUBO_1P", "ms": ms, "anneals": qubo_calls,
                        "recall_ms": recall_ms, "sintoma": sintoma, "rule_id": cands[i]["rid"], "desc": cands[i]["desc"]
                    }

            if ev["passed"] > best_passed:
                ganho = (ev["passed"] - best_passed) / max(1, total_casos)
                best_passed = ev["passed"]
                brain.pulse(True, severity=0.2)
                # Reforço cooperativo: ancora i e abre sinergia negativa com outras linhas
                Q[(i, i)] = Q[(i, i)] - 6.0 - 3.0 * ganho
                for j in range(n_vars):
                    if j != i:
                        a, b = min(i, j), max(i, j)
                        if (a, b) not in conflitos:
                            Q[(a, b)] = -0.9
            else:
                brain.pulse(False, severity=0.12)
                Q[(i, i)] += 14.0

        # Avaliação Multi-Passo (Combos simultâneos escolhidos pelo Annealer)
        if len(ativos) >= 2 and chave_combo not in testados_combos:
            testados_combos.add(chave_combo)
            tem_conflito = any((ativos[a], ativos[b]) in conflitos for a in range(len(ativos)) for b in range(a + 1, len(ativos)))
            cand_combo = None if tem_conflito else compor_mutacoes_qubo(cirurgiao, tree_base, orig_code, cands, ativos)
            if cand_combo is not None:
                ev_c = avaliador.avaliar(cand_combo, coletar_sbfl=False, budget_total=1.5)
                quase_timeout_c = ev_c.get("had_timeout") and ev_c["passed"] >= max(1, total_casos - 1)
                if ev_c["ok"] or quase_timeout_c:
                    escrever_seguro(prog_path, cand_combo)
                    ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                    escrever_seguro(prog_path, orig_code)
                    if ok_sub:
                        brain.pulse(True, severity=0.1)
                        rid_c = "+".join(cands[i]["rid"] for i in ativos)
                        desc_c = " + ".join(cands[i]["desc"] for i in ativos)
                        registrar_vitoria(memoria, prog_name, sintoma, rid_c, desc_c, orig_code, cand_combo)
                        ms = round((time.perf_counter() - t0) * 1000, 2)
                        return {
                            "ok": True, "tipo": "QUBO_MULTI", "ms": ms, "anneals": qubo_calls,
                            "recall_ms": recall_ms, "sintoma": sintoma, "rule_id": rid_c, "desc": desc_c
                        }

            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0

    escrever_seguro(prog_path, orig_code)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"ok": False, "ms": ms, "anneals": qubo_calls, "recall_ms": recall_ms, "sintoma": sintoma, "fit": f"{best_passed}/{total_casos}"}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    qrag = None
    if QRAG_CACHE_DIR.exists() and (QRAG_CACHE_DIR / "meta_regras.json").exists():
        qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(QRAG_CACHE_DIR))
        qrag.warmup()
        print(f"🔮 [QRAG 1M] Snapshot carregado com sucesso de `{QRAG_CACHE_DIR}`.")
    else:
        print("⚠️ [AVISO] Snapshot do Q-RAG não encontrado. Operando com regras de salvaguarda.")

    brain = QuantumBrain()
    cirurgiao = MEABugSurgeonQuix()
    memoria = carregar_memoria()
    testes = [tf for tf in sorted(TESTS_DIR.glob("test_*.py")) if (PROGS_DIR / f"{tf.stem.replace('test_', '', 1)}.py").exists()]

    print("=" * 120)
    print(f"🧠⚡ BENCHMARK QUIXBUGS ZERO-LLM — ARQUITETURA DE FUNIL (LOG + Q-RAG 1M + QUANTUM ANNEALER)")
    print("=" * 120, flush=True)

    # Limpeza preventiva de módulos temporários
    for mod_k, mod_v in list(sys.modules.items()):
        mf = str(getattr(mod_v, "__file__", "") or "")
        if "quix_" in mf or mod_k.startswith(("python_programs", "python_testcases", "test_")) or mod_k in ("node", "conftest", "load_testdata"):
            sys.modules.pop(mod_k, None)
    sys.path[:] = [p for p in sys.path if "quix_" not in p]

    ok_total = 0
    qubo_1p = 0
    qubo_multi = 0
    crash_ok = 0
    total_anneals = 0
    recalls = []

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_funnel"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, tf in enumerate(testes, 1):
            prog = tf.stem.replace("test_", "", 1)
            res = resolver_caso_funil(brain, cirurgiao, qrag, memoria, pasta_tmp, prog, f"python_testcases/{tf.name}")
            total_anneals += res["anneals"]
            if res["recall_ms"] > 0:
                recalls.append(res["recall_ms"])

            sintoma_tag = f"[{res['sintoma']:<14}]"
            if res["ok"]:
                ok_total += 1
                if res["tipo"] == "CRASH":
                    crash_ok += 1
                elif res["tipo"] == "QUBO_1P":
                    qubo_1p += 1
                elif res["tipo"] == "QUBO_MULTI":
                    qubo_multi += 1

                q_txt = f"QRAG:{res['recall_ms']:4.1f}ms" if res["recall_ms"] > 0 else "QRAG: --- "
                print(f"[{idx:02d}/{len(testes)}] [{prog:<25}] ✅ {res['tipo']:<10} | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | {q_txt} | {sintoma_tag} `{res['rule_id']}`", flush=True)
            else:
                q_txt = f"QRAG:{res['recall_ms']:4.1f}ms" if res["recall_ms"] > 0 else "QRAG: --- "
                print(f"[{idx:02d}/{len(testes)}] [{prog:<25}] ❌ NÃO RESOLVIDO | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | {q_txt} | {sintoma_tag} Fit:{res['fit']}", flush=True)

    med_rec = round(sum(recalls) / max(1, len(recalls)), 2)
    print("\n" + "=" * 120)
    print("📊 PLACAR FINAL: FUNIL HIERÁRQUICO ZERO-LLM (LOG + Q-RAG 1M + QUANTUM ANNEALER)")
    print("=" * 120)
    print(f"🏆 Taxa de Resolução Zero-LLM : {ok_total}/{len(testes)} ({ok_total/len(testes)*100:.1f}%)")
    print(f"   ├── ⚡ Crash AST           : {crash_ok}")
    print(f"   ├── ⚛️ QUBO 1-Passo        : {qubo_1p}")
    print(f"   └── ⚛️⚛️ QUBO Multi-Passos   : {qubo_multi}")
    print(f"🔒 Casos Não Resolvidos       : {len(testes) - ok_total}")
    print(f"⚡ Total de Anneals Utilizados : {total_anneals} (Convergência ultra-rápida)")
    print(f"🔮 Latência Média Q-RAG 1M    : {med_rec} ms")
    print("=" * 120)


if __name__ == "__main__":
    main()