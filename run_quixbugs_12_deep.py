# -*- coding: utf-8 -*-
"""
PESQUISA PROFUNDA ZERO-LLM NOS 12 CASOS PENDENTES DO QUIXBUGS
? Isola apenas os 12 casos que ainda n?o passaram nos 4 Pilares
? Adiciona: `rec:base_return`, `rec:unwrap`, `rec:slice_shift`, `stmt:hoist_sink` + Beam Search (2 Gera??es)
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
BANDIT_MEM_PATH = Path("mea_4pilares_memory.json")

PENDENTES_ALVO = [
    "gcd", "flatten", "get_factors", "hanoi", "kth",
    "longest_common_subsequence", "possible_change", "shortest_path_length",
    "shortest_paths", "shunting_yard", "subsequences", "topological_ordering",
]

MAX_VARS_QUBO = 110
MAX_QUBO_ROUNDS = 90
BEAM_TOP_K = 3

REGRAS_DEEP = {
    "TIMEOUT": {
        "aug:BitXor->BitAnd", "while:cond_var", "call_arg:+1", "call_arg:-1",
        "cmp:Lt->LtE", "cmp:LtE->Lt", "unary:add_not", "plast:pow2", "plast:expr_term",
        "rec:slice_shift", "rec:base_return", "stmt:hoist_sink", "call_arg:swap",
    },
    "OFF_BY_ONE": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:Gt->GtE", "cmp:GtE->Gt",
        "const:1->0", "const:0->1", "call_arg:+1", "call_arg:-1", "call_arg:strip1",
        "assign:var+1", "assign:var-1", "assign:strip1", "slice:+1", "slice:-1",
        "tuple_idx:+1", "tuple_idx:-1", "assign:wrap_max", "assign:wrap_min", "assign:wrap_max0",
        "plast:expr_term", "plast:concat_lists", "bin:len_off1", "rec:base_return", "stmt:hoist_sink",
    },
    "ORDER_MISMATCH": {
        "bin:swap_operands", "call_arg:swap", "tuple_idx:swap", "tpl:pop_to_pop0",
        "var:swap", "unary:add_not", "unary:remove_not", "stmt:swap_adjacent",
        "plast:concat_lists", "stmt:hoist_sink", "rec:slice_shift",
    },
    "BOOL_FLIP": {
        "bool:And->Or", "bool:Or->And", "unary:add_not", "unary:remove_not",
        "ret:var_eq_0", "const:True->False", "const:False->True", "plast:set_add", "stmt:hoist_sink",
    },
    "STRUCT_NESTING": {
        "for:slice_from_arg", "tpl:for_enum_var_swap", "tpl_method:append->extend",
        "tpl_method:extend->append", "tpl:pop_to_pop0", "call:any->all", "call:all->any",
        "plast:concat_lists", "plast:post_loop_flush", "plast:set_add", "stmt:swap_adjacent",
        "bin:len_off1", "rec:base_return", "rec:unwrap", "rec:slice_shift", "stmt:hoist_sink", "stmt:Yield->YieldFrom",
    },
    "RUNTIME_EXC": {
        "while:cond_var", "cmp:eq0_to_le1", "cmp:Lt->LtE", "cmp:LtE->Lt",
        "for:slice_from_arg", "var:swap", "tuple_idx:swap", "call_arg:+1", "call_arg:swap",
        "plast:expr_term", "plast:set_add", "rec:base_return", "rec:unwrap", "rec:slice_shift", "stmt:hoist_sink",
    },
    "ASSERT_OTHER": {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:eq0_to_le1", "cmp:Eq->NotEq",
        "bin:Add->Sub", "bin:Sub->Add", "bin:swap_operands", "bin:len_off1", "var:swap",
        "call_arg:swap", "call_arg:+1", "call_arg:-1", "const:1->0", "const:0->1", "tuple_idx:swap",
        "assign:wrap_max", "assign:wrap_min", "assign:wrap_max0", "stmt:swap_adjacent",
        "plast:set_add", "plast:chain_assign", "plast:concat_lists",
        "plast:post_loop_flush", "plast:expr_term", "plast:pow2",
        "rec:base_return", "rec:unwrap", "rec:slice_shift", "stmt:hoist_sink", "stmt:Yield->YieldFrom",
    },
}


class SBPRTimeout(BaseException):
    pass


class MEABugSurgeonQuix(MEABugSurgeon):
    pass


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
        elif isinstance(n, ast.For):
            toks.append("ast_for_loop")
        elif isinstance(n, ast.If):
            toks.append("ast_if_branch")
        elif isinstance(n, ast.Compare) and len(n.ops) == 1:
            toks.append(f"ast_cmp_{type(n.ops[0]).__name__.lower()}")
        elif isinstance(n, ast.BinOp):
            toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs:
            toks.append("ast_recursion")
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            toks.append("ast_generator")
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:16])


def consultar_qrag(qrag, codigo, sintoma, top_k_regras=14):
    regras = set(REGRAS_DEEP.get(sintoma, REGRAS_DEEP["ASSERT_OTHER"]))
    res_map = {}
    if qrag is not None:
        hits = qrag.recall(extrair_tokens_ast(codigo, sintoma), top_k=18)
        for h in hits:
            m = re.search(r"\|\|RULE=([^|]+)\|\|", str(h.get("content", "")))
            if m:
                rid = m.group(1)
                sc = float(h.get("quantum_resonance", 0.0)) / 100.0
                regras.add(rid)
                res_map[rid] = max(res_map.get(rid, 0.0), sc)
    return res_map, regras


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
        return 0.5 / (1.0 + (abs(got - exp) / max(1.0, abs(exp))) * 4.0)
    if isinstance(got, (list, tuple, str)) and isinstance(exp, (list, tuple, str)):
        max_len = max(1, len(got), len(exp))
        len_sim = 1.0 - (abs(len(got) - len(exp)) / max_len)
        pref = sum(1 for a, b in zip(got, exp) if a == b)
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


def _swap_body_stmts(n, k):
    n.body[k], n.body[k + 1] = n.body[k + 1], n.body[k]


def _hoist_sub_body(n, k):
    st = n.body[k].body.pop()
    n.body.insert(k + 1, st)


def _hoist_sub_orelse(n, k):
    st = n.body[k].orelse.pop()
    n.body.insert(k + 1, st)


def _sink_into_sub_body(n, k):
    st = n.body.pop(k + 1)
    n.body[k].body.append(st)


def _sink_into_sub_orelse(n, k):
    st = n.body.pop(k + 1)
    n.body[k].orelse.append(st)


def _inserir_stmt_body(n, pos, stmt_tpl):
    n.body.insert(pos, copy.deepcopy(stmt_tpl))


def _mut_compare(node, idx, ctx):
    if len(node.ops) != 1:
        return []
    op_cls = type(node.ops[0])
    ln = getattr(node, "lineno", None)
    return [(tier, idx, ln, f"cmp:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "ops", [c()])) for nc, rot, tier in CMP_SWAPS.get(op_cls, [])]


def _mut_bin_ou_aug(node, idx, ctx):
    op_cls = type(node.op)
    ln = getattr(node, "lineno", None)
    pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
    suf = "=" if isinstance(node, ast.AugAssign) else ""
    out = [(1, idx, ln, f"{pref}:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}{suf}", lambda n, c=nc: setattr(n, "op", c())) for nc, rot in BIN_SWAPS.get(op_cls, [])]
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Div, ast.FloorDiv)) and ast.dump(node.left) != ast.dump(node.right):
        out.append((2, idx, ln, "bin:swap_operands", f"L{ln}: swap operands", _swap_bin_operands))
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


def _eh_slice_1_var(node) -> str | None:
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Slice):
        if isinstance(node.slice.lower, ast.Constant) and node.slice.lower.value == 1 and node.slice.upper is None and node.slice.step is None:
            return node.value.id
    return None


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
                if _grupo_tipo(ctx["var_types"].get(arg.id)) in ("STR", "SEQ"):
                    out.append((2, idx, ln, "rec:slice_shift", f"L{ln}: {fn}(..{arg.id}[1:]..)", lambda n, i=ai, vn=arg.id: n.args.__setitem__(i, ast.Subscript(value=ast.Name(id=vn, ctx=ast.Load()), slice=ast.Slice(lower=ast.Constant(value=1), upper=None, step=None), ctx=ast.Load()))))
            elif _eh_slice_1_var(arg) is not None:
                sv = _eh_slice_1_var(arg)
                out.append((2, idx, ln, "rec:slice_shift", f"L{ln}: {fn}(..{sv}[1:] -> {sv}..)", lambda n, i=ai, vn=sv: n.args.__setitem__(i, ast.Name(id=vn, ctx=ast.Load()))))
            elif isinstance(arg, ast.BinOp):
                if isinstance(arg.right, ast.Constant) and type(arg.right.value) is int and arg.right.value == 1 and isinstance(arg.op, (ast.Add, ast.Sub)):
                    out.append((2, idx, ln, "call_arg:strip1", f"L{ln}: {fn}(..strip1..)", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))
                for term_str, term_node in ctx["num_ingredients"][:8]:
                    out.append((2, idx, ln, "plast:expr_term", f"L{ln}: {fn}(..arg-{term_str}..)", lambda n, i=ai, tn=term_node: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Sub(), right=copy.deepcopy(tn)))))
                    out.append((2, idx, ln, "plast:expr_term", f"L{ln}: {fn}(..arg+{term_str}..)", lambda n, i=ai, tn=term_node: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Add(), right=copy.deepcopy(tn)))))

        if fn == ctx["func_pai"].name and len(node.args) >= 2:
            for ai in range(len(node.args) - 1):
                out.append((1, idx, ln, "call_arg:swap", f"L{ln}: {fn}(swap args {ai},{ai+1})", lambda n, i=ai: n.args.__setitem__(slice(i, i + 2), [n.args[i + 1], n.args[i]])))
    return out


def _mut_block_deep(node, idx, ctx):
    out = []
    if not hasattr(node, "body") or not isinstance(node.body, list):
        return out
    ln = getattr(node, "lineno", None)

    # 1. Swap de statements adjacentes
    for k in range(len(node.body) - 1):
        sa, sb = node.body[k], node.body[k + 1]
        if isinstance(sa, (ast.Return, ast.FunctionDef)) or isinstance(sb, (ast.Return, ast.FunctionDef)):
            continue
        out.append((2, idx, getattr(sa, "lineno", ln), "stmt:swap_adjacent", f"L{getattr(sa, 'lineno', ln)}: swap stmts", lambda n, kk=k: _swap_body_stmts(n, kk)))

    # 2. Cross-Block Hoist / Sink (mover statement entre blocos)
    for k, sub in enumerate(node.body):
        if isinstance(sub, (ast.If, ast.For, ast.While)):
            if len(sub.body) >= 2 and not isinstance(sub.body[-1], (ast.Return, ast.Break, ast.Continue, ast.FunctionDef)):
                out.append((2, idx, getattr(sub, "lineno", ln), "stmt:hoist_sink", f"L{getattr(sub, 'lineno', ln)}: hoist from body", lambda n, kk=k: _hoist_sub_body(n, kk)))
            if isinstance(sub, ast.If) and sub.orelse and not isinstance(sub.orelse[-1], (ast.Return, ast.If, ast.Break, ast.Continue)):
                out.append((2, idx, getattr(sub, "lineno", ln), "stmt:hoist_sink", f"L{getattr(sub, 'lineno', ln)}: hoist from orelse", lambda n, kk=k: _hoist_sub_orelse(n, kk)))
            if k + 1 < len(node.body) and not isinstance(node.body[k + 1], (ast.Return, ast.FunctionDef)):
                out.append((2, idx, getattr(sub, "lineno", ln), "stmt:hoist_sink", f"L{getattr(sub, 'lineno', ln)}: sink into body", lambda n, kk=k: _sink_into_sub_body(n, kk)))
                if isinstance(sub, ast.If) and sub.orelse:
                    out.append((2, idx, getattr(sub, "lineno", ln), "stmt:hoist_sink", f"L{getattr(sub, 'lineno', ln)}: sink into orelse", lambda n, kk=k: _sink_into_sub_orelse(n, kk)))

    # 3. Guarda de caso base recursivo para par?metros sequ?ncia vazios (`if not s: return 0 / []`)
    if isinstance(node, ast.FunctionDef) and ctx["eh_recursiva"]:
        for sv in ctx["seq_or_str_args"]:
            for ret_val, r_txt in ((ast.Constant(value=0), "0"), (ast.List(elts=[], ctx=ast.Load()), "[]")):
                stmt_g = ast.If(test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=sv, ctx=ast.Load())), body=[ast.Return(value=ret_val)], orelse=[])
                out.append((2, idx, ln, "rec:base_return", f"L{ln}: insert if not {sv}: return {r_txt}", lambda n, sg=stmt_g: _inserir_stmt_body(n, 0, sg)))
    return out


def _mut_expr(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.value, ast.Yield) and node.value.value is not None:
        out.append((2, idx, ln, "stmt:Yield->YieldFrom", f"L{ln}: yield -> yield from", lambda n: setattr(n, "value", ast.YieldFrom(value=n.value.value))))
        c = node.value.value
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == ctx["func_pai"].name and len(c.args) == 1:
            out.append((1, idx, ln, "rec:unwrap", f"L{ln}: yield {c.func.id}(x) -> yield x", lambda n: setattr(n.value, "value", n.value.value.args[0])))
    return out


def _mut_return(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = []
    if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == ctx["func_pai"].name and len(node.value.args) == 1:
        out.append((1, idx, ln, "rec:unwrap", f"L{ln}: return {node.value.func.id}(x) -> return x", lambda n: setattr(n, "value", n.value.args[0])))
    if ctx["eh_recursiva"] and isinstance(node.value, ast.List):
        if len(node.value.elts) == 0:
            out.append((1, idx, ln, "rec:base_return", f"L{ln}: return [] -> [[]]", lambda n: setattr(n, "value", ast.List(elts=[ast.List(elts=[], ctx=ast.Load())], ctx=ast.Load()))))
            for av in ctx["arg_vars"]:
                if _grupo_tipo(ctx["var_types"].get(av)) in ("NUM", None):
                    out.append((1, idx, ln, "rec:base_return", f"L{ln}: return [] -> [{av}]", lambda n, v=av: setattr(n, "value", ast.List(elts=[ast.Name(id=v, ctx=ast.Load())], ctx=ast.Load()))))
        elif len(node.value.elts) == 1:
            out.append((2, idx, ln, "rec:base_return", f"L{ln}: return [...] -> []", lambda n: setattr(n, "value", ast.List(elts=[], ctx=ast.Load()))))
    return out


def _mut_constant(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    if type(node.value) is int and node.value in (0, 1):
        pai = ctx["parent_map"].get(id(node))
        if isinstance(pai, (ast.Call, ast.Subscript, ast.Slice, ast.BinOp, ast.Compare, ast.Return)):
            ni = 1 - node.value
            return [(2, idx, ln, f"const:{node.value}->{ni}", f"L{ln}: {node.value} -> {ni}", lambda n, v=ni: setattr(n, "value", v))]
    return []


def _mut_cond_branch(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    out = _mut_block_deep(node, idx, ctx)
    if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
        out.append((2, idx, ln, "unary:remove_not", f"L{ln}: remove 'not'", lambda n: setattr(n, "test", n.test.operand)))
    else:
        out.append((2, idx, ln, "unary:add_not", f"L{ln}: add 'not'", lambda n: setattr(n, "test", ast.UnaryOp(op=ast.Not(), operand=n.test))))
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
    if not em_alvo or node.id not in ctx["vars_func"] or not (2 <= len(ctx["vars_func"]) <= 12):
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


DISPATCH_DEEP = {
    ast.Compare: _mut_compare,
    ast.BinOp: _mut_bin_ou_aug,
    ast.AugAssign: _mut_bin_ou_aug,
    ast.BoolOp: _mut_boolop,
    ast.Attribute: _mut_attr,
    ast.Call: _mut_call,
    ast.For: _mut_block_deep,
    ast.Constant: _mut_constant,
    ast.If: _mut_cond_branch,
    ast.While: _mut_cond_branch,
    ast.Expr: _mut_expr,
    ast.Return: _mut_return,
    ast.FunctionDef: _mut_block_deep,
    ast.Name: _mut_name_swap,
}


def extrair_candidatos_deep(cirurgiao, orig_code, regras_permitidas, res_qrag, sbfl_scores, ln_prioritaria, var_types):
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
            vars_f = [a.arg for a in n.args.args]
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vars_f:
                    vars_f.append(sub.id)
            vars_f = [v for v in vars_f if v not in BUILTINS_IGNORAR]
            eh_rec = any(isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == n.name for sub in ast.walk(n))
            num_ing = []
            for sub in ast.walk(n):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "len" and len(sub.args) == 1:
                    txt = ast.unparse(sub)
                    if all(t[0] != txt for t in num_ing):
                        num_ing.append((txt, sub))
            for v in vars_f:
                if _grupo_tipo(var_types.get(v)) == "NUM":
                    num_ing.append((v, ast.Name(id=v, ctx=ast.Load())))
            seq_str = [a.arg for a in n.args.args if _grupo_tipo(var_types.get(a.arg)) in ("SEQ", "STR")]
            ing_por_func[id(n)] = {
                "vars_func": vars_f,
                "arg_vars": [a.arg for a in n.args.args if a.arg not in BUILTINS_IGNORAR],
                "seq_or_str_args": seq_str,
                "num_ingredients": num_ing,
                "eh_recursiva": eh_rec,
            }

    brutos = []
    for idx, node in enumerate(nodes):
        handler = DISPATCH_DEEP.get(type(node))
        f_pai = func_pai(node) if handler else None
        if f_pai is None:
            continue
        ctx = {"func_pai": f_pai, "parent_map": parent_map, "var_types": var_types, **ing_por_func[id(f_pai)]}
        for item in handler(node, idx, ctx):
            if item[3] in regras_permitidas:
                brutos.append(item)

    def score_ini(item):
        tier, idx, ln, rid, _, _ = item
        sbfl = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        res = res_qrag.get(rid, 0.0)
        return (tier - min(1.6, res * 2.0), -sbfl, -res, idx)

    brutos.sort(key=score_ini)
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
        if cand.strip() in vistos:
            continue
        try:
            compile(cand, "<mut>", "exec")
        except SyntaxError:
            continue
        vistos.add(cand.strip())
        anc = set()
        cur = nodes[idx]
        while cur is not None:
            anc.add(node_to_idx[id(cur)])
            cur = parent_map.get(id(cur))
        sbfl_val = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        candidatos.append({"idx": idx, "ln": ln, "tier": tier, "rid": rid, "desc": desc, "mut_fn": mut_fn, "code": cand, "sbfl": sbfl_val, "res": res_qrag.get(rid, 0.0), "ancestors": anc})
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


def rodar_onda_qubo(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, base_code, qrag, max_rounds):
    base_ev = avaliador.avaliar(base_code, coletar_sbfl=True, budget_total=2.0)
    sbfl_scores = base_ev["sbfl"]
    best_passed = base_ev["passed"]
    best_fitness = base_ev["fitness"]
    total_casos = base_ev["total"]
    var_types = base_ev["var_types"]
    ln_prio = base_ev["first_err"][1] if base_ev["first_err"] else None
    sintoma = diagnosticar_sintoma_log(base_ev["first_err"])
    res_qrag, regras_permitidas = consultar_qrag(qrag, base_code, sintoma)

    tree_base, cands = extrair_candidatos_deep(cirurgiao, base_code, regras_permitidas, res_qrag, sbfl_scores, ln_prio, var_types)
    n_vars = len(cands)
    if tree_base is None or n_vars == 0:
        return {"ok": False, "anneals": 0, "beam": [], "best_passed": best_passed, "total": total_casos, "best_fit": best_fitness, "sintoma": sintoma}

    Q, conflitos = {}, set()
    for i, ci in enumerate(cands):
        Q[(i, i)] = round(0.5 * ci["tier"] - 2.4 * ci["sbfl"] - 2.0 * ci["res"], 4)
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
    beam_pool: list[tuple[float, int, str, str]] = []

    for _ in range(max_rounds):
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
                ok_sub, _, _ = rodar_pytest_subprocesso(prog_path.parent.parent, test_file, timeout_s=4.0)
                escrever_seguro(prog_path, orig_code)
                if ok_sub:
                    return {"ok": True, "anneals": qubo_calls, "rule_id": cands[i]["rid"], "desc": cands[i]["desc"], "sintoma": sintoma}

            if ev["fitness"] > base_ev["fitness"] + 1e-4:
                beam_pool.append((ev["fitness"], ev["passed"], cands[i]["code"], cands[i]["rid"]))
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
            cand_combo = None if tem_conflito else compor_mutacoes_qubo(cirurgiao, tree_base, base_code, cands, ativos)
            if cand_combo is not None:
                ev_c = avaliador.avaliar(cand_combo, coletar_sbfl=False, budget_total=1.5)
                if ev_c["ok"] or (ev_c.get("had_timeout") and ev_c["passed"] >= max(1, total_casos - 1)):
                    escrever_seguro(prog_path, cand_combo)
                    ok_sub, _, _ = rodar_pytest_subprocesso(prog_path.parent.parent, test_file, timeout_s=4.0)
                    escrever_seguro(prog_path, orig_code)
                    if ok_sub:
                        rid_c = "+".join(cands[i]["rid"] for i in ativos)
                        return {"ok": True, "anneals": qubo_calls, "rule_id": rid_c, "desc": rid_c, "sintoma": sintoma}
                if ev_c["fitness"] > best_fitness + 1e-4:
                    best_fitness = ev_c["fitness"]
                    best_passed = max(best_passed, ev_c["passed"])
                    beam_pool.append((ev_c["fitness"], ev_c["passed"], cand_combo, "+".join(cands[i]["rid"] for i in ativos)))

            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0

    beam_pool.sort(key=lambda x: x[0], reverse=True)
    vistos_b = set()
    top_beam = []
    for fit_b, pas_b, cod_b, rid_b in beam_pool:
        if cod_b not in vistos_b:
            vistos_b.add(cod_b)
            top_beam.append((fit_b, pas_b, cod_b, rid_b))
        if len(top_beam) >= BEAM_TOP_K:
            break

    return {"ok": False, "anneals": qubo_calls, "beam": top_beam, "best_passed": best_passed, "total": total_casos, "best_fit": best_fitness, "sintoma": sintoma}


def resolver_caso_deep(brain, cirurgiao, qrag, pasta, prog_name, test_file):
    t0 = time.perf_counter()
    brain.reset(math.pi / 2)
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    avaliador = AvaliadorRapidoRAM(pasta, prog_path, test_file)
    if not avaliador.suporta_ram:
        return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "gen": 0, "sintoma": "NO_RAM", "fit": "0/?"}

    # Gera??o 1 (sobre c?digo original)
    r1 = rodar_onda_qubo(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, orig_code, qrag, MAX_QUBO_ROUNDS)
    tot_ann = r1["anneals"]
    if r1["ok"]:
        return {"ok": True, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": tot_ann, "gen": 1, "sintoma": r1["sintoma"], "rule_id": r1["rule_id"], "desc": r1["desc"]}

    # Gera??o 2 (Beam Search K=3 sobre os melhores parciais!)
    best_p, best_f, total_c = r1["best_passed"], r1["best_fit"], r1["total"]
    for _, _, beam_code, beam_rid in r1["beam"]:
        r2 = rodar_onda_qubo(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, beam_code, qrag, max_rounds=45)
        tot_ann += r2["anneals"]
        if r2["ok"]:
            return {"ok": True, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": tot_ann, "gen": 2, "sintoma": r1["sintoma"], "rule_id": f"{beam_rid} -> {r2['rule_id']}", "desc": r2["desc"]}
        if r2["best_fit"] > best_f:
            best_f = r2["best_fit"]
            best_p = max(best_p, r2["best_passed"])

    escrever_seguro(prog_path, orig_code)
    return {"ok": False, "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": tot_ann, "gen": 2 if r1["beam"] else 1, "sintoma": r1["sintoma"], "fit": f"{best_p}/{total_c} ({best_f*100:.0f}%)"}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("? Pasta _bench_quixbugs n?o encontrada.")
        return

    qrag = None
    if QRAG_CACHE_V2.exists() and (QRAG_CACHE_V2 / "meta_regras.json").exists():
        qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(QRAG_CACHE_V2))
        qrag.warmup()

    brain = QuantumBrain()
    cirurgiao = MEABugSurgeonQuix()

    print("=" * 118)
    print(f"???? BUSCA PROFUNDA NOS {len(PENDENTES_ALVO)} CASOS PENDENTES (BASE_REC + UNWRAP + HOIST/SINK + BEAM K={BEAM_TOP_K}) ? ZERO-LLM")
    print("=" * 118, flush=True)

    resolvidos = 0
    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_deep12"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, prog in enumerate(PENDENTES_ALVO, 1):
            res = resolver_caso_deep(brain, cirurgiao, qrag, pasta_tmp, prog, f"python_testcases/test_{prog}.py")
            if res["ok"]:
                resolvidos += 1
                print(f"[{idx:02d}/{len(PENDENTES_ALVO)}] [{prog:<26}] ? GEN-{res['gen']} OK | {res['ms']:7.1f} ms | Ann:{res['anneals']:3d} | [{res['sintoma']:<14}] `{res['rule_id']}`", flush=True)
            else:
                print(f"[{idx:02d}/{len(PENDENTES_ALVO)}] [{prog:<26}] ? FALHA    | {res['ms']:7.1f} ms | Ann:{res['anneals']:3d} | [{res['sintoma']:<14}] Fit:{res['fit']}", flush=True)

    print("\n" + "=" * 118)
    print(f"?? RECUPERADOS DOS {len(PENDENTES_ALVO)} PENDENTES: {resolvidos}/{len(PENDENTES_ALVO)} | NOVO TOTAL GLOBAL ESTIMADO: {27 + resolvidos}/40 ({(27+resolvidos)/40*100:.1f}%)")
    print("=" * 118)


if __name__ == "__main__":
    main()
