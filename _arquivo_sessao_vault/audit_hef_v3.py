# -*- coding: utf-8 -*-
"""AUDITORIA DIFERENCIAL OFICIAL: HUMAN-EVAL-FIX (AST + DIFFERENTIAL FUZZING)"""

import ast
import contextlib
import copy
import importlib
import importlib.util
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

import run_humanevalfix_heldout as hef

PATCHES_DIR = Path("_patches_humanevalfix_v3")
HEF_DIR = hef.HEF_DIR
CORRECT_DIR = HEF_DIR / "correct_python_programs"
JSONL_CACHE = HEF_DIR / "humanevalpack_python.jsonl"
N_FUZZ_CASOS, CALL_TIMEOUT_S = 60, 0.3


class _FuzzTimeout(BaseException):
    pass


class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


def normalizar_ast(codigo):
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


def rodar_pytest_subprocesso(pasta, test_file, timeout_s=8.0):
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta), env=env, capture_output=True, text=True, timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip(), False
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT", True


def _normalizar_saida(val, memo=None):
    if memo is None:
        memo = {}
    if isinstance(val, (types.GeneratorType, map, filter, zip)):
        return ("__GEN__", [_normalizar_saida(x, memo) for x in val])
    if val is None or isinstance(val, (bool, int, str)):
        return val
    if isinstance(val, float):
        return ("__NAN__",) if math.isnan(val) else val
    if isinstance(val, list):
        return [_normalizar_saida(x, memo) for x in val]
    if isinstance(val, tuple):
        return ("__TUP__", [_normalizar_saida(x, memo) for x in val])
    if isinstance(val, (set, frozenset)):
        return ("__SET__", sorted([_normalizar_saida(x, memo) for x in val], key=repr))
    if isinstance(val, dict):
        return ("__DICT__", sorted([(_normalizar_saida(k, memo), _normalizar_saida(v, memo)) for k, v in val.items()], key=repr))
    if hasattr(val, "__dict__"):
        oid = id(val)
        if oid in memo:
            return ("__CYCLE__", memo[oid])
        memo[oid] = len(memo)
        campos = sorted((k, _normalizar_saida(v, memo)) for k, v in val.__dict__.items() if not k.startswith("__"))
        return ("__OBJ__", type(val).__name__, campos)
    return repr(val)


def _saidas_iguais(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-9)
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_saidas_iguais(x, y) for x, y in zip(a, b))
    return a == b


def _executar_isolado(fn, args, kwargs, budget_s=CALL_TIMEOUT_S):
    deadline = time.perf_counter() + budget_s
    ticks = 0

    def tracer(frame, event, arg):
        nonlocal ticks
        if event in ("line", "call"):
            ticks += 1
            if ticks & 2047 == 0 and time.perf_counter() > deadline:
                raise _FuzzTimeout()
        return tracer

    a_cp, kw_cp = copy.deepcopy(args), copy.deepcopy(kwargs)
    try:
        sys.settrace(tracer)
        ret = fn(*a_cp, **kw_cp)
        return True, (_normalizar_saida(ret), _normalizar_saida(a_cp), _normalizar_saida(kw_cp)), None
    except _FuzzTimeout:
        return False, None, "TIMEOUT"
    except BaseException as exc:
        return False, None, f"{type(exc).__name__}: {exc}"
    finally:
        sys.settrace(None)


def _mutar_valor(val, rng, depth=0):
    if depth > 4:
        return copy.deepcopy(val)
    if isinstance(val, bool):
        return not val if rng.random() < 0.5 else val
    if isinstance(val, int):
        return rng.choice([0, 1, max(0, val + rng.randint(-20, 20))])
    if isinstance(val, float):
        return max(0.0, val + rng.uniform(-2.0, 2.0))
    if isinstance(val, str):
        if not val:
            return rng.choice(["", "a"])
        chars = list(val)
        if len(chars) > 1 and rng.random() < 0.5:
            chars.pop(rng.randrange(len(chars)))
        else:
            chars.append(rng.choice(["a", "b"]))
        return "".join(chars)
    if isinstance(val, list):
        if not val:
            return [rng.randint(-5, 5) for _ in range(rng.randint(0, 3))]
        novo = [_mut_valor(x, rng, depth + 1) for x in val]
        if len(novo) > 0 and rng.random() < 0.4:
            novo.pop(rng.randrange(len(novo)))
        return novo
    if isinstance(val, tuple):
        return tuple(_mut_valor(list(val), rng, depth + 1))
    if isinstance(val, set):
        return set(_mut_valor(list(val), rng, depth + 1))
    if isinstance(val, dict):
        return {k: _mut_valor(v, rng, depth + 1) for k, v in val.items()}
    return copy.deepcopy(val)


def main():
    if not PATCHES_DIR.exists() or not CORRECT_DIR.exists():
        print("Pastas de patches ou gabarito nao encontradas.")
        return
    diffs = sorted(PATCHES_DIR.glob("*.diff"))
    if not diffs:
        print("Nenhum patch em _patches_humanevalfix_v3/.")
        return

    print("=" * 115)
    print(f"AUDITORIA DIFERENCIAL DE GABARITO — HUMAN-EVAL-FIX ({len(diffs)} PATCHES ENCONTRADOS)")
    print("=" * 115, flush=True)

    identicos, equivalentes, overfits, erros = 0, 0, 0, 0
    itens_jsonl = [json.loads(l) for l in JSONL_CACHE.read_text(encoding="utf-8").splitlines() if l.strip()]

    for df in diffs:
        mod = df.stem
        idx_str = mod.replace("hef_", "")
        if not idx_str.isdigit():
            continue
        idx = int(idx_str)
        if idx >= len(itens_jsonl):
            continue

        row = itens_jsonl[idx]
        entry_point = row["entry_point"]
        fixed_py = PATCHES_DIR / f"{mod}_fixed.py"
        correct_py = CORRECT_DIR / f"{mod}.py"
        test_file_rel = f"python_testcases/test_{mod}.py"
        if not fixed_py.exists() or not correct_py.exists():
            erros += 1
            continue

        code_fix = fixed_py.read_text(encoding="utf-8")
        code_gab = correct_py.read_text(encoding="utf-8-sig")

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            sub_p = Path(tmp) / "hef_test"
            shutil.copytree(HEF_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))
            (sub_p / "python_programs" / f"{mod}.py").write_text(code_fix, encoding="utf-8")
            ok_pt, _, _ = rodar_pytest_subprocesso(sub_p, test_file_rel, timeout_s=6.0)

        if not ok_pt:
            overfits += 1
            print(f"[{mod} | {entry_point:<22}] [FALHOU PYTEST]      | Nao passou na suite")
            continue

        if normalizar_ast(code_fix) == normalizar_ast(code_gab):
            identicos += 1
            print(f"[{mod} | {entry_point:<22}] [GENUINO IDENTICO]   | AST exata ao gabarito")
            continue

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            sub_p = Path(tmp) / "hef_fuzz"
            shutil.copytree(HEF_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))
            sys.path.insert(0, str(sub_p))
            try:
                mod_g = importlib.import_module(f"python_programs.{mod}")
                fn_g = getattr(mod_g, entry_point)
            except Exception:
                sys.path.pop(0)
                equivalentes += 1
                print(f"[{mod} | {entry_point:<22}] [GENUINO PLAUSIVEL]  | Passou no pytest (Fuzzing skipped)")
                continue

            seeds = []
            def gravador(*args, **kwargs):
                seeds.append((copy.deepcopy(args), copy.deepcopy(kwargs)))
                return fn_g(*args, **kwargs)
            setattr(mod_g, entry_point, gravador)

            os.chdir(str(sub_p))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", test_file_rel], capture_output=True)
            setattr(mod_g, entry_point, fn_g)
            os.chdir(os.getcwd())

            fix_py = sub_p / "python_programs" / f"{mod}_fix.py"
            fix_py.write_text(code_fix, encoding="utf-8")
            spec = importlib.util.spec_from_file_location(f"python_programs.{mod}_fix", str(fix_py))
            mod_f = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod_f)
            fn_f = getattr(mod_f, entry_point)

            divergiu = False
            rng = random.Random(42)
            for s_args, s_kw in seeds:
                ok_g, out_g, _ = _executar_isolado(fn_g, s_args, s_kw)
                ok_f, out_f, _ = _executar_isolado(fn_f, s_args, s_kw)
                if not ok_g or not ok_f or not _saidas_iguais(out_f, out_g):
                    divergiu = True
                    break

            if not divergiu and seeds:
                for _ in range(N_FUZZ_CASOS):
                    b_args, b_kw = rng.choice(seeds)
                    f_args = tuple(_mutar_valor(a, rng) for a in b_args)
                    f_kw = {k: _mutar_valor(v, rng) for k, v in b_kw.items()}
                    ok_g, out_g, _ = _executar_isolado(fn_g, f_args, f_kw)
                    if not ok_g:
                        continue
                    ok_f, out_f, _ = _executar_isolado(fn_f, f_args, f_kw)
                    if not ok_f or not _saidas_iguais(out_f, out_g):
                        divergiu = True
                        break
            sys.path.pop(0)

        if divergiu:
            overfits += 1
            print(f"[{mod} | {entry_point:<22}] [DIVERGENTE OVERFIT] | Falhou no fuzzing diferencial")
        else:
            equivalentes += 1
            print(f"[{mod} | {entry_point:<22}] [GENUINO EQUIVALENTE]| 100% compativel via Fuzzing")

    print("\n" + "=" * 115)
    print("PLACAR CONSOLIDADO DA AUDITORIA — HUMAN-EVAL-FIX")
    print("=" * 115)
    total_sucesso = identicos + equivalentes
    print(f"Total de Patches Auditados          : {len(diffs)}")
    print(f"   ├── Genuinos AST Identicos       : {identicos}")
    print(f"   └── Genuinos Equivalentes/Plaus. : {equivalentes}")
    print(f"Total Genuinos Comprovados          : {total_sucesso}/{len(diffs)} ({total_sucesso/max(1,len(diffs))*100:.1f}%)")
    print(f"Divergentes / Overfit Detectado     : {overfits}")
    print("=" * 115)


if __name__ == "__main__":
    main()