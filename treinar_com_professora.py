# -*- coding: utf-8 -*-
"""
TREINADOR PROFESSOR-ALUNO v2 (DESTILACAO PROFUNDA DE AST -> Q-RAG 1M -> PROVA CEGA ZERO-LLM)
"""

import argparse
import ast
from collections import Counter
import contextlib
import copy
import importlib
import io
import itertools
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

from mea import QuantumFractalMemory1M
from mea.ast_coder import MEABugSurgeon

HEF_DIR = Path("_bench_humanevalfix")
JSONL_CACHE = HEF_DIR / "humanevalpack_python.jsonl"
PATCHES_V4_DIR = Path("_patches_humanevalfix_v4")
QRAG_CACHE_V2 = Path("_mea_qrag_repair_cache_v2")
TEMPLATES_DISTILLED_PATH = Path("mea_distilled_templates.json")
RFT_TEACHER_JSONL = Path("mea_rft_teacher_dataset.jsonl")
MODELO_OLLAMA = "qwen2.5-coder:7b"

SAFE_BUILTINS = {
    "len", "sum", "abs", "min", "max", "set", "sorted", "list", "dict", "tuple",
    "str", "int", "float", "bool", "range", "enumerate", "zip", "all", "any",
    "round", "reversed", "ord", "chr", "map", "filter", "isinstance", "True", "False", "None",
}


class _TimeoutRAM(BaseException):
    pass


def rodar_pytest(pasta: Path, test_file: str, timeout_s: float = 5.0) -> tuple[bool, str]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta), env=env_limpo, capture_output=True, text=True, timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT: Execution exceeded limit."


def limpar_modulos_hef():
    for mk, mv in list(sys.modules.items()):
        mf = str(getattr(mv, "__file__", "") or "")
        if "hef_" in mk or "hef_" in mf or mk in ("python_programs", "python_testcases") or mk.startswith(("python_programs.", "python_testcases.", "test_hef_")):
            sys.modules.pop(mk, None)
    sys.path[:] = [p for p in sys.path if "hef_teacher" not in p]
    importlib.invalidate_caches()


class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


class AvaliadorRAMSimples:
    def __init__(self, pasta: Path, prog_path: Path, test_file: str):
        self.pasta = pasta
        self.target_file = os.path.normcase(os.path.realpath(str(prog_path)))
        self.test_file = test_file
        self.casos = []
        self.target_mod = None
        self.test_mods = set()
        self.ok = False
        self._preparar()

    def _preparar(self):
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        import pytest
        cwd = os.getcwd()
        p_str = str(self.pasta.resolve())
        if p_str not in sys.path:
            sys.path.insert(0, p_str)
        col = _ColetorPytest()
        try:
            os.chdir(p_str)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", self.test_file], plugins=[col])
        except Exception:
            return
        finally:
            os.chdir(cwd)
        if not col.items:
            return
        for mod in list(sys.modules.values()):
            mf = getattr(mod, "__file__", None)
            if mf and os.path.normcase(os.path.realpath(mf)) == self.target_file:
                self.target_mod = mod
                break
        if self.target_mod is None:
            return
        for it in col.items:
            params = copy.deepcopy(it.callspec.params) if hasattr(it, "callspec") else {}
            self.casos.append((it.obj, params))
            self.test_mods.add(it.module)
        self.ok = len(self.casos) > 0

    def testar(self, codigo: str, budget_total: float = 1.2) -> bool:
        if not self.ok:
            return False
        try:
            exec(compile(codigo, self.target_file, "exec"), self.target_mod.__dict__)
            for tm in self.test_mods:
                for k, v in list(self.target_mod.__dict__.items()):
                    if not k.startswith("__") and k in tm.__dict__:
                        tm.__dict__[k] = v
        except Exception:
            return False

        t0 = time.perf_counter()
        for fn, params in self.casos:
            if time.perf_counter() - t0 > budget_total:
                return False
            deadline = min(t0 + budget_total, time.perf_counter() + 0.5)
            ticks = 0

            def tracer(frame, event, arg):
                nonlocal ticks
                if event in ("call", "line"):
                    ticks += 1
                    if ticks & 2047 == 0 and time.perf_counter() > deadline:
                        raise _TimeoutRAM()
                return tracer if frame.f_code.co_filename == self.target_file else None

            try:
                sys.settrace(tracer)
                fn(**copy.deepcopy(params))
            except BaseException:
                return False
            finally:
                sys.settrace(None)
        return True


def verificar_ollama() -> str | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3.0) as r:
            modelos = [m["name"] for m in json.loads(r.read().decode()).get("models", [])]
        if MODELO_OLLAMA in modelos:
            return MODELO_OLLAMA
        for m in modelos:
            if "coder" in m:
                return m
        return modelos[0] if modelos else None
    except Exception:
        return None


def consultar_professora_llm(modelo: str, entry: str, codigo_orig: str, erro: str, tentativa: int, cod_ant: str | None = None) -> str | None:
    fence = "`" * 3
    bloco_ant = f"\nPrevious rejected attempt:\n{fence}python\n{cod_ant}\n{fence}\n" if (tentativa > 1 and cod_ant) else ""
    prompt = (
        f"Fix the bug in Python function `{entry}`.\n"
        f"Keep the exact function name `{entry}`, signature, and imports. Do NOT add assert statements.\n\n"
        f"Original buggy code:\n{fence}python\n{codigo_orig}\n{fence}\n"
        f"{bloco_ant}\n"
        f"Pytest failure (Attempt {tentativa}):\n{fence}text\n{erro[-1400:]}\n{fence}\n\n"
        f"Return ONLY the complete corrected Python code inside a single {fence}python ... {fence} code block."
    )
    body = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {"temperature": 0.0 if tentativa == 1 else 0.25, "num_ctx": 2048, "num_predict": 1024},
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120.0) as resp:
            txt = json.loads(resp.read().decode()).get("response", "")
            blocos = re.findall(rf"{fence}(?:python)?\s*([\s\S]*?){fence}", txt)
            return blocos[-1].strip() if blocos else txt.strip()
    except Exception as e:
        print(f"   [AVISO] Falha HTTP Ollama: {e}")
        return None


def inferir_tipos_funcao(func_node: ast.FunctionDef) -> dict[str, str]:
    tipos: dict[str, str] = {}

    def map_ann(ann) -> str:
        if ann is None:
            return "ANY"
        txt = ast.unparse(ann).lower()
        if "str" in txt and "list" not in txt and "dict" not in txt:
            return "STR"
        if any(k in txt for k in ("list", "tuple", "sequence", "iterable")):
            return "SEQ"
        if any(k in txt for k in ("int", "float")):
            return "NUM"
        return "ANY"

    for arg in func_node.args.args:
        tipos[arg.arg] = map_ann(arg.annotation)

    for sub in ast.walk(func_node):
        if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            vn = sub.targets[0].id
            if vn not in tipos or tipos[vn] == "ANY":
                if isinstance(sub.value, (ast.List, ast.ListComp)):
                    tipos[vn] = "SEQ"
                elif isinstance(sub.value, ast.Constant):
                    if isinstance(sub.value.value, str):
                        tipos[vn] = "STR"
                    elif isinstance(sub.value.value, (int, float)) and not isinstance(sub.value.value, bool):
                        tipos[vn] = "NUM"
        elif isinstance(sub, ast.For) and isinstance(sub.iter, ast.Call) and isinstance(sub.iter.func, ast.Name) and sub.iter.func.id == "range":
            if isinstance(sub.target, ast.Name) and tipos.get(sub.target.id, "ANY") == "ANY":
                tipos[sub.target.id] = "NUM"
    return tipos


def extrair_tokens_ast(codigo: str, bug_type: str) -> str:
    toks = [f"err_{bug_type.replace(' ', '_')}"]
    try:
        tree = ast.parse(codigo)
        for n in ast.walk(tree):
            if isinstance(n, ast.While): toks.append("ast_while_loop")
            elif isinstance(n, ast.For): toks.append("ast_for_loop")
            elif isinstance(n, ast.If): toks.append("ast_if_branch")
            elif isinstance(n, ast.Compare): toks.append("ast_cmp")
            elif isinstance(n, ast.BinOp): toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
            elif isinstance(n, ast.Subscript): toks.append("ast_subscript")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range": toks.append("ast_range")
    except Exception:
        pass
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:14])


# ==============================================================================
# DESTILADOR PROFUNDO (EXTRAI LICOES INTERNAS DA PROFESSORA)
# ==============================================================================
def _abstrair_subarvore(node_sub: ast.AST, tipos_vars: dict[str, str], vars_conhecidas: set[str]) -> tuple[str, list[tuple[str, str]]] | None:
    cp = copy.deepcopy(node_sub)
    mapa_slots: dict[str, str] = {}
    contadores = {"SEQ": 0, "STR": 0, "NUM": 0, "ANY": 0}
    slots_usados: list[tuple[str, str]] = []

    class Slotifier(ast.NodeTransformer):
        def visit_Name(self, n):
            if n.id in SAFE_BUILTINS:
                return n
            if n.id in vars_conhecidas:
                if n.id not in mapa_slots:
                    tp = tipos_vars.get(n.id, "ANY")
                    idx = contadores[tp]
                    contadores[tp] += 1
                    slot = f"_SLOT_{tp}_{idx}"
                    mapa_slots[n.id] = slot
                    slots_usados.append((slot, tp))
                n.id = mapa_slots[n.id]
            return n

    cp = Slotifier().visit(cp)
    ast.fix_missing_locations(cp)
    if not slots_usados:
        return None
    try:
        src = ast.unparse(cp)
        ast.parse(src)
        return src, slots_usados
    except Exception:
        return None


def _eh_range(n) -> bool:
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range"


def destilar_templates_de_par(entry: str, buggy_code: str, fixed_code: str) -> list[dict]:
    try:
        ta = ast.parse(buggy_code)
        tb = ast.parse(fixed_code)
    except SyntaxError:
        return []

    fa = next((n for n in ta.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    fb = next((n for n in tb.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    if fa is None or fb is None:
        return []

    tipos = inferir_tipos_funcao(fa)
    vars_conhecidas = set(tipos.keys())
    templates: list[dict] = []

    # 1. Licoes em `range(...)` (ex: prime_fib, largest_divisor, is_palindrome)
    ranges_a = [n for n in ast.walk(fa) if _eh_range(n)]
    ranges_b = [n for n in ast.walk(fb) if _eh_range(n)]
    for ra, rb in zip(ranges_a, ranges_b):
        if len(ra.args) == 1 and len(rb.args) == 2 and ast.dump(ra.args[0]) == ast.dump(rb.args[1]):
            if isinstance(rb.args[0], ast.Constant) and rb.args[0].value == 1:
                templates.append({"kind": "range_start_one"})
        if len(ra.args) == len(rb.args):
            a_end = ast.unparse(ra.args[-1])
            b_end = ast.unparse(rb.args[-1])
            if b_end == f"{a_end} + 1" or b_end == f"({a_end}) + 1":
                templates.append({"kind": "range_end_off", "delta": 1})
            elif b_end == f"{a_end} - 1" or b_end == f"({a_end}) - 1":
                templates.append({"kind": "range_end_off", "delta": -1})
            elif b_end == f"{a_end} // 2" or b_end == f"({a_end}) // 2":
                templates.append({"kind": "range_div2"})

    # 2. Licoes em Subscripts (ex: is_palindrome `text[len(text) - i - 1]`)
    subs_a = [ast.unparse(n.slice) for n in ast.walk(fa) if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice)]
    subs_b = [ast.unparse(n.slice) for n in ast.walk(fb) if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice)]
    for sa in subs_a:
        if f"{sa} - 1" in subs_b:
            templates.append({"kind": "subscript_off", "delta": -1})
        if f"{sa} + 1" in subs_b:
            templates.append({"kind": "subscript_off", "delta": 1})

    # 3. Licoes em Call args fatiados por variavel NUM (ex: make_palindrome `string[beginning_of_suffix:]`)
    calls_a = [n for n in ast.walk(fa) if isinstance(n, ast.Call)]
    calls_b = [n for n in ast.walk(fb) if isinstance(n, ast.Call)]
    for ca, cb in zip(calls_a, calls_b):
        if len(ca.args) == len(cb.args):
            for xa, xb in zip(ca.args, cb.args):
                if isinstance(xa, ast.Name) and isinstance(xb, ast.Subscript) and isinstance(xb.value, ast.Name) and xb.value.id == xa.id:
                    if isinstance(xb.slice, ast.Slice):
                        if xb.slice.lower is not None and xb.slice.upper is None:
                            templates.append({"kind": "call_arg_slice_var", "side": "lower"})
                        elif xb.slice.upper is not None and xb.slice.lower is None:
                            templates.append({"kind": "call_arg_slice_var", "side": "upper"})

    # 4. Licoes em BinOp trocando operando por `len(seq)` (ex: mean_absolute_deviation `/ len(numbers)`)
    bins_a = [n for n in ast.walk(fa) if isinstance(n, ast.BinOp)]
    bins_b = [n for n in ast.walk(fb) if isinstance(n, ast.BinOp)]
    for ba, bb in zip(bins_a, bins_b):
        if type(ba.op) is type(bb.op):
            for side in ("left", "right"):
                va, vb = getattr(ba, side), getattr(bb, side)
                if not (isinstance(va, ast.Call) and isinstance(va.func, ast.Name) and va.func.id == "len"):
                    if isinstance(vb, ast.Call) and isinstance(vb.func, ast.Name) and vb.func.id == "len":
                        templates.append({"kind": "binop_len_replace", "op_cls": type(ba.op).__name__, "side": side})
        else:
            # Troca de operador binario (ex: largest_divisor Sub -> Mod)
            templates.append({"kind": "binop_swap", "from": type(ba.op).__name__, "to": type(bb.op).__name__})

    # 5. Troca de constantes ou metodos dentro da funcao (ex: 3->4, 0->1, .lower()->.swapcase())
    consts_a = Counter(n.value for n in ast.walk(fa) if isinstance(n, ast.Constant) and type(n.value) in (int, str, bool))
    consts_b = Counter(n.value for n in ast.walk(fb) if isinstance(n, ast.Constant) and type(n.value) in (int, str, bool))
    removidas = list((consts_a - consts_b).elements())
    adicionadas = list((consts_b - consts_a).elements())
    if len(removidas) == 1 and len(adicionadas) == 1 and type(removidas[0]) is type(adicionadas[0]):
        templates.append({"kind": "const_swap", "from": removidas[0], "to": adicionadas[0]})

    # 6. Return modificado (para casos onde return mudou completamente)
    rets_a = [n for n in ast.walk(fa) if isinstance(n, ast.Return) and n.value is not None]
    rets_b = [n for n in ast.walk(fb) if isinstance(n, ast.Return) and n.value is not None]
    if rets_b and (not rets_a or ast.unparse(rets_b[-1]) != ast.unparse(rets_a[-1])):
        abst = _abstrair_subarvore(rets_b[-1], tipos, vars_conhecidas)
        if abst:
            tpl_src, slots = abst
            templates.append({"kind": "replace_last_return", "tpl_src": tpl_src, "slots": slots})

    # 7. Slices e builtins envolventes
    for n in ast.walk(fb):
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice):
            sl_txt = ast.unparse(n.slice)
            if sl_txt in (":-1", "::-1", "1:") and sl_txt not in buggy_code:
                templates.append({"kind": "slice_ret", "slice_txt": sl_txt})

    calls_set_a = {n.func.id for n in ast.walk(fa) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    calls_set_b = {n.func.id for n in ast.walk(fb) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    for fn_nova in (calls_set_b - calls_set_a):
        if fn_nova in ("set", "sorted", "abs", "list", "sum", "len"):
            templates.append({"kind": "wrap_builtin_ret", "func": fn_nova})

    # Deduplica preservando ordem
    unicos, vistos = [], set()
    for t in templates:
        k = json.dumps(t, sort_keys=True)
        if k not in vistos:
            vistos.add(k)
            unicos.append(t)
    return unicos


def aplicar_template_zero_llm(codigo: str, entry: str, tpl: dict) -> list[str]:
    """Aplica qualquer template destilado na AST de um caso inedito (100% Zero-LLM)."""
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return []

    func = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    if func is None:
        return []

    tipos = inferir_tipos_funcao(func)
    candidatos: list[str] = []
    kind = tpl.get("kind")

    def _emit(t_mut):
        ast.fix_missing_locations(t_mut)
        try:
            c = ast.unparse(t_mut)
            compile(c, "<tpl>", "exec")
            if c.strip() != codigo.strip():
                candidatos.append(c)
        except Exception:
            pass

    if kind == "range_start_one":
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and len(n.args) == 1:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args = [ast.Constant(value=1), al.args[0]]
                _emit(t2)

    elif kind == "range_end_off":
        delta = tpl["delta"]
        op_cls = ast.Add if delta > 0 else ast.Sub
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and n.args:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args[-1] = ast.BinOp(left=al.args[-1], op=op_cls(), right=ast.Constant(value=abs(delta)))
                _emit(t2)

    elif kind == "range_div2":
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and n.args:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args[-1] = ast.BinOp(left=al.args[-1], op=ast.FloorDiv(), right=ast.Constant(value=2))
                _emit(t2)

    elif kind == "subscript_off":
        op_cls = ast.Add if tpl["delta"] > 0 else ast.Sub
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice):
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.slice = ast.BinOp(left=al.slice, op=op_cls(), right=ast.Constant(value=abs(tpl["delta"])))
                _emit(t2)

    elif kind == "call_arg_slice_var":
        num_vars = [v for v, tp in tipos.items() if tp == "NUM"]
        seq_str_vars = [v for v, tp in tipos.items() if tp in ("STR", "SEQ")]
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.Call):
                for ai, arg in enumerate(n.args):
                    if isinstance(arg, ast.Name) and (arg.id in seq_str_vars or tipos.get(arg.id) in ("STR", "SEQ", "ANY")):
                        for nv in num_vars:
                            if nv == arg.id:
                                continue
                            t2 = copy.deepcopy(tree)
                            al = list(ast.walk(t2))[idx]
                            sl = ast.Slice(lower=ast.Name(id=nv, ctx=ast.Load()), upper=None, step=None) if tpl["side"] == "lower" else ast.Slice(lower=None, upper=ast.Name(id=nv, ctx=ast.Load()), step=None)
                            al.args[ai] = ast.Subscript(value=ast.Name(id=arg.id, ctx=ast.Load()), slice=sl, ctx=ast.Load())
                            _emit(t2)

    elif kind == "binop_len_replace":
        seq_vars = [v for v, tp in tipos.items() if tp in ("SEQ", "STR")]
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.BinOp) and type(n.op).__name__ == tpl["op_cls"]:
                for sv in seq_vars:
                    t2 = copy.deepcopy(tree)
                    al = list(ast.walk(t2))[idx]
                    setattr(al, tpl["side"], ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[ast.Name(id=sv, ctx=ast.Load())], keywords=[]))
                    _emit(t2)

    elif kind == "binop_swap":
        to_cls = getattr(ast, tpl["to"], None)
        if to_cls:
            for idx, n in enumerate(ast.walk(tree)):
                if isinstance(n, ast.BinOp) and type(n.op).__name__ == tpl["from"]:
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].op = to_cls()
                    _emit(t2)

    elif kind == "const_swap":
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.Constant) and type(n.value) is type(tpl["from"]) and n.value == tpl["from"]:
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].value = tpl["to"]
                _emit(t2)

    elif kind == "wrap_builtin_ret":
        t2 = copy.deepcopy(tree)
        f2 = next(n for n in t2.body if isinstance(n, ast.FunctionDef) and n.name == entry)
        if f2.body and isinstance(f2.body[-1], ast.Return) and f2.body[-1].value is not None:
            f2.body[-1].value = ast.Call(func=ast.Name(id=tpl["func"], ctx=ast.Load()), args=[f2.body[-1].value], keywords=[])
            _emit(t2)

    elif kind == "slice_ret":
        t2 = copy.deepcopy(tree)
        f2 = next(n for n in t2.body if isinstance(n, ast.FunctionDef) and n.name == entry)
        if f2.body and isinstance(f2.body[-1], ast.Return) and f2.body[-1].value is not None:
            try:
                f2.body[-1].value = ast.parse(f"({ast.unparse(f2.body[-1].value)})[{tpl['slice_txt']}]").body[0].value
                _emit(t2)
            except Exception:
                pass

    elif kind == "replace_last_return":
        slots = tpl.get("slots", [])
        opcoes = []
        for _, tp in slots:
            comp = [v for v, vtp in tipos.items() if vtp == tp] or list(tipos.keys())
            if not comp:
                return []
            opcoes.append(comp[:3])
        for comb in list(itertools.product(*opcoes))[:10]:
            src_inst = tpl["tpl_src"]
            for (slot_name, _), var_real in zip(slots, comb):
                src_inst = re.sub(rf"\b{re.escape(slot_name)}\b", var_real, src_inst)
            try:
                stmt_novo = ast.parse(src_inst).body[0]
            except Exception:
                continue
            t2 = copy.deepcopy(tree)
            f2 = next(n for n in t2.body if isinstance(n, ast.FunctionDef) and n.name == entry)
            if isinstance(stmt_novo, ast.Return) and f2.body and isinstance(f2.body[-1], ast.Return):
                f2.body[-1] = stmt_novo
                _emit(t2)

    return candidatos


def carregar_cache_professora() -> dict[str, str]:
    cache = {}
    if RFT_TEACHER_JSONL.exists():
        for ln in RFT_TEACHER_JSONL.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
                tid = obj.get("task_id")
                ans = obj["messages"][-1]["content"]
                m = re.search(r"(?:python)?\s*([\s\S]*?)", ans)
                fence = "`" * 3
                m = re.search(rf"{fence}(?:python)?\s*([\s\S]*?){fence}", ans)
                if tid and m:
                    cache[tid] = m.group(1).strip()
            except Exception:
                pass
    return cache


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit-treino", type=int, default=0, help="Limite na Metade A (0 = todos ~37)")
    args = parser.parse_args()

    if not JSONL_CACHE.exists():
        print("[ERRO] Dataset _bench_humanevalfix/humanevalpack_python.jsonl nao encontrado.")
        return

    modelo = verificar_ollama()
    cache_prof = carregar_cache_professora()
    if not modelo and not cache_prof:
        print("[ERRO] Ollama offline e cache vazio.")
        return

    resolvidos_v4 = {p.stem.replace("_fixed", "") for p in PATCHES_V4_DIR.glob("*_fixed.py")} if PATCHES_V4_DIR.exists() else set()
    linhas = [json.loads(ln) for ln in JSONL_CACHE.read_text(encoding="utf-8").splitlines() if ln.strip()]

    casos_falhos = [(idx, f"hef_{idx:03d}", row) for idx, row in enumerate(linhas) if f"hef_{idx:03d}" not in resolvidos_v4]
    treino_a = [c for i, c in enumerate(casos_falhos) if i % 2 == 0]
    teste_b = [c for i, c in enumerate(casos_falhos) if i % 2 == 1]
    if args.limit_treino > 0:
        treino_a = treino_a[:args.limit_treino]

    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    if QRAG_CACHE_V2.exists():
        qrag.load_snapshot(str(QRAG_CACHE_V2))
    qrag.warmup()

    cirurgiao = MEABugSurgeon()
    catalogo_templates: dict[str, dict] = {}

    print("=" * 100)
    print(f"FASE 1 - TREINO PROFESSOR-ALUNO v2 ({len(treino_a)} casos | Professora: {modelo or 'CACHE'})")
    print("=" * 100, flush=True)

    llm_ok = 0
    itens_qrag = []
    fence = "`" * 3

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "hef_teacher"
        shutil.copytree(HEF_DIR, pasta_tmp)

        for seq, (idx, mod, row) in enumerate(treino_a, 1):
            entry = row["entry_point"]
            bt = row.get("bug_type", "unknown")
            tid_row = row["task_id"]
            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            passou_prof = False
            fixed_prof = ""
            usou_cache = False

            if tid_row in cache_prof:
                prog_path.write_text(cache_prof[tid_row], encoding="utf-8")
                if rodar_pytest(pasta_tmp, test_rel)[0]:
                    passou_prof = True
                    fixed_prof = cache_prof[tid_row]
                    usou_cache = True
                prog_path.write_text(orig_code, encoding="utf-8")

            if not passou_prof and modelo:
                _, erro_atual = rodar_pytest(pasta_tmp, test_rel)
                cod_ant = None
                for rnd in range(1, 3):
                    cand = consultar_professora_llm(modelo, entry, orig_code, erro_atual, rnd, cod_ant)
                    if not cand:
                        break
                    cand_curado, _, sint_ok, msg_sint = cirurgiao.curar_codigo_iterativo(cand, syntax_only=True)
                    if not sint_ok:
                        cod_ant = cand
                        erro_atual = f"SyntaxError: {msg_sint}"
                        continue
                    try:
                        t_c = ast.parse(cand_curado)
                        if not any(isinstance(n, ast.FunctionDef) and n.name == entry for n in ast.walk(t_c)):
                            cod_ant = cand_curado
                            erro_atual = f"Function {entry} removed."
                            continue
                    except SyntaxError as e:
                        erro_atual = str(e)
                        continue
                    prog_path.write_text(cand_curado, encoding="utf-8")
                    ok, saida_pos = rodar_pytest(pasta_tmp, test_rel)
                    if ok:
                        passou_prof = True
                        fixed_prof = cand_curado
                        break
                    cod_ant = cand_curado
                    erro_atual = saida_pos
                prog_path.write_text(orig_code, encoding="utf-8")

            if passou_prof:
                llm_ok += 1
                tpls = destilar_templates_de_par(entry, orig_code, fixed_prof)
                toks = extrair_tokens_ast(orig_code, bt)
                kinds_txt = ",".join(t["kind"] for t in tpls) if tpls else "nenhum"
                for tpl in tpls:
                    tid_tpl = f"tpl_{abs(hash(json.dumps(tpl, sort_keys=True))) % 10**8:08d}"
                    catalogo_templates[tid_tpl] = tpl
                    itens_qrag.append((f"distill_{mod}_{tid_tpl}", f"{toks} ||TPL={tid_tpl}||", "distilled_tpl"))

                if not usou_cache:
                    amostra = {
                        "task_id": tid_row,
                        "bug_type": bt,
                        "messages": [
                            {"role": "system", "content": "Fix the Python bug accurately."},
                            {"role": "user", "content": f"Fix `{entry}`:\n{fence}python\n{orig_code}\n{fence}"},
                            {"role": "assistant", "content": f"{fence}python\n{fixed_prof}\n{fence}"},
                        ],
                    }
                    with open(RFT_TEACHER_JSONL, "a", encoding="utf-8") as rf:
                        rf.write(json.dumps(amostra, ensure_ascii=False) + "\n")

                orig_tag = "CACHE" if usou_cache else "LLM  "
                print(f"[TREINO {seq:02d}/{len(treino_a)}] [{tid_row:<10} {entry:<22}] OK ({orig_tag}) +{len(tpls)} tpls [{kinds_txt}]", flush=True)
            else:
                print(f"[TREINO {seq:02d}/{len(treino_a)}] [{tid_row:<10} {entry:<22}] FALHA LLM | [{bt}]", flush=True)

        if itens_qrag:
            qrag.remember_batch(itens_qrag, auto_save=False)
            qrag.save_snapshot(str(QRAG_CACHE_V2))
        TEMPLATES_DISTILLED_PATH.write_text(json.dumps(catalogo_templates, indent=2, ensure_ascii=False), encoding="utf-8")

        # ======================================================================
        # FASE 2: PROVA CEGA 100% ZERO-LLM NA METADE B (COM AVALIADOR RAM)
        # ======================================================================
        print("\n" + "=" * 100)
        print(f"FASE 2 - PROVA CEGA 100% ZERO-LLM NA METADE B ({len(teste_b)} casos INEDITOS | {len(catalogo_templates)} templates aprendidos)")
        print("=" * 100, flush=True)

        zero_llm_aprendido = 0
        for seq, (idx, mod, row) in enumerate(teste_b, 1):
            limpar_modulos_hef()
            entry = row["entry_point"]
            bt = row.get("bug_type", "unknown")
            prog_path = pasta_tmp / "python_programs" / f"{mod}.py"
            test_rel = f"python_testcases/test_{mod}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            av = AvaliadorRAMSimples(pasta_tmp, prog_path, test_rel)

            toks_q = extrair_tokens_ast(orig_code, bt)
            hits = qrag.recall(toks_q, top_k=24)
            tids_ord = []
            for h in hits:
                m = re.search(r"\|\|TPL=([^|]+)\|\|", str(h.get("content", "")))
                if m and m.group(1) in catalogo_templates and m.group(1) not in tids_ord:
                    tids_ord.append(m.group(1))
            for tid_tpl in catalogo_templates:
                if tid_tpl not in tids_ord:
                    tids_ord.append(tid_tpl)

            resolveu_zero = False
            tpl_usado = ""
            for tid_tpl in tids_ord:
                tpl = catalogo_templates[tid_tpl]
                for cand in aplicar_template_zero_llm(orig_code, entry, tpl):
                    if av.ok:
                        if av.testar(cand):
                            prog_path.write_text(cand, encoding="utf-8")
                            if rodar_pytest(pasta_tmp, test_rel, timeout_s=4.0)[0]:
                                resolveu_zero = True
                                tpl_usado = f"{tid_tpl} ({tpl['kind']})"
                                break
                    else:
                        prog_path.write_text(cand, encoding="utf-8")
                        if rodar_pytest(pasta_tmp, test_rel, timeout_s=4.0)[0]:
                            resolveu_zero = True
                            tpl_usado = f"{tid_tpl} ({tpl['kind']})"
                            break
                if resolveu_zero:
                    break

            prog_path.write_text(orig_code, encoding="utf-8")
            if resolveu_zero:
                zero_llm_aprendido += 1
                print(f"[CEGO-B {seq:02d}/{len(teste_b)}] [{row['task_id']:<10} {entry:<22}] OK ZERO-LLM! | [{bt}] via {tpl_usado}", flush=True)
            else:
                print(f"[CEGO-B {seq:02d}/{len(teste_b)}] [{row['task_id']:<10} {entry:<22}] FALHA        | [{bt}]", flush=True)

    print("\n" + "=" * 100)
    print("PLACAR FINAL: TREINAMENTO PROFESSOR-ALUNO v2 (LLM -> MEA ZERO-LLM)")
    print("=" * 100)
    print(f"1. Treino Metade A (LLM Professora)      : {llm_ok}/{len(treino_a)} resolvidos | {len(catalogo_templates)} templates destilados")
    print(f"2. Prova Cega Metade B (100% Zero-LLM)   : {zero_llm_aprendido}/{len(teste_b)} casos INEDITOS resolvidos SEM LLM!")
    print(f"3. Catalogo executavel salvo em          : `{TEMPLATES_DISTILLED_PATH}`")
    print("=" * 100)


if __name__ == "__main__":
    main()
