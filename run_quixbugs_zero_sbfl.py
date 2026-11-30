# -*- coding: utf-8 -*-
"""
BENCHMARK QUIXBUGS (40 CASOS) — MODO 100% ZERO-LLM COM:
• Passo 1: Avaliador Rápido em Memória (pytest collection 1x + exec RAM + watchdog settrace)
• Passo 2: SBFL Ochiai (localização de falhas) + Fitness Contínua (Hill Climbing multi-passo)
• Passo 3: Templates aprendidos via Anti-Unification (`mea_learned_templates.json`) + Memória (`mea_zero_memory.json`)
• Selo Final: 1 verificação oficial via `subprocess pytest` antes de aprovar qualquer correção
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
from pathlib import Path
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
MEMORY_PATH = Path("mea_zero_memory.json")
TEMPLATES_PATH = Path("mea_learned_templates.json")

MAX_MUTACOES_R1 = 60
MAX_MUTACOES_R2 = 30


class SBPRTimeout(BaseException):
    """Exceção interna para interromper loops infinitos sem ser capturada por `except Exception`."""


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
            data.setdefault("rule_stats", {})
            data.setdefault("descobertas", {})
            return data
        except Exception:
            pass
    return {"rule_stats": {}, "descobertas": {}}


def carregar_templates() -> list[dict]:
    if TEMPLATES_PATH.exists():
        try:
            return json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def registrar_descoberta(memoria: dict, prog_name: str, rule_id: str, desc: str, orig_code: str, fixed_code: str) -> None:
    st = memoria["rule_stats"].setdefault(rule_id, {"hits": 0})
    st["hits"] += 1
    diff_txt = "\n".join(
        difflib.unified_diff(orig_code.splitlines(), fixed_code.splitlines(), fromfile="buggy.py", tofile="fixed.py", n=1, lineterm="")
    )
    memoria["descobertas"][prog_name] = {"rule_id": rule_id, "desc": desc, "diff": diff_txt}
    MEMORY_PATH.write_text(json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8")


# ==============================================================================
# PASSO 1 & 2: COLETOR PYTEST + EXECUTOR EM MEMÓRIA + SBFL OCHIAI
# ==============================================================================
class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


class AvaliadorRapidoRAM:
    """Coleta casos do pytest uma vez e executa candidatos em RAM com SBFL Ochiai."""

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
        if not self.suporta_ram:
            self.motivo_fallback = "empty_casos"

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
            try:
                sys.settrace(tracer)
                fn(**args_copia)
                ok_caso = True
            except SBPRTimeout:
                had_timeout = True
                if first_err is None:
                    first_err = ("TIMEOUT", None)
            except BaseException as exc:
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

            if ok_caso:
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

        return {
            "ok": passed == total and total > 0,
            "passed": passed,
            "total": total,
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
# GERADOR DE MUTAÇÕES (TEMPLATES APRENDIDOS + SBFL + MEMÓRIA)
# ==============================================================================
def gerar_mutacoes_ast(
    cirurgiao: MEABugSurgeonQuix,
    orig_code: str,
    memoria: dict,
    templates_minerados: list[dict],
    sbfl_scores: dict[int, float] | None = None,
    ln_prioritaria: int | None = None,
    limite: int = MAX_MUTACOES_R1,
) -> list[tuple[str, str, str]]:
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return []

    nodes = list(ast.walk(tree))
    parent_map: dict[int, ast.AST] = {}
    for p in nodes:
        for ch in ast.iter_child_nodes(p):
            parent_map[id(ch)] = p

    def funcao_pai(n: ast.AST) -> ast.FunctionDef | None:
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    builtins_ignorar = {
        "len", "range", "enumerate", "min", "max", "sum", "any", "all",
        "int", "float", "str", "list", "dict", "set", "tuple", "bool",
        "sorted", "reversed", "abs", "zip", "map", "filter", "isinstance",
        "None", "True", "False",
    }
    vars_por_func: dict[int, list[str]] = {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            vs = [a.arg for a in n.args.args]
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vs:
                    vs.append(sub.id)
            vars_por_func[id(n)] = [v for v in vs if v not in builtins_ignorar]

    learned_kinds = {t.get("kind") for t in templates_minerados}
    learned_method_swaps = [(t["from"], t["to"]) for t in templates_minerados if t.get("kind") == "method_swap"]

    cmp_swaps = {
        ast.Lt: [(ast.LtE, "< -> <="), (ast.Gt, "< -> >")],
        ast.LtE: [(ast.Lt, "<= -> <"), (ast.GtE, "<= -> >=")],
        ast.Gt: [(ast.GtE, "> -> >="), (ast.Lt, "> -> <")],
        ast.GtE: [(ast.Gt, ">= -> >"), (ast.LtE, ">= -> <=")],
        ast.Eq: [(ast.NotEq, "== -> !=")],
        ast.NotEq: [(ast.Eq, "!= -> ==")],
        ast.Is: [(ast.IsNot, "is -> is not")],
        ast.IsNot: [(ast.Is, "is not -> is")],
        ast.In: [(ast.NotIn, "in -> not in")],
        ast.NotIn: [(ast.In, "not in -> in")],
    }
    bin_swaps = {
        ast.Add: [(ast.Sub, "+ -> -")],
        ast.Sub: [(ast.Add, "- -> +")],
        ast.Div: [(ast.FloorDiv, "/ -> //")],
        ast.FloorDiv: [(ast.Div, "// -> /")],
        ast.BitXor: [(ast.BitAnd, "^ -> &"), (ast.BitOr, "^ -> |")],
        ast.BitAnd: [(ast.BitXor, "& -> ^"), (ast.BitOr, "& -> |")],
        ast.BitOr: [(ast.BitAnd, "| -> &"), (ast.BitXor, "| -> ^")],
    }
    call_swaps = {"min": "max", "max": "min", "any": "all", "all": "any"}
    rule_stats = memoria.get("rule_stats", {})

    def hits(rid: str) -> int:
        return int(rule_stats.get(rid, {}).get("hits", 0))

    def score_linha(ln: int | None) -> float:
        if ln is None:
            return 0.0
        sc = (sbfl_scores or {}).get(ln, 0.0)
        if ln_prioritaria is not None and ln == ln_prioritaria:
            sc += 1.0
        return sc

    especs: list[tuple[int, float, int, int, str, str, object]] = []

    for idx, node in enumerate(nodes):
        f_pai = funcao_pai(node)
        if f_pai is None:
            continue

        ln = getattr(node, "lineno", None)
        neg_sbfl = -round(score_linha(ln), 4)

        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op_cls = type(node.ops[0])
            if op_cls in cmp_swaps:
                for tier_op, (novo_cls, rot) in enumerate(cmp_swaps[op_cls], start=1):
                    rid = f"cmp:{op_cls.__name__}->{novo_cls.__name__}"
                    especs.append((tier_op, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: {rot}", lambda n, c=novo_cls: setattr(n, "ops", [c()])))

        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            op_cls = type(node.op)
            if op_cls in bin_swaps:
                pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
                suf = "=" if isinstance(node, ast.AugAssign) else ""
                for novo_cls, rot in bin_swaps[op_cls]:
                    rid = f"{pref}:{op_cls.__name__}->{novo_cls.__name__}"
                    especs.append((1, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: {rot}{suf}", lambda n, c=novo_cls: setattr(n, "op", c())))

        elif isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                rid = "bool:And->Or"
                especs.append((1, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: and -> or", lambda n: setattr(n, "op", ast.Or())))
            elif isinstance(node.op, ast.Or):
                rid = "bool:Or->And"
                especs.append((1, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: or -> and", lambda n: setattr(n, "op", ast.And())))

        elif isinstance(node, ast.Attribute):
            for de, para in learned_method_swaps:
                if node.attr == de:
                    rid = f"tpl_method:{de}->{para}"
                    especs.append((1, neg_sbfl, -hits(rid) - 2, idx, rid, f"L{ln}: .{de}() -> .{para}()", lambda n, p=para: setattr(n, "attr", p)))

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "pop" and len(node.args) == 0 and "pop_to_pop0" in learned_kinds:
                rid = "tpl:pop_to_pop0"
                especs.append((1, neg_sbfl, -hits(rid) - 2, idx, rid, f"L{ln}: .pop() -> .pop(0)", lambda n: setattr(n, "args", [ast.Constant(value=0)])))

            elif isinstance(node.func, ast.Name):
                fn = node.func.id
                if fn in call_swaps:
                    novo_fn = call_swaps[fn]
                    rid = f"call:{fn}->{novo_fn}"
                    especs.append((1, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: {fn} -> {novo_fn}", lambda n, nf=novo_fn: setattr(n.func, "id", nf)))

                if fn in ("range", f_pai.name):
                    for ai, arg in enumerate(node.args):
                        if isinstance(arg, ast.Name):
                            especs.append((1 if "call_arg_add1" in learned_kinds else 2, neg_sbfl, -hits("call_arg:+1"), idx, "call_arg:+1", f"L{ln}: {fn}(..{arg.id}+1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Add(), right=ast.Constant(value=1)))))
                            especs.append((2, neg_sbfl, -hits("call_arg:-1"), idx, "call_arg:-1", f"L{ln}: {fn}(..{arg.id}-1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Sub(), right=ast.Constant(value=1)))))
                        elif isinstance(arg, ast.BinOp) and isinstance(arg.right, ast.Constant) and type(arg.right.value) is int and arg.right.value == 1 and isinstance(arg.op, (ast.Add, ast.Sub)):
                            especs.append((2, neg_sbfl, -hits("call_arg:strip1"), idx, "call_arg:strip1", f"L{ln}: {fn}(..remove +/-1..)", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))

                    if fn == f_pai.name and len(node.args) >= 2:
                        for ai in range(len(node.args) - 1):
                            especs.append((2, neg_sbfl, -hits("call_arg:swap"), idx, "call_arg:swap", f"L{ln}: {fn}(swap args {ai},{ai+1})", lambda n, i=ai: n.args.__setitem__(slice(i, i + 2), [n.args[i + 1], n.args[i]])))

        elif isinstance(node, ast.For) and isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "enumerate":
            if node.iter.args and isinstance(node.iter.args[0], ast.Name):
                atual = node.iter.args[0].id
                locais = vars_por_func.get(id(f_pai), [])
                tier_enum = 1 if "for_enum_var_swap" in learned_kinds else 2
                for outro in locais:
                    if outro != atual:
                        rid = "tpl:for_enum_var_swap"
                        especs.append((tier_enum, neg_sbfl, -hits(rid) - 2, idx, rid, f"L{ln}: enumerate({atual}) -> enumerate({outro})", lambda n, v=outro: setattr(n.iter.args[0], "id", v)))

        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            novo_b = not node.value
            rid = f"const:{node.value}->{novo_b}"
            especs.append((1, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: {node.value} -> {novo_b}", lambda n, v=novo_b: setattr(n, "value", v)))

        elif isinstance(node, ast.Constant) and type(node.value) is int and node.value in (0, 1):
            pai = parent_map.get(id(node))
            em_range = isinstance(pai, ast.Call) and isinstance(pai.func, ast.Name) and pai.func.id == "range"
            if em_range or isinstance(pai, (ast.Subscript, ast.Slice, ast.BinOp, ast.Compare, ast.Return)):
                novo_i = 1 - node.value
                rid = f"const:{node.value}->{novo_i}"
                especs.append((2, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: {node.value} -> {novo_i}", lambda n, v=novo_i: setattr(n, "value", v)))

        elif isinstance(node, (ast.If, ast.While)):
            if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
                especs.append((2, neg_sbfl, -hits("unary:remove_not"), idx, "unary:remove_not", f"L{ln}: remove 'not'", lambda n: setattr(n, "test", n.test.operand)))
            else:
                especs.append((2, neg_sbfl, -hits("unary:add_not"), idx, "unary:add_not", f"L{ln}: add 'not'", lambda n: setattr(n, "test", ast.UnaryOp(op=ast.Not(), operand=n.test))))

        elif isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Name):
                especs.append((2, neg_sbfl, -hits("assign:var-1"), idx, "assign:var-1", f"L{ln}: {node.value.id} -> {node.value.id} - 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Sub(), right=ast.Constant(value=1)))))
                especs.append((2, neg_sbfl, -hits("assign:var+1"), idx, "assign:var+1", f"L{ln}: {node.value.id} -> {node.value.id} + 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Add(), right=ast.Constant(value=1)))))
            elif isinstance(node.value, ast.BinOp) and isinstance(node.value.right, ast.Constant) and type(node.value.right.value) is int and node.value.right.value == 1 and isinstance(node.value.op, (ast.Add, ast.Sub)):
                especs.append((2, neg_sbfl, -hits("assign:strip1"), idx, "assign:strip1", f"L{ln}: remove +/- 1", lambda n: setattr(n, "value", n.value.left)))

        elif isinstance(node, ast.Slice):
            if isinstance(node.lower, ast.Name):
                especs.append((2, neg_sbfl, -hits("slice:+1"), idx, "slice:+1", f"L{ln}: slice lower +1", lambda n: setattr(n, "lower", ast.BinOp(left=n.lower, op=ast.Add(), right=ast.Constant(value=1)))))
                especs.append((2, neg_sbfl, -hits("slice:-1"), idx, "slice:-1", f"L{ln}: slice lower -1", lambda n: setattr(n, "lower", ast.BinOp(left=n.lower, op=ast.Sub(), right=ast.Constant(value=1)))))
            if isinstance(node.upper, ast.Name):
                especs.append((2, neg_sbfl, -hits("slice:+1"), idx, "slice:+1", f"L{ln}: slice upper +1", lambda n: setattr(n, "upper", ast.BinOp(left=n.upper, op=ast.Add(), right=ast.Constant(value=1)))))
                especs.append((2, neg_sbfl, -hits("slice:-1"), idx, "slice:-1", f"L{ln}: slice upper -1", lambda n: setattr(n, "upper", ast.BinOp(left=n.upper, op=ast.Sub(), right=ast.Constant(value=1)))))

        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            pai = parent_map.get(id(node))
            em_alvo_var = (
                (isinstance(pai, ast.For) and node is pai.iter)
                or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
                or (isinstance(pai, ast.Call) and node in pai.args)
                or (isinstance(pai, ast.Return) and node is pai.value)
            )
            if em_alvo_var:
                locais = vars_por_func.get(id(f_pai), [])
                if 2 <= len(locais) <= 10 and node.id in locais:
                    rid = "var:swap"
                    for outro in locais:
                        if outro != node.id:
                            especs.append((3, neg_sbfl, -hits(rid), idx, rid, f"L{ln}: var '{node.id}' -> '{outro}'", lambda n, v=outro: setattr(n, "id", v)))

    especs.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    mutacoes: list[tuple[str, str, str]] = []
    vistos: set[str] = {orig_code.strip()}

    for _, _, _, idx, rid, desc, mut_fn in especs:
        if len(mutacoes) >= limite:
            break
        tree_mut = copy.deepcopy(tree)
        alvo = list(ast.walk(tree_mut))[idx]
        mut_fn(alvo)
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
        mutacoes.append((cand, rid, desc))

    return mutacoes


# ==============================================================================
# RESOLVEDOR ZERO-LLM (CRASH AST + SBFL + HILL CLIMBING + TEMPLATES)
# ==============================================================================
def resolver_caso(
    cirurgiao: MEABugSurgeonQuix,
    memoria: dict,
    templates_minerados: list[dict],
    pasta: Path,
    prog_name: str,
    test_file: str,
) -> dict:
    t0 = time.perf_counter()
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # ==========================================================================
    # ESTÁGIO 1A: CRASH / RUNTIME AST (timeout seguro 4.0s)
    # ==========================================================================
    modificou_estagio1 = False
    ln_prioritaria: int | None = None

    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
        if ok:
            fixed_code = prog_path.read_text(encoding="utf-8-sig")
            if t_mea > 1:
                registrar_descoberta(memoria, prog_name, "crash:runtime_ast", f"Crash AST ({t_mea - 1} rounds)", orig_code, fixed_code)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"status": "ZERO_LLM_CRASH", "ms": ms}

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
        modificou_estagio1 = True

    if modificou_estagio1:
        escrever_seguro(prog_path, orig_code)

    # ==========================================================================
    # ESTÁGIO 1B: AVALIADOR RÁPIDO EM RAM + SBFL OCHIAI + HILL CLIMBING
    # ==========================================================================
    avaliador = AvaliadorRapidoRAM(pasta, prog_path, test_file)

    if avaliador.suporta_ram:
        base_eval = avaliador.avaliar(orig_code, coletar_sbfl=True, budget_total=1.2)
        sbfl_scores = base_eval["sbfl"]
        base_passed = base_eval["passed"]
        total_casos = base_eval["total"]
        if base_eval["first_err"] and base_eval["first_err"][1] is not None:
            ln_prioritaria = base_eval["first_err"][1]

        melhor_parcial: tuple[int, str, str, str] | None = None
        muts_r1 = gerar_mutacoes_ast(cirurgiao, orig_code, memoria, templates_minerados, sbfl_scores=sbfl_scores, ln_prioritaria=ln_prioritaria, limite=MAX_MUTACOES_R1)

        for idx_m, (cand, rid, desc) in enumerate(muts_r1, 1):
            ev = avaliador.avaliar(cand, coletar_sbfl=False, budget_total=1.5)
            if ev["ok"] or (ev.get("had_timeout") and ev["passed"] >= max(1, total_casos - 1)):
                escrever_seguro(prog_path, cand)
                ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                if ok_sub:
                    registrar_descoberta(memoria, prog_name, rid, desc, orig_code, cand)
                    ms = round((time.perf_counter() - t0) * 1000, 2)
                    return {"status": "ZERO_LLM_MUT", "ms": ms, "mut_idx": idx_m, "mut_total": len(muts_r1), "desc": desc, "regra": rid, "fit": f"{total_casos}/{total_casos}"}

            if ev["passed"] > base_passed and (melhor_parcial is None or ev["passed"] > melhor_parcial[0]):
                melhor_parcial = (ev["passed"], cand, rid, desc)

        if melhor_parcial is not None:
            melhor_p, base_r2, rid1, desc1 = melhor_parcial
            ev_r2_base = avaliador.avaliar(base_r2, coletar_sbfl=True, budget_total=1.0)
            muts_r2 = gerar_mutacoes_ast(cirurgiao, base_r2, memoria, templates_minerados, sbfl_scores=ev_r2_base["sbfl"], limite=MAX_MUTACOES_R2)
            for idx_m2, (cand2, rid2, desc2) in enumerate(muts_r2, 1):
                ev2 = avaliador.avaliar(cand2, coletar_sbfl=False, budget_total=1.5)
                if ev2["ok"] or (ev2.get("had_timeout") and ev2["passed"] >= max(1, total_casos - 1)):
                    escrever_seguro(prog_path, cand2)
                    ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=4.0)
                    if ok_sub:
                        registrar_descoberta(memoria, prog_name, f"{rid1}+{rid2}", f"{desc1} + {desc2}", orig_code, cand2)
                        ms = round((time.perf_counter() - t0) * 1000, 2)
                        return {"status": "ZERO_LLM_HC2", "ms": ms, "mut_idx": len(muts_r1) + idx_m2, "desc": f"{desc1} -> {desc2}", "regra": f"{rid1}+{rid2}", "fit": f"{base_passed}->{melhor_p}->{total_casos}/{total_casos}"}

        escrever_seguro(prog_path, orig_code)
        ms = round((time.perf_counter() - t0) * 1000, 2)
        melhor_txt = f"{melhor_parcial[0]}/{total_casos}" if melhor_parcial else f"{base_passed}/{total_casos}"
        return {"status": "NAO_RESOLVIDO", "ms": ms, "mut_tentadas": len(muts_r1), "modo": "RAM+SBFL", "fit": melhor_txt}

    muts_fb = gerar_mutacoes_ast(cirurgiao, orig_code, memoria, templates_minerados, ln_prioritaria=ln_prioritaria, limite=25)
    for idx_m, (cand, rid, desc) in enumerate(muts_fb, 1):
        escrever_seguro(prog_path, cand)
        ok_sub, _, _ = rodar_pytest_subprocesso(pasta, test_file, timeout_s=2.0)
        if ok_sub:
            registrar_descoberta(memoria, prog_name, rid, desc, orig_code, cand)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"status": "ZERO_LLM_MUT", "ms": ms, "mut_idx": idx_m, "mut_total": len(muts_fb), "desc": desc, "regra": rid, "fit": "subproc"}

    escrever_seguro(prog_path, orig_code)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"status": "NAO_RESOLVIDO", "ms": ms, "mut_tentadas": len(muts_fb), "modo": f"SUBPROC({avaliador.motivo_fallback})", "fit": "0/?"}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    memoria = carregar_memoria()
    templates_minerados = carregar_templates()

    print("=" * 112)
    print(f"⚡ QUIXBUGS 100% ZERO-LLM: RAM+SBFL Ochiai + Hill Climbing | Templates: {len(templates_minerados)} | Regras Memória: {len(memoria['rule_stats'])}")
    print("=" * 112, flush=True)

    cirurgiao = MEABugSurgeonQuix()
    testes = sorted(TESTS_DIR.glob("test_*.py"))

    crash_ok = 0
    mut_ok = 0
    hc2_ok = 0
    nao_res = 0
    total = 0

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_sbfl"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for tf in testes:
            prog_name = tf.stem.replace("test_", "", 1)
            if not (pasta_tmp / "python_programs" / f"{prog_name}.py").exists():
                continue

            total += 1
            res = resolver_caso(cirurgiao, memoria, templates_minerados, pasta_tmp, prog_name, f"python_testcases/{tf.name}")
            st = res["status"]

            if st == "ZERO_LLM_CRASH":
                crash_ok += 1
                print(f"[{total:02d}/40] [{prog_name:<25}] ⚡ CRASH AST OK  | {res['ms']:8.2f} ms | 0 tokens", flush=True)
            elif st == "ZERO_LLM_MUT":
                mut_ok += 1
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] 🧬 SBFL+MUT OK   | {res['ms']:8.2f} ms | "
                    f"Mut {res['mut_idx']}/{res['mut_total']} ({res['desc']}) | 📚 +{res['regra']}",
                    flush=True,
                )
            elif st == "ZERO_LLM_HC2":
                hc2_ok += 1
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] 🧬🧬 HILL-CLIMB2 | {res['ms']:8.2f} ms | "
                    f"Fit {res['fit']} ({res['desc']}) | 📚 +{res['regra']}",
                    flush=True,
                )
            else:
                nao_res += 1
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] ❌ NÃO RESOLVIDO | {res['ms']:8.2f} ms | "
                    f"{res['modo']} | Fit: {res['fit']} | Testadas: {res['mut_tentadas']}",
                    flush=True,
                )

    total_ok = crash_ok + mut_ok + hc2_ok
    print("\n" + "=" * 112)
    print("📊 PLACAR FINAL QUIXBUGS — 100% ZERO-LLM (RAM + SBFL OCHIAI + HILL CLIMBING + TEMPLATES)")
    print("=" * 112)
    print(f"🏆 Taxa de Resolução Zero-LLM:  {total_ok}/{total} ({(total_ok/max(1,total))*100:.1f}%)")
    print(f"   ├── ⚡ Crash/Runtime AST:    {crash_ok}/{total}")
    print(f"   ├── 🧬 SBFL + Mutação (1p):  {mut_ok}/{total}")
    print(f"   └── 🧬🧬 Hill Climbing (2p): {hc2_ok}/{total}")
    print(f"❌ Não Resolvidos (Rollback):   {nao_res}/{total}")
    print(f"📚 Regras na Memória MEA:       {len(memoria['rule_stats'])}")
    print("=" * 112)


if __name__ == "__main__":
    main()