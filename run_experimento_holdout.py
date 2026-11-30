# -*- coding: utf-8 -*-
"""
EXPERIMENTO CIENTÍFICO HOLD-OUT (TREINO ≠ TESTE CEGO) — 100% ZERO-LLM
• Fold A (20 casos pares): MEA aprende regras AST + vetores associativos `(sintoma + AST) -> regra`
• Fold B (20 casos ímpares INÉDITOS):
    1) Baseline Cego (sem memória / sem templates do Fold A)
    2) Pós-Aprendizado (com memória associativa e templates transferidos do Fold A -> QUBO QuantumBrain)
"""

import ast
import contextlib
import copy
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

import numpy as np
import mea
from mea.ast_coder import MEABugSurgeon

SRC_QUANTUM_MEA = Path(r"C:\Mea_bot_git_Qauntum100%\mea")
if str(SRC_QUANTUM_MEA) not in sys.path:
    sys.path.insert(0, str(SRC_QUANTUM_MEA))
try:
    mea.__path__.append(str(SRC_QUANTUM_MEA))
except Exception:
    mea.__path__ = list(mea.__path__) + [str(SRC_QUANTUM_MEA)]

from mea.quantum_brain import QuantumBrain
from mea import DestiladorAST, DreamTrainer, QuantumFractalMemory1M, gerar_mutacoes_estruturais_v4

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
CORRECT_DIR = QUIX_DIR / "correct_python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
HOLDOUT_MEM_PATH = Path("mea_holdout_memory.json")

MAX_VARS_QUBO = 90
MAX_QUBO_ROUNDS = 35

# Habilidades mínimas iniciais (antes de aprender no Fold A)
REGRAS_BASE_MINIMA = {
    "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:Gt->GtE", "cmp:GtE->Gt",
    "cmp:Eq->NotEq", "cmp:NotEq->Eq",
    "bin:Add->Sub", "bin:Sub->Add",
    "bool:And->Or", "bool:Or->And",
}

VOCAB_FEATURES = [
    "err:TIMEOUT", "err:OFF_BY_ONE", "err:ORDER_MISMATCH", "err:BOOL_FLIP",
    "err:STRUCT_NESTING", "err:RUNTIME_EXC", "err:ASSERT_OTHER",
    "ast:while", "ast:for", "ast:recursion", "ast:dict", "ast:set",
    "ast:listcomp", "ast:bitwise", "ast:augassign", "ast:enumerate",
    "ast:tuple_sub", "ast:return_bool", "ast:yield", "ast:slice",
]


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


# ==============================================================================
# SINTOMA DE LOG + VETOR ASSOCIATIVO (COSINE MEMORY)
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


def vetorizar_contexto(codigo: str, sintoma: str) -> np.ndarray:
    tags = {f"err:{sintoma}"}
    try:
        tree = ast.parse(codigo)
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        for n in ast.walk(tree):
            if isinstance(n, ast.While):
                tags.add("ast:while")
            elif isinstance(n, ast.For):
                tags.add("ast:for")
                if isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "enumerate":
                    tags.add("ast:enumerate")
            elif isinstance(n, ast.Dict):
                tags.add("ast:dict")
            elif isinstance(n, ast.Set):
                tags.add("ast:set")
            elif isinstance(n, ast.ListComp):
                tags.add("ast:listcomp")
            elif isinstance(n, ast.AugAssign):
                tags.add("ast:augassign")
                if isinstance(n.op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
                    tags.add("ast:bitwise")
            elif isinstance(n, ast.BinOp) and isinstance(n.op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
                tags.add("ast:bitwise")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs:
                tags.add("ast:recursion")
            elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple):
                tags.add("ast:tuple_sub")
            elif isinstance(n, ast.Slice):
                tags.add("ast:slice")
            elif isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, bool):
                tags.add("ast:return_bool")
            elif isinstance(n, (ast.Yield, ast.YieldFrom)):
                tags.add("ast:yield")
    except SyntaxError:
        pass

    vec = np.array([1.0 if f in tags else 0.0 for f in VOCAB_FEATURES], dtype=np.float64)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def calcular_ressonancia_memoria(memoria: dict, codigo: str, sintoma: str) -> dict[str, float]:
    """Calcula ressonância associativa por cosseno entre o caso atual e episódios aprendidos no Fold A."""
    q_vec = vetorizar_contexto(codigo, sintoma)
    scores: dict[str, float] = {}
    for ep in memoria.get("episodios", []):
        ep_vec = np.array(ep["vec"], dtype=np.float64)
        sim = float(np.dot(q_vec, ep_vec))
        if sim > 0.2:
            rid = ep["rule_id"]
            scores[rid] = scores.get(rid, 0.0) + sim
    return scores


# ==============================================================================
# AVALIADOR RÁPIDO EM RAM + SBFL OCHIAI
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
# DESPACHO DECLARATIVO DE HABILIDADES AST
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
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and ast.dump(node.left) != ast.dump(node.right):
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
        pai = ctx["parent_map"].get(id(node))
        if isinstance(pai, ast.Return):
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
    ast.Name: _mut_name_swap,
}


def extrair_candidatos_ast(
    cirurgiao: MEABugSurgeonQuix,
    orig_code: str,
    regras_permitidas: set[str] | None = None,
    ressonancia: dict[str, float] | None = None,
    sbfl_scores: dict[int, float] | None = None,
    ln_prioritaria: int | None = None,
    limite: int = MAX_VARS_QUBO,
) -> tuple[ast.Module | None, list[dict]]:
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return None, []

    nodes = list(ast.walk(tree))
    node_to_idx = {id(n): i for i, n in enumerate(nodes)}
    parent_map: dict[int, ast.AST] = {}
    for p in nodes:
        for ch in ast.iter_child_nodes(p):
            parent_map[id(ch)] = p

    vars_por_func: dict[int, list[str]] = {}
    args_por_func: dict[int, list[str]] = {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            args_f = [a.arg for a in n.args.args]
            vs = list(args_f)
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vs:
                    vs.append(sub.id)
            args_por_func[id(n)] = [v for v in args_f if v not in BUILTINS_IGNORAR]
            vars_por_func[id(n)] = [v for v in vs if v not in BUILTINS_IGNORAR]

    def func_pai(n: ast.AST) -> ast.FunctionDef | None:
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    brutos = []
    for idx, node in enumerate(nodes):
        handler = DISPATCH_MUTADORES.get(type(node))
        if handler is None:
            continue
        f_pai = func_pai(node)
        if f_pai is None:
            continue
        ctx = {
            "func_pai": f_pai,
            "arg_vars": args_por_func.get(id(f_pai), []),
            "vars_func": vars_por_func.get(id(f_pai), []),
            "parent_map": parent_map,
        }
        for item in handler(node, idx, ctx):
            if regras_permitidas is None or item[3] in regras_permitidas:
                brutos.append(item)

    res_map = ressonancia or {}

    def score_inicial(item):
        tier, idx, ln, rid, _, _ = item
        sbfl = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        res = res_map.get(rid, 0.0)
        return (tier - min(1.5, res), -sbfl, -res, idx)

    brutos.sort(key=score_inicial)

    candidatos: list[dict] = []
    vistos: set[str] = {orig_code.strip()}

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
            "idx": idx,
            "ln": ln,
            "tier": tier,
            "rid": rid,
            "desc": desc,
            "mut_fn": mut_fn,
            "code": cand,
            "sbfl": sbfl_val,
            "res": res_map.get(rid, 0.0),
            "ancestors": anc,
        })

    return tree, candidatos


# ==============================================================================
# EXECUTOR HOLD-OUT COM QUANTUM BRAIN + QUBO
# ==============================================================================
def rodar_caso(
    brain: QuantumBrain,
    cirurgiao: MEABugSurgeonQuix,
    pasta: Path,
    prog_name: str,
    test_file: str,
    regras_permitidas: set[str] | None,
    memoria: dict | None,
    destilador=None,
    qrag_mem=None,
) -> dict:
    t0 = time.perf_counter()
    brain.reset(math.pi / 2)
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # 1. Crash AST
    modificou = False
    ln_prioritaria: int | None = None
    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
        if ok:
            fixed = prog_path.read_text(encoding="utf-8-sig")
            return {"ok": True, "tipo": "CRASH", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "rule_id": "crash:runtime_ast", "desc": "Crash AST", "sintoma": "RUNTIME_EXC", "orig": orig_code, "fixed": fixed}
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
        return {"ok": False, "tipo": "NO_RAM", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "fit": "0/?", "sintoma": "NO_RAM"}

    base_ev = avaliador.avaliar(orig_code, coletar_sbfl=True, budget_total=2.0)
    sbfl_scores = base_ev["sbfl"]
    best_passed = base_ev["passed"]
    total_casos = base_ev["total"]
    if base_ev["first_err"] and base_ev["first_err"][1] is not None:
        ln_prioritaria = base_ev["first_err"][1]

    sintoma = diagnosticar_sintoma_log(base_ev["first_err"])
    ressonancia = calcular_ressonancia_memoria(memoria, orig_code, sintoma) if memoria else {}

    tree_base, cands = extrair_candidatos_ast(
        cirurgiao, orig_code, regras_permitidas=regras_permitidas, ressonancia=ressonancia,
        sbfl_scores=sbfl_scores, ln_prioritaria=ln_prioritaria, limite=MAX_VARS_QUBO,
    )
    vistos_cands = {c["code"].strip() for c in cands}
    extras_pool = []
    if destilador is not None:
        err_txt_d = str(base_ev["first_err"][0]) if base_ev.get("first_err") else sintoma
        for cod_d, rid_d, desc_d in destilador.gerar_candidatos(orig_code, ignorar_asserts=True, erro_txt=err_txt_d, qrag=qrag_mem):
            extras_pool.append((0, cod_d, rid_d, desc_d, 1.5))
    def _tier_real_v4(rid_s: str) -> int:
        if rid_s.startswith("distill:"):
            return 0
        if rid_s.startswith(("cmp:", "bin:", "aug:", "bool:", "unary:", "const:", "while:", "set_guard:", "slice:loop_skip")):
            return 1
        if rid_s.startswith(("var:swap", "call:to_var", "tpl:")):
            return 3
        return 2

    for cod_v4, rid_v4, desc_v4 in gerar_mutacoes_estruturais_v4(orig_code, cirurgiao=cirurgiao, ln_prio=ln_prioritaria, limite=160):
        if regras_permitidas is None or rid_v4 in regras_permitidas:
            extras_pool.append((_tier_real_v4(rid_v4), cod_v4, rid_v4, desc_v4, float(ressonancia.get(rid_v4, 0.0))))
    for k_ex, (tier_ex, cod_ex, rid_ex, desc_ex, res_ex) in enumerate(extras_pool):
        if len(cands) >= MAX_VARS_QUBO:
            break
        if cod_ex.strip() in vistos_cands:
            continue
        vistos_cands.add(cod_ex.strip())
        m_ln = re.match(r"L(\d+):", desc_ex or "")
        ln_ex = int(m_ln.group(1)) if m_ln else None
        sbfl_ex = (sbfl_scores or {}).get(ln_ex, 0.0) + (1.0 if (ln_prioritaria is not None and ln_ex == ln_prioritaria) else 0.0)
        cands.append({
            "idx": 10000 + k_ex, "ln": ln_ex, "tier": tier_ex, "rid": rid_ex, "desc": desc_ex,
            "mut_fn": None, "code": cod_ex, "sbfl": sbfl_ex, "res": res_ex, "ancestors": set(),
        })
    n_vars = len(cands)
    if tree_base is None or n_vars == 0:
        return {"ok": False, "tipo": "FALHA", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "fit": f"{best_passed}/{total_casos}", "sintoma": sintoma}

    Q: dict[tuple[int, int], float] = {}
    conflitos: set[tuple[int, int]] = set()
    cands.sort(key=lambda c: (c["tier"], -c["sbfl"], -c["res"]))
    cands = cands[:MAX_VARS_QUBO]
    n_vars = len(cands)
    for i, ci in enumerate(cands):
        peso_tier = {0: -3.0, 1: -1.5, 2: 0.8, 3: 2.8}.get(ci["tier"], 1.0)
        Q[(i, i)] = round(peso_tier - 2.0 * ci["sbfl"] - 1.2 * min(2.0, ci["res"]), 4)
    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            ci, cj = cands[i], cands[j]
            if (ci["idx"] in cj["ancestors"]) or (cj["idx"] in ci["ancestors"]):
                Q[(i, j)] = 50.0
                conflitos.add((i, j))
            elif ci["ln"] == cj["ln"]:
                Q[(i, j)] = 10.0
            else:
                Q[(i, j)] = 4.5

    testados_single: set[int] = set()
    qubo_calls = 0

    t_qubo = time.perf_counter()
    for _ in range(MAX_QUBO_ROUNDS):
        if (time.perf_counter() - t_qubo) > 12.0:
            break
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1 and i < n_vars)
        if not ativos:
            break

        if all(i in testados_single for i in ativos):
            for i in ativos:
                Q[(i, i)] += 14.0
            continue

        for i in ativos:
            if i in testados_single:
                continue
            testados_single.add(i)
            ev = avaliador.avaliar(cands[i]["code"], coletar_sbfl=False, budget_total=0.5)
            quase_timeout = (ev.get("had_timeout") and ev["passed"] >= max(1, total_casos - 1)) or (base_ev.get("had_timeout") and ev.get("had_timeout") and ev["passed"] >= 1)
            if ev["ok"] or quase_timeout:
                escrever_seguro(prog_path, cands[i]["code"])
                ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                escrever_seguro(prog_path, orig_code)
                if ok_sub:
                    brain.pulse(True, severity=0.1)
                    return {
                        "ok": True,
                        "tipo": "QUBO",
                        "ms": round((time.perf_counter() - t0) * 1000, 2),
                        "anneals": qubo_calls,
                        "rule_id": cands[i]["rid"],
                        "desc": cands[i]["desc"],
                        "sintoma": sintoma,
                        "orig": orig_code,
                        "fixed": cands[i]["code"],
                    }
            if ev["passed"] > best_passed:
                best_passed = ev["passed"]
                brain.pulse(True, severity=0.2)
            else:
                brain.pulse(False, severity=0.12)
            Q[(i, i)] += 14.0

    escrever_seguro(prog_path, orig_code)
    return {"ok": False, "tipo": "FALHA", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": qubo_calls, "fit": f"{best_passed}/{total_casos}", "sintoma": sintoma}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    brain = QuantumBrain()
    if not brain.annealer:
        print("❌ MEAAnnealerSolver não carregou.")
        return

    cirurgiao = MEABugSurgeonQuix()
    testes_validos = [
        tf for tf in sorted(TESTS_DIR.glob("test_*.py"))
        if (PROGS_DIR / f"{tf.stem.replace('test_', '', 1)}.py").exists()
    ]

    fold_a = [tf for i, tf in enumerate(testes_validos) if i % 2 == 0]  # 20 Treino
    fold_b = [tf for i, tf in enumerate(testes_validos) if i % 2 == 1]  # 20 Teste Cego Inédito

    memoria_aprendida = {"regras_descobertas": sorted(REGRAS_BASE_MINIMA), "episodios": []}
    regras_aprendidas: set[str] = set(REGRAS_BASE_MINIMA)

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_holdout"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))
        qrag_mem = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag_mem.warmup()
        dist_path_tmp = Path(tmp) / "dist_holdout.json"
        DreamTrainer(qrag=qrag_mem, db_path=dist_path_tmp).treinar_rapido()
        dist_tmp = DestiladorAST(db_path=dist_path_tmp)

        # ======================================================================
        # FASE 1: TREINO NO FOLD A (20 CASOS PARES) — NUNCA TOCA NO FOLD B!
        # ======================================================================
        print("=" * 112)
        print(f"🎓 FASE 1 — TREINO NO FOLD A ({len(fold_a)} casos) | Explorando e abstraindo regras sem tocar no Fold B")
        print("=" * 112, flush=True)

        acertos_a = 0
        for idx, tf in enumerate(fold_a, 1):
            prog = tf.stem.replace("test_", "", 1)
            res = rodar_caso(brain, cirurgiao, pasta_tmp, prog, f"python_testcases/{tf.name}", regras_permitidas=None, memoria=None)
            if res["ok"]:
                acertos_a += 1
                regras_aprendidas.add(res["rule_id"])
                vec = vetorizar_contexto(res["orig"], res["sintoma"]).tolist()
                memoria_aprendida["episodios"].append({
                    "sintoma": res["sintoma"],
                    "rule_id": res["rule_id"],
                    "vec": vec,
                })
                dist_tmp.destilar_e_salvar(res["orig"], res["fixed"], origem=res["rule_id"], erro_txt=res["sintoma"])
                print(f"[A {idx:02d}/{len(fold_a)}] [{prog:<25}] ✅ APRENDEU `{res['rule_id']}` ({res['sintoma']}) em {res['anneals']} anneals", flush=True)
            else:
                print(f"[A {idx:02d}/{len(fold_a)}] [{prog:<25}] ➖ Sem solução ({res['sintoma']} | Fit:{res['fit']})", flush=True)

        novas_regras = sorted(regras_aprendidas - REGRAS_BASE_MINIMA)
        memoria_aprendida["regras_descobertas"] = sorted(regras_aprendidas)
        HOLDOUT_MEM_PATH.write_text(json.dumps(memoria_aprendida, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n📚 Fold A concluiu: {acertos_a}/{len(fold_a)} | Novas habilidades descobertas no Treino: {novas_regras}\n", flush=True)

        # ======================================================================
        # FASE 2A: TESTE CEGO NO FOLD B (20 CASOS INÉDITOS) — BASELINE SEM MEMÓRIA
        # ======================================================================
        print("=" * 112)
        print(f"🧪 FASE 2A — PROVA CEGA NO FOLD B ({len(fold_b)} casos INÉDITOS) | SEM MEMÓRIA (Baseline Cego)")
        print("=" * 112, flush=True)

        base_res = {}
        ok_base = 0
        anneals_base = 0
        ms_base = 0.0

        for idx, tf in enumerate(fold_b, 1):
            prog = tf.stem.replace("test_", "", 1)
            res = rodar_caso(brain, cirurgiao, pasta_tmp, prog, f"python_testcases/{tf.name}", regras_permitidas=REGRAS_BASE_MINIMA, memoria=None)
            base_res[prog] = res
            anneals_base += res["anneals"]
            ms_base += res["ms"]
            if res["ok"]:
                ok_base += 1
                print(f"[B-BASE {idx:02d}/{len(fold_b)}] [{prog:<25}] ✅ OK | {res['ms']:7.1f} ms | Anneals:{res['anneals']:2d} | {res['rule_id']}", flush=True)
            else:
                print(f"[B-BASE {idx:02d}/{len(fold_b)}] [{prog:<25}] ❌ -- | {res['ms']:7.1f} ms | Anneals:{res['anneals']:2d} | Fit:{res['fit']}", flush=True)

        # ======================================================================
        # FASE 2B: MESMA PROVA CEGA NO FOLD B — COM MEMÓRIA DO FOLD A
        # ======================================================================
        print("\n" + "=" * 112)
        print(f"🧠 FASE 2B — PROVA CEGA NO FOLD B ({len(fold_b)} casos INÉDITOS) | COM MEMÓRIA ASSOCIATIVA DO FOLD A")
        print("=" * 112, flush=True)

        ok_mem = 0
        anneals_mem = 0
        ms_mem = 0.0
        transferidos = []

        for idx, tf in enumerate(fold_b, 1):
            prog = tf.stem.replace("test_", "", 1)
            res = rodar_caso(brain, cirurgiao, pasta_tmp, prog, f"python_testcases/{tf.name}", regras_permitidas=regras_aprendidas, memoria=memoria_aprendida, destilador=dist_tmp, qrag_mem=qrag_mem)
            anneals_mem += res["anneals"]
            ms_mem += res["ms"]
            if res["ok"]:
                ok_mem += 1
                ganho = ""
                if not base_res[prog]["ok"]:
                    ganho = f"🌟 TRANSFERÊNCIA DO FOLD A! (`{res['rule_id']}`)"
                    transferidos.append((prog, res["rule_id"]))
                elif res["anneals"] < base_res[prog]["anneals"]:
                    ganho = f"⚡ {base_res[prog]['anneals']} -> {res['anneals']} anneals"
                print(f"[B-MEM  {idx:02d}/{len(fold_b)}] [{prog:<25}] ✅ OK | {res['ms']:7.1f} ms | Anneals:{res['anneals']:2d} | {res['rule_id']} {ganho}", flush=True)
            else:
                print(f"[B-MEM  {idx:02d}/{len(fold_b)}] [{prog:<25}] ❌ -- | {res['ms']:7.1f} ms | Anneals:{res['anneals']:2d} | Fit:{res['fit']}", flush=True)

    print("\n" + "=" * 112)
    print("📊 RESULTADO CIENTÍFICO HOLD-OUT (ZERO VAZAMENTO ENTRE TREINO E TESTE)")
    print("=" * 112)
    print(f"🎓 Treino (Fold A - 20 casos):       {acertos_a}/{len(fold_a)} resolvidos | Regras abstraídas: {len(novas_regras)}")
    print(f"🧪 Prova Cega (Fold B - SEM Memória):{ok_base}/{len(fold_b)} ({ok_base/len(fold_b)*100:.1f}%) | Anneals totais: {anneals_base} | Tempo: {ms_base/1000:.1f}s")
    print(f"🧠 Prova Cega (Fold B - COM Memória):{ok_mem}/{len(fold_b)} ({ok_mem/len(fold_b)*100:.1f}%) | Anneals totais: {anneals_mem} | Tempo: {ms_mem/1000:.1f}s")
    if transferidos:
        print(f"🌟 Casos INÉDITOS ganhos por transferência do Fold A: {transferidos}")
    print("=" * 112)


if __name__ == "__main__":
    main()