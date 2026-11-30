# -*- coding: utf-8 -*-
"""
====================================================================================================
 MEA RESEARCH ? 4 PILARES REFINADOS (PLASTIC SURGERY + QRAG 1K/INS + FITNESS CONT?NUA + BANDIT)
====================================================================================================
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

import mea
from mea import QuantumFractalMemory1M, QuantumBrain
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
QRAG_CACHE_V2 = Path("_mea_qrag_repair_cache_v2")
QRAG_CACHE_V1 = Path("_mea_qrag_repair_cache")
BANDIT_MEM_PATH = Path("mea_4pilares_memory.json")

MAX_VARS_QUBO = 68
MAX_QUBO_ROUNDS = 60

REGRAS_BASE = {
    "TIMEOUT": {
        "aug:BitXor->BitAnd", "while:cond_var", "call_arg:+1", "call_arg:-1",
        "cmp:Lt->LtE", "cmp:LtE->Lt", "unary:add_not", "plast:pow2", "plast:expr_term",
    },
    "OFF_BY_ONE": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:Gt->GtE", "cmp:GtE->Gt",
        "const:1->0", "const:0->1", "call_arg:+1", "call_arg:-1", "call_arg:strip1",
        "assign:var+1", "assign:var-1", "assign:strip1", "slice:+1", "slice:-1",
        "tuple_idx:+1", "tuple_idx:-1", "assign:wrap_max", "assign:wrap_min", "assign:wrap_max0",
        "plast:expr_term", "plast:concat_lists", "bin:len_off1",
    },
    "ORDER_MISMATCH": {
        "bin:swap_operands", "call_arg:swap", "tuple_idx:swap", "tpl:pop_to_pop0",
        "var:swap", "unary:add_not", "unary:remove_not", "stmt:swap_adjacent", "plast:concat_lists",
    },
    "BOOL_FLIP": {
        "bool:And->Or", "bool:Or->And", "unary:add_not", "unary:remove_not",
        "ret:var_eq_0", "const:True->False", "const:False->True", "plast:set_add",
    },
    "STRUCT_NESTING": {
        "for:slice_from_arg", "tpl:for_enum_var_swap", "tpl_method:append->extend",
        "tpl_method:extend->append", "tpl:pop_to_pop0", "call:any->all", "call:all->any",
        "plast:concat_lists", "plast:post_loop_flush", "plast:set_add", "stmt:swap_adjacent", "bin:len_off1",
    },
    "RUNTIME_EXC": {
        "while:cond_var", "cmp:eq0_to_le1", "cmp:Lt->LtE", "cmp:LtE->Lt",
        "for:slice_from_arg", "var:swap", "tuple_idx:swap", "call_arg:+1",
        "plast:expr_term", "plast:set_add",
    },
    "ASSERT_OTHER": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:eq0_to_le1", "cmp:Eq->NotEq",
        "bin:Add->Sub", "bin:Sub->Add", "bin:swap_operands", "bin:len_off1", "var:swap",
        "call_arg:swap", "call_arg:+1", "const:1->0", "tuple_idx:swap",
        "assign:wrap_max", "assign:wrap_min", "assign:wrap_max0", "stmt:swap_adjacent",
        "plast:set_add", "plast:chain_assign", "plast:concat_lists",
        "plast:post_loop_flush", "plast:expr_term", "plast:pow2",
    },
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


def carregar_bandit() -> dict:
    if BANDIT_MEM_PATH.exists():
        try:
            d = json.loads(BANDIT_MEM_PATH.read_text(encoding="utf-8"))
            d.setdefault("bandit", {})
            return d
        except Exception:
            pass
    return {"bandit": {}}


def registrar_bandit(mem: dict, sintoma: str, rule_id: str, venceu: bool) -> None:
    ctx = mem["bandit"].setdefault(sintoma, {})
    st = ctx.setdefault(rule_id, {"wins": 0, "tries": 0})
    st["tries"] += 1
    if venceu:
        st["wins"] += 1


def score_bandit(mem: dict, sintoma: str, rule_id: str) -> float:
    st = mem.get("bandit", {}).get(sintoma, {}).get(rule_id)
    if not st:
        return 0.25
    return (st["wins"] + 0.5) / (st["tries"] + 2.0)


def diagnosticar_sintoma_log(first_err: tuple[str, int | None] | None) -> str:
    if not first_err:
        return "ASSERT_OTHER"
    err_txt, _ = first_err
    if err_txt == "TIMEOUT" or "TIMEOUT" in err_txt:
        return "TIMEOUT"
    linha0 = err_txt.splitlines()[0].strip() if err_txt else ""
    m = re.match(r'^AssertionError:\s*assert\s+(.+?)\s*==\s*(.+)$', linha0)
    if not m:
        if any(k in linha0 for k in ("IndexError", "KeyError", "TypeError", "AttributeError", "ZeroDivisionError", "ValueError", "RecursionError")):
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
            toks.append("ast_tuple_subscript" if isinstance(n.slice, ast.Tuple) else ("ast_slice" if isinstance(n.slice, ast.Slice) else "ast_subscript"))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in funcs:
                toks.append("ast_recursion")
            elif n.func.id in ("min", "max", "any", "all"):
                toks.append(f"ast_builtin_{n.func.id}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("append", "extend", "pop", "add"):
            toks.append(f"ast_method_{n.func.attr}")
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            toks.append("ast_generator")
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:16])


def consultar_qrag(qrag, codigo, sintoma, top_k_regras=12):
    regras = set(REGRAS_BASE.get(sintoma, REGRAS_BASE["ASSERT_OTHER"]))
    res_map = {}
    recall_ms = 0.0
    if qrag is not None:
        t0 = time.perf_counter()
        hits = qrag.recall(extrair_tokens_ast(codigo, sintoma), top_k=18)
        recall_ms = (time.perf_counter() - t0) * 1000.0
        cands_q = []
        for h in hits:
            m = re.search(r"\|\|RULE=([^|]+)\|\|", str(h.get("content", "")))
            if m:
                cands_q.append((m.group(1), float(h.get("quantum_resonance", 0.0)) / 100.0))
        cands_q.sort(key=lambda x: x[1], reverse=True)
        for rid, sc in cands_q[:top_k_regras]:
            regras.add(rid)
            res_map[rid] = max(res_map.get(rid, 0.0), sc)
    return res_map, regras, round(recall_ms, 2)


def _distancia_subteste(exc: BaseException) -> float:
    if not isinstance(exc, AssertionError):
        return 0.0
    linha0 = str(exc).splitlines()[0].strip() if str(exc) else ""
    if not linha0.startswith("assert ") or linha0.count(" == ") != 1:
        return 0.0
    lhs, rhs = linha0[len("assert "):].split(" == ", 1)
    try:
        got = ast.literal_eval(lhs.strip())
        exp = ast.literal_eval(rhs.strip())
    except Exception:
        return 0.0
    if isinstance(got, (int, float)) and isinstance(exp, (int, float)) and not isinstance(got, bool) and not isinstance(exp, bool):
        err_rel = abs(got - exp) / max(1.0, abs(exp))
        return 0.5 / (1.0 + err_rel * 4.0)
    if isinstance(got, (list, tuple, str)) and isinstance(exp, (list, tuple, str)):
        max_len = max(1, len(got), len(exp))
        len_sim = 1.0 - (abs(len(got) - len(exp)) / max_len)
        pref = 0
        for a, b in zip(got, exp):
            if a == b:
                pref += 1
            else:
                break
        return 0.25 * len_sim + 0.25 * (pref / max_len)
    return 0.0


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
            import importlib
            import pytest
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
        var_types: dict[str, str] = {}
        timeout_caso = 1.2 if coletar_sbfl else 0.7

        for _, fn, params in self.casos:
            if (time.perf_counter() - t_inicio) > budget_total:
                had_timeout = True
                break
            deadline = min(t_inicio + budget_total, time.perf_counter() + timeout_caso)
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
            score_parcial = 0.0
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
                    score_parcial = _distancia_subteste(exc)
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
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        pass_ln[ln] = pass_ln.get(ln, 0) + 1
            else:
                total_fail += 1
                soma_fit += score_parcial
                if snap_tipos:
                    var_types.update(snap_tipos)
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        fail_ln[ln] = fail_ln.get(ln, 0) + 1

        sbfl = {}
        if coletar_sbfl and total_fail > 0:
            for ln in set(fail_ln) | set(pass_ln):
                ef, ep = fail_ln.get(ln, 0), pass_ln.get(ln, 0)
                denom = math.sqrt(total_fail * (ef + ep))
                sbfl[ln] = (ef / denom) if denom > 0 else 0.0

        efetivos = max(0, total - skipped)
        return {
            "ok": passed == efetivos and efetivos > 0,
            "passed": passed,
            "total": efetivos,
            "fitness": (soma_fit / efetivos) if efetivos > 0 else 0.0,
            "sbfl": sbfl,
            "first_err": first_err,
            "had_timeout": had_timeout,
            "var_types": var_types,
        }


def rodar_pytest_subprocesso(pasta: Path, test_file: str, timeout_s: float = 4.0) -> tuple[bool, str, bool]:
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


def _grupo_tipo(nome_tipo: str | None) -> str | None:
    if not nome_tipo:
        return None
    if nome_tipo in ("int", "float"):
        return "NUM"
    if nome_tipo in ("list", "tuple", "deque"):
        return "SEQ"
    if nome_tipo == "str":
        return "STR"
    if nome_tipo in ("set", "frozenset", "dict"):
        return "COLL"
    return nome_tipo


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
    n.slice.elts = [n.slice.elts[1], n.slice.elts[0]]


def _wrap_assign_call(n, fn_name, zero_base=False):
    arg0 = ast.Constant(value=0) if zero_base else ast.Name(id=n.targets[0].id, ctx=ast.Load())
    n.value = ast.Call(func=ast.Name(id=fn_name, ctx=ast.Load()), args=[arg0, n.value], keywords=[])


def _swap_body_stmts(n, k):
    n.body[k], n.body[k + 1] = n.body[k + 1], n.body[k]


def _inserir_stmt_body(n, pos, stmt_tpl):
    n.body.insert(pos, copy.deepcopy(stmt_tpl))


def _inserir_stmt_orelse(n, pos, stmt_tpl):
    n.orelse.insert(pos, copy.deepcopy(stmt_tpl))


def _eh_len_call(node) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"


def _mut_compare(node, idx, ctx):
    if len(node.ops) != 1:
        return []
    op_cls = type(node.ops[0])
    ln = getattr(node, "lineno", None)
    out = [(tier, idx, ln, f"cmp:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "ops", [c()])) for nc, rot, tier in CMP_SWAPS.get(op_cls, [])]
    if isinstance(node.ops[0], ast.Eq) and len(node.comparators) == 1 and isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value == 0:
        out.append((2, idx, ln, "cmp:eq0_to_le1", f"L{ln}: == 0 -> <= 1", _cmp_eq0_to_le1))
    sub = node.left
    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "abs" and len(sub.args) == 1 and isinstance(sub.args[0], ast.BinOp):
        b = sub.args[0]
        if isinstance(b.right, ast.Name):
            out.append((2, idx, ln, "plast:pow2", f"L{ln}: {b.right.id} -> {b.right.id}**2", lambda n: setattr(n.left.args[0], "right", ast.BinOp(left=n.left.args[0].right, op=ast.Pow(), right=ast.Constant(value=2)))))
    return out


def _mut_bin_ou_aug(node, idx, ctx):
    op_cls = type(node.op)
    ln = getattr(node, "lineno", None)
    pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
    suf = "=" if isinstance(node, ast.AugAssign) else ""
    out = [(1, idx, ln, f"{pref}:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}{suf}", lambda n, c=nc: setattr(n, "op", c())) for nc, rot in BIN_SWAPS.get(op_cls, [])]
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, (ast.Add, ast.Sub, ast.Div, ast.FloorDiv)) and ast.dump(node.left) != ast.dump(node.right):
            out.append((2, idx, ln, "bin:swap_operands", f"L{ln}: swap operands", _swap_bin_operands))
        # Refinamento 4: len(x) +/- 1 dentro de BinOp (ex: [0] * len(d))
        for side in ("left", "right"):
            sub = getattr(node, side)
            if _eh_len_call(sub):
                out.append((2, idx, ln, "bin:len_off1", f"L{ln}: {ast.unparse(sub)} - 1", lambda n, s=side: setattr(n, s, ast.BinOp(left=getattr(n, s), op=ast.Sub(), right=ast.Constant(value=1)))))
                out.append((2, idx, ln, "bin:len_off1", f"L{ln}: {ast.unparse(sub)} + 1", lambda n, s=side: setattr(n, s, ast.BinOp(left=getattr(n, s), op=ast.Add(), right=ast.Constant(value=1)))))
            elif isinstance(sub, ast.BinOp) and _eh_len_call(sub.left) and isinstance(sub.right, ast.Constant) and type(sub.right.value) is int and sub.right.value == 1:
                out.append((2, idx, ln, "bin:len_off1", f"L{ln}: strip +/- 1 de len()", lambda n, s=side: setattr(n, s, getattr(n, s).left)))
    return out


def _mut_boolop(node, idx, ctx):
    alvo = BOOL_SWAPS.get(type(node.op))
    if not alvo:
        return []
    nc, rot = alvo
    ln = getattr(node, "lineno", None)
    return [(1, idx, ln, f"bool:{type(node.op).__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "op", c()))]


def _mut_attr(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    return [(2, idx, ln, f"tpl_method:{de}->{para}", f"L{ln}: .{de}() -> .{para}()", lambda n, p=para: setattr(n, "attr", p)) for de, para in (("append", "extend"), ("extend", "append")) if node.attr == de]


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
            elif isinstance(arg, ast.BinOp):
                if isinstance(arg.right, ast.Constant) and type(arg.right.value) is int and arg.right.value == 1 and isinstance(arg.op, (ast.Add, ast.Sub)):
                    out.append((2, idx, ln, "call_arg:strip1", f"L{ln}: {fn}(..strip1..)", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))
                # Refinamento 3: janela [:8] priorizando len(seq) de todas as sequ?ncias
                for term_str, term_node in ctx["num_ingredients"][:8]:
                    out.append((2, idx, ln, "plast:expr_term", f"L{ln}: {fn}(..arg-{term_str}..)", lambda n, i=ai, tn=term_node: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Sub(), right=copy.deepcopy(tn)))))
                    out.append((2, idx, ln, "plast:expr_term", f"L{ln}: {fn}(..arg+{term_str}..)", lambda n, i=ai, tn=term_node: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Add(), right=copy.deepcopy(tn)))))
        if fn == ctx["func_pai"].name and len(node.args) >= 2:
            for ai in range(len(node.args) - 1):
                out.append((2, idx, ln, "call_arg:swap", f"L{ln}: {fn}(swap args {ai},{ai+1})", lambda n, i=ai: n.args.__setitem__(slice(i, i + 2), [n.args[i + 1], n.args[i]])))
    return out


def _mut_block_plastic(node, idx, ctx):
    out = []
    if not hasattr(node, "body") or not isinstance(node.body, list):
        return out
    ln = getattr(node, "lineno", None)

    for k in range(len(node.body) - 1):
        sa, sb = node.body[k], node.body[k + 1]
        if isinstance(sa, (ast.Return, ast.FunctionDef)) or isinstance(sb, (ast.Return, ast.FunctionDef)):
            continue
        out.append((2, idx, getattr(sa, "lineno", ln), "stmt:swap_adjacent", f"L{getattr(sa, 'lineno', ln)}: swap stmts", lambda n, kk=k: _swap_body_stmts(n, kk)))

    # Refinamento 1: set_add (incluindo sets herdados da fun??o externa + inser??o em body e If.orelse!)
    for s_v in ctx["set_vars"]:
        for a_v in ctx["arg_vars"]:
            if a_v != s_v and f"{s_v}.add({a_v})" not in ctx["codigo_src"]:
                stmt_add = ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=s_v, ctx=ast.Load()), attr="add", ctx=ast.Load()), args=[ast.Name(id=a_v, ctx=ast.Load())], keywords=[]))
                out.append((2, idx, ln, "plast:set_add", f"L{ln}: insert {s_v}.add({a_v})", lambda n, st=stmt_add: _inserir_stmt_body(n, 0, st)))
                if isinstance(node, ast.If) and node.orelse:
                    out.append((1 if f"{s_v}.add(" not in ctx["codigo_src"] else 2, idx, ln, "plast:set_add", f"L{ln}: orelse {s_v}.add({a_v})", lambda n, st=stmt_add: _inserir_stmt_orelse(n, 0, st)))

    # Chain assign
    if isinstance(node, (ast.While, ast.For)):
        for k, st in enumerate(node.body):
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                v2 = st.targets[0].id
                g2 = _grupo_tipo(ctx["var_types"].get(v2))
                for v1 in ctx["vars_func"]:
                    if v1 != v2 and (g2 is None or _grupo_tipo(ctx["var_types"].get(v1)) in (g2, "NoneType", None)):
                        stmt_ch = ast.Assign(targets=[ast.Name(id=v1, ctx=ast.Store())], value=ast.Name(id=v2, ctx=ast.Load()))
                        out.append((2, idx, getattr(st, "lineno", ln), "plast:chain_assign", f"L{getattr(st, 'lineno', ln)}: insert {v1} = {v2}", lambda n, kk=k, sc=stmt_ch: _inserir_stmt_body(n, kk, sc)))

    # Refinamento 5: post_loop_flush com substitui??o de argumento do mesmo tipo (ex: lines.append(line) -> lines.append(text))
    if isinstance(node, ast.FunctionDef) and ctx["append_stmts"]:
        for k, st in enumerate(node.body):
            if isinstance(st, (ast.For, ast.While)):
                for ap_txt, ap_node in ctx["append_stmts"][:2]:
                    out.append((2, idx, getattr(st, "lineno", ln), "plast:post_loop_flush", f"L{getattr(st, 'lineno', ln)}: post-loop {ap_txt}", lambda n, pos=k + 1, an=ap_node: _inserir_stmt_body(n, pos, an)))
                    if len(ap_node.value.args) == 1 and isinstance(ap_node.value.args[0], ast.Name):
                        orig_arg = ap_node.value.args[0].id
                        g_orig = _grupo_tipo(ctx["var_types"].get(orig_arg))
                        for outro_v in ctx["vars_func"]:
                            if outro_v == orig_arg:
                                continue
                            g_out = _grupo_tipo(ctx["var_types"].get(outro_v))
                            if g_orig is not None and g_out is not None and g_orig != g_out:
                                continue
                            ap_clone = copy.deepcopy(ap_node)
                            ap_clone.value.args[0].id = outro_v
                            out.append((2, idx, getattr(st, "lineno", ln), "plast:post_loop_flush", f"L{getattr(st, 'lineno', ln)}: post-loop {ast.unparse(ap_clone)}", lambda n, pos=k + 1, an=ap_clone: _inserir_stmt_body(n, pos, an)))
    return out


def _mut_for(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = _mut_block_plastic(node, idx, ctx)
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
    out = _mut_block_plastic(node, idx, ctx)
    if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
        vtypes = ctx["var_types"]
        for v in ctx["vars_func"]:
            if vtypes and _grupo_tipo(vtypes.get(v)) not in ("SEQ", "COLL", "NUM", "bool", None):
                continue
            out.append((1 if _grupo_tipo(vtypes.get(v)) in ("SEQ", "COLL") else 2, idx, ln, "while:cond_var", f"L{ln}: while True -> while {v}", lambda n, vv=v: setattr(n, "test", ast.Name(id=vv, ctx=ast.Load()))))
        return out
    if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
        out.append((2, idx, ln, "unary:remove_not", f"L{ln}: remove 'not'", lambda n: setattr(n, "test", n.test.operand)))
    else:
        out.append((2, idx, ln, "unary:add_not", f"L{ln}: add 'not'", lambda n: setattr(n, "test", ast.UnaryOp(op=ast.Not(), operand=n.test))))
    return out


def _mut_return(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.value, ast.Constant) and isinstance(node.value.value, bool):
        nb = not node.value.value
        out.append((1, idx, ln, f"const:{node.value.value}->{nb}", f"L{ln}: return {node.value.value} -> {nb}", lambda n, v=nb: setattr(n, "value", ast.Constant(value=v))))
        for v in ctx["vars_func"]:
            out.append((2, idx, ln, "ret:var_eq_0", f"L{ln}: return {v} == 0", lambda n, vv=v: _ret_var_eq_0(n, vv)))
    # Refinamento 2: concat_lists tamb?m em ast.ListComp
    elif isinstance(node.value, (ast.Name, ast.ListComp)):
        rv = node.value.id if isinstance(node.value, ast.Name) else None
        if rv is None or _grupo_tipo(ctx["var_types"].get(rv)) in ("SEQ", None):
            for lv in ctx["list_vars"]:
                if lv != rv:
                    out.append((2, idx, ln, "plast:concat_lists", f"L{ln}: return {lv} + expr", lambda n, l1=lv: setattr(n, "value", ast.BinOp(left=ast.Name(id=l1, ctx=ast.Load()), op=ast.Add(), right=n.value))))
                    out.append((2, idx, ln, "plast:concat_lists", f"L{ln}: return expr + {lv}", lambda n, l1=lv: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Add(), right=ast.Name(id=l1, ctx=ast.Load())))))
    return out


def _mut_assign(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.value, ast.Name):
        out.append((2, idx, ln, "assign:var-1", f"L{ln}: {node.value.id} -> {node.value.id} - 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Sub(), right=ast.Constant(value=1)))))
        out.append((2, idx, ln, "assign:var+1", f"L{ln}: {node.value.id} -> {node.value.id} + 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Add(), right=ast.Constant(value=1)))))
    elif isinstance(node.value, ast.BinOp) and isinstance(node.value.right, ast.Constant) and type(node.value.right.value) is int and node.value.right.value == 1 and isinstance(node.value.op, (ast.Add, ast.Sub)):
        out.append((2, idx, ln, "assign:strip1", f"L{ln}: remove +/- 1", lambda n: setattr(n, "value", n.value.left)))

    if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and not isinstance(node.value, ast.Constant):
        alvo_v = node.targets[0].id
        out.append((2, idx, ln, "assign:wrap_max", f"L{ln}: {alvo_v} = max({alvo_v}, ..)", lambda n: _wrap_assign_call(n, "max", False)))
        out.append((2, idx, ln, "assign:wrap_min", f"L{ln}: {alvo_v} = min({alvo_v}, ..)", lambda n: _wrap_assign_call(n, "min", False)))
        if isinstance(node.value, ast.BinOp):
            out.append((2, idx, ln, "assign:wrap_max0", f"L{ln}: {alvo_v} = max(0, ..)", lambda n: _wrap_assign_call(n, "max", True)))
    return out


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
    vtypes = ctx["var_types"]
    g_atual = _grupo_tipo(vtypes.get(node.id))
    out = []
    for outro in ctx["vars_func"]:
        if outro == node.id:
            continue
        if g_atual is not None:
            g_outro = _grupo_tipo(vtypes.get(outro))
            if g_outro is not None and g_atual != g_outro:
                continue
        out.append((2 if g_atual else 3, idx, ln, "var:swap", f"L{ln}: var '{node.id}' -> '{outro}'", lambda n, v=outro: setattr(n, "id", v)))
    return out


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
    ast.FunctionDef: _mut_block_plastic,
    ast.Name: _mut_name_swap,
}


def extrair_ingredientes_func(f_node: ast.FunctionDef, var_types: dict[str, str], parent_ing: dict | None = None) -> dict:
    vars_f = [a.arg for a in f_node.args.args]
    for sub in ast.walk(f_node):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vars_f:
            vars_f.append(sub.id)
    vars_f = [v for v in vars_f if v not in BUILTINS_IGNORAR]

    set_vars = [v for v in vars_f if var_types.get(v) == "set"]
    list_vars = [v for v in vars_f if _grupo_tipo(var_types.get(v)) == "SEQ"]
    num_ing = []
    append_stmts = []

    for sub in ast.walk(f_node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "len" and len(sub.args) == 1:
            txt = ast.unparse(sub)
            if all(t[0] != txt for t in num_ing):
                num_ing.append((txt, sub))
        elif isinstance(sub, ast.Expr) and isinstance(sub.value, ast.Call) and isinstance(sub.value.func, ast.Attribute) and sub.value.func.attr == "append":
            append_stmts.append((ast.unparse(sub), sub))
        elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            vn = sub.targets[0].id
            if isinstance(sub.value, ast.Call) and isinstance(sub.value.func, ast.Name) and sub.value.func.id == "set":
                if vn not in set_vars:
                    set_vars.append(vn)
            elif isinstance(sub.value, (ast.List, ast.ListComp)) or (isinstance(sub.value, ast.Call) and isinstance(sub.value.func, ast.Name) and sub.value.func.id == f_node.name):
                if vn not in list_vars and _grupo_tipo(var_types.get(vn)) in ("SEQ", None):
                    list_vars.append(vn)

    # Refinamento 1: herdar sets/lists do escopo externo (closures como depth_first_search)
    if parent_ing:
        for sv in parent_ing.get("set_vars", []):
            if sv not in set_vars:
                set_vars.append(sv)
        for lv in parent_ing.get("list_vars", []):
            if lv not in list_vars:
                list_vars.append(lv)

    # Refinamento 3: gerar len(seq) para TODAS as sequ?ncias do escopo
    for lv in list_vars:
        txt = f"len({lv})"
        if all(t[0] != txt for t in num_ing):
            num_ing.append((txt, ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[ast.Name(id=lv, ctx=ast.Load())], keywords=[])))

    for v in vars_f:
        if _grupo_tipo(var_types.get(v)) == "NUM":
            num_ing.append((v, ast.Name(id=v, ctx=ast.Load())))

    return {
        "vars_func": vars_f,
        "arg_vars": [a.arg for a in f_node.args.args if a.arg not in BUILTINS_IGNORAR],
        "set_vars": set_vars,
        "list_vars": list_vars,
        "num_ingredients": num_ing,
        "append_stmts": append_stmts,
    }


def extrair_candidatos_4p(cirurgiao, orig_code, sintoma, regras_permitidas, res_qrag, bandit_mem, sbfl_scores, ln_prioritaria, var_types):
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return None, []

    nodes = list(ast.walk(tree))
    node_to_idx = {id(n): i for i, n in enumerate(nodes)}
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

    ing_por_func = {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            p = parent_map.get(id(n))
            enc = func_pai(p) if p is not None else None
            parent_ing = ing_por_func.get(id(enc)) if enc is not None else None
            ing_por_func[id(n)] = extrair_ingredientes_func(n, var_types, parent_ing=parent_ing)

    brutos = []
    for idx, node in enumerate(nodes):
        handler = DISPATCH_MUTADORES.get(type(node))
        f_pai = func_pai(node) if handler else None
        if f_pai is None:
            continue
        ing = ing_por_func[id(f_pai)]
        ctx = {
            "func_pai": f_pai,
            "parent_map": parent_map,
            "var_types": var_types,
            "codigo_src": orig_code,
            **ing,
        }
        for item in handler(node, idx, ctx):
            if item[3] in regras_permitidas:
                brutos.append(item)

    def score_inicial(item):
        tier, idx, ln, rid, _, _ = item
        sbfl = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        res = res_qrag.get(rid, 0.0)
        band = score_bandit(bandit_mem, sintoma, rid)
        return (tier - min(1.6, res * 2.0) - (band - 0.25) * 1.5, -sbfl, -res, idx)

    brutos.sort(key=score_inicial)

    candidatos, vistos = [], {orig_code.strip()}
    for tier, idx, ln, rid, desc, mut_fn in brutos:
        if len(candidatos) >= MAX_VARS_QUBO:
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
            "code": cand, "sbfl": sbfl_val, "res": res_qrag.get(rid, 0.0),
            "bandit": score_bandit(bandit_mem, sintoma, rid), "ancestors": anc,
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


def resolver_caso_4p(brain, cirurgiao, qrag, bandit_mem, pasta, prog_name, test_file):
    t0 = time.perf_counter()
    brain.reset(math.pi / 2)
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    modificou = False
    ln_prioritaria = None
    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
        if ok:
            escrever_seguro(prog_path, orig_code)
            return {"ok": True, "tipo": "CRASH", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": 0.0, "sintoma": "RUNTIME_EXC", "rule_id": "crash:runtime_ast"}
        matches = re.findall(rf'{re.escape(prog_name)}\.py:(\d+):', saida)
        if matches and ln_prioritaria is None:
            ln_prioritaria = int(matches[-1])
        if timed_out:
            break
        err_match = re.findall(r'^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$', saida, flags=re.MULTILINE)
        if not matches or not err_match:
            break
        ln_alvo, err_line = int(matches[-1]), err_match[-1].strip()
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

    base_ev = avaliador.avaliar(orig_code, coletar_sbfl=True, budget_total=2.0)
    sbfl_scores = base_ev["sbfl"]
    best_passed = base_ev["passed"]
    best_fitness = base_ev["fitness"]
    total_casos = base_ev["total"]
    var_types = base_ev["var_types"]
    if base_ev["first_err"] and base_ev["first_err"][1] is not None:
        ln_prioritaria = base_ev["first_err"][1]

    sintoma = diagnosticar_sintoma_log(base_ev["first_err"])
    res_qrag, regras_permitidas, recall_ms = consultar_qrag(qrag, orig_code, sintoma, top_k_regras=12)

    tree_base, cands = extrair_candidatos_4p(
        cirurgiao, orig_code, sintoma, regras_permitidas, res_qrag, bandit_mem, sbfl_scores, ln_prioritaria, var_types
    )
    n_vars = len(cands)
    if tree_base is None or n_vars == 0:
        return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": recall_ms, "sintoma": sintoma, "fit": f"{best_passed}/{total_casos}"}

    Q, conflitos = {}, set()
    for i, ci in enumerate(cands):
        Q[(i, i)] = round(0.5 * ci["tier"] - 2.4 * ci["sbfl"] - 2.0 * ci["res"] - 2.0 * (ci["bandit"] - 0.25), 4)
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

    testados_single, testados_combos, qubo_calls = set(), set(), 0
    for _ in range(MAX_QUBO_ROUNDS):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1 and i < n_vars)
        if not ativos:
            break
        chave_combo = tuple(ativos)
        if all(i in testados_single for i in ativos) and (len(ativos) == 1 or chave_combo in testados_combos):
            for i in ativos:
                Q[(i, i)] += 14.0
            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0
            continue

        for i in ativos:
            if i in testados_single:
                continue
            testados_single.add(i)
            ev = avaliador.avaliar(cands[i]["code"], coletar_sbfl=False, budget_total=1.5)
            if ev["ok"] or (ev.get("had_timeout") and ev["passed"] >= max(1, total_casos - 1)):
                escrever_seguro(prog_path, cands[i]["code"])
                ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                escrever_seguro(prog_path, orig_code)
                if ok_sub:
                    brain.pulse(True, severity=0.1)
                    registrar_bandit(bandit_mem, sintoma, cands[i]["rid"], venceu=True)
                    return {"ok": True, "tipo": "QUBO_1P", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": qubo_calls, "recall_ms": recall_ms, "sintoma": sintoma, "rule_id": cands[i]["rid"], "desc": cands[i]["desc"]}

            registrar_bandit(bandit_mem, sintoma, cands[i]["rid"], venceu=False)
            if ev["fitness"] > best_fitness + 1e-4:
                ganho = ev["fitness"] - best_fitness
                best_fitness = ev["fitness"]
                best_passed = max(best_passed, ev["passed"])
                brain.pulse(True, severity=0.2)
                Q[(i, i)] = Q[(i, i)] - 6.0 - 4.0 * ganho
                for j in range(n_vars):
                    if j != i:
                        a, b = min(i, j), max(i, j)
                        if (a, b) not in conflitos:
                            Q[(a, b)] = -0.9
            else:
                brain.pulse(False, severity=0.12)
                Q[(i, i)] += 14.0

        if len(ativos) >= 2 and chave_combo not in testados_combos:
            testados_combos.add(chave_combo)
            tem_conflito = any((ativos[a], ativos[b]) in conflitos for a in range(len(ativos)) for b in range(a + 1, len(ativos)))
            cand_combo = None if tem_conflito else compor_mutacoes_qubo(cirurgiao, tree_base, orig_code, cands, ativos)
            if cand_combo is not None:
                ev_c = avaliador.avaliar(cand_combo, coletar_sbfl=False, budget_total=1.5)
                if ev_c["ok"] or (ev_c.get("had_timeout") and ev_c["passed"] >= max(1, total_casos - 1)):
                    escrever_seguro(prog_path, cand_combo)
                    ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                    escrever_seguro(prog_path, orig_code)
                    if ok_sub:
                        brain.pulse(True, severity=0.1)
                        rid_c = "+".join(cands[i]["rid"] for i in ativos)
                        registrar_bandit(bandit_mem, sintoma, rid_c, venceu=True)
                        return {"ok": True, "tipo": "QUBO_MULTI", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": qubo_calls, "recall_ms": recall_ms, "sintoma": sintoma, "rule_id": rid_c, "desc": rid_c}
                if ev_c["fitness"] > best_fitness + 1e-4:
                    best_fitness = ev_c["fitness"]
                    best_passed = max(best_passed, ev_c["passed"])

            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0

    escrever_seguro(prog_path, orig_code)
    return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": qubo_calls, "recall_ms": recall_ms, "sintoma": sintoma, "fit": f"{best_passed}/{total_casos} ({best_fitness*100:.0f}%)"}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("? Pasta _bench_quixbugs n?o encontrada.")
        return

    qrag = None
    cache_dir = QRAG_CACHE_V2 if (QRAG_CACHE_V2 / "meta_regras.json").exists() else QRAG_CACHE_V1
    if cache_dir.exists() and (cache_dir / "meta_regras.json").exists():
        qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(cache_dir))
        qrag.warmup()
        print(f"?? Q-RAG 1M carregado de `{cache_dir}`.")

    brain = QuantumBrain()
    cirurgiao = MEABugSurgeonQuix()
    bandit_mem = carregar_bandit()
    testes = [tf for tf in sorted(TESTS_DIR.glob("test_*.py")) if (PROGS_DIR / f"{tf.stem.replace('test_', '', 1)}.py").exists()]

    print("=" * 122)
    print("???? TESTE DOS 4 PILARES REFINADOS (CLOSURE + LISTCOMP + LEN(SEQ) + LEN?1 + TYPE-FLUSH) ? 100% ZERO-LLM")
    print("=" * 122, flush=True)

    for mod_k, mod_v in list(sys.modules.items()):
        mf = str(getattr(mod_v, "__file__", "") or "")
        if "quix_" in mf or mod_k.startswith(("python_programs", "python_testcases", "test_")) or mod_k in ("node", "conftest", "load_testdata"):
            sys.modules.pop(mod_k, None)
    sys.path[:] = [p for p in sys.path if "quix_" not in p]

    ok_tot = crash_ok = q1_ok = qm_ok = ann_tot = 0
    recalls = []

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_4p_ref"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, tf in enumerate(testes, 1):
            prog = tf.stem.replace("test_", "", 1)
            res = resolver_caso_4p(brain, cirurgiao, qrag, bandit_mem, pasta_tmp, prog, f"python_testcases/{tf.name}")
            ann_tot += res["anneals"]
            if res["recall_ms"] > 0:
                recalls.append(res["recall_ms"])

            if res["ok"]:
                ok_tot += 1
                if res["tipo"] == "CRASH":
                    crash_ok += 1
                elif res["tipo"] == "QUBO_1P":
                    q1_ok += 1
                else:
                    qm_ok += 1
                q_txt = f"QRAG:{res['recall_ms']:4.1f}ms" if res["recall_ms"] > 0 else "QRAG: --- "
                print(f"[{idx:02d}/{len(testes)}] [{prog:<25}] ? {res['tipo']:<10} | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | {q_txt} | [{res['sintoma']:<14}] `{res['rule_id']}`", flush=True)
            else:
                q_txt = f"QRAG:{res['recall_ms']:4.1f}ms" if res["recall_ms"] > 0 else "QRAG: --- "
                print(f"[{idx:02d}/{len(testes)}] [{prog:<25}] ? FALHA      | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | {q_txt} | [{res['sintoma']:<14}] Fit:{res['fit']}", flush=True)

    BANDIT_MEM_PATH.write_text(json.dumps(bandit_mem, ensure_ascii=False, indent=2), encoding="utf-8")
    med_rec = round(sum(recalls) / max(1, len(recalls)), 2)

    print("\n" + "=" * 122)
    print("?? PLACAR FINAL ? 4 PILARES REFINADOS ZERO-LLM (BASE ANTERIOR: 25/40 = 62.5%)")
    print("=" * 122)
    print(f"?? Taxa de Resolu??o Zero-LLM : {ok_tot}/{len(testes)} ({ok_tot/len(testes)*100:.1f}%)")
    print(f"   ??? ? Crash AST           : {crash_ok}")
    print(f"   ??? ?? QUBO 1-Passo        : {q1_ok}")
    print(f"   ??? ???? QUBO Multi-Passos   : {qm_ok}")
    print(f"? Total de Anneals           : {ann_tot} | Lat?ncia M?dia Q-RAG: {med_rec} ms")
    print("=" * 122)


if __name__ == "__main__":
    main()
