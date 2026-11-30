# -*- coding: utf-8 -*-
"""
AUDITORIA PURA DOS PATCHES SALVOS EM `_patches_humanevalfix_v3`
1. Valida Pytest oficial
2. Compara AST (sem docstrings)
3. Roda Differential Fuzzing real (in-process seeds + 60 mutacoes) contra o gabarito
"""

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
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PATCHES_DIR = BASE_DIR / "_patches_humanevalfix_v3"
HEF_ABS_DIR = BASE_DIR / "_bench_humanevalfix"
CORRECT_DIR = HEF_ABS_DIR / "correct_python_programs"
JSONL_PATH = HEF_ABS_DIR / "humanevalpack_python.jsonl"

N_FUZZ_CASOS = 60
CALL_TIMEOUT_S = 0.25


class _FuzzTimeout(BaseException):
    pass


class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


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


def rodar_pytest_subprocesso(pasta: Path, test_file: str, timeout_s: float = 8.0) -> bool:
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta), env=env, capture_output=True, text=True, timeout=timeout_s,
        )
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        return False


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
        if 0 <= val <= 15:
            return rng.choice([0, 1, max(0, val + rng.randint(-3, 3))])
        return rng.choice([0, 1, -val, val + rng.randint(-20, 20)])
    if isinstance(val, float):
        return round(val + rng.uniform(-3.0, 3.0), 3)
    if isinstance(val, str):
        if not val:
            return rng.choice(["", "a", "()"])
        chars = list(val)
        op = rng.choice(["del", "ins", "swap", "empty", "keep"])
        if op == "empty":
            return ""
        if op == "del" and len(chars) > 1:
            chars.pop(rng.randrange(len(chars)))
        elif op == "ins" and len(chars) < 10:
            chars.insert(rng.randrange(len(chars) + 1), rng.choice(list(val) + ["a", " ", "(", ")"]))
        elif op == "swap" and len(chars) >= 2:
            i, j = rng.sample(range(len(chars)), 2)
            chars[i], chars[j] = chars[j], chars[i]
        return "".join(chars)
    if isinstance(val, list):
        if not val:
            return [] if rng.random() < 0.3 else [rng.randint(-5, 10) for _ in range(rng.randint(1, 4))]
        estava_ord = len(val) >= 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in val) and (val == sorted(val))
        novo = [_mutar_valor(x, rng, depth + 1) for x in val]
        op = rng.choice(["drop", "dup", "shuffle", "empty", "keep"])
        if op == "empty":
            return []
        if op == "drop" and len(novo) > 1:
            novo.pop(rng.randrange(len(novo)))
        elif op == "dup" and len(novo) < 10:
            novo.append(copy.deepcopy(rng.choice(novo)))
        elif op == "shuffle" and len(novo) >= 2 and not estava_ord:
            rng.shuffle(novo)
        if estava_ord and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in novo):
            novo.sort()
        return novo
    if isinstance(val, tuple):
        return tuple(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, set):
        return set(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, dict):
        return {k: _mutar_valor(v, rng, depth + 1) for k, v in val.items()}
    return copy.deepcopy(val)


def _limpar_modulos_tag(tag: str) -> None:
    for mod_k, mod_v in list(sys.modules.items()):
        mf = str(getattr(mod_v, "__file__", "") or "")
        if tag in mf or mod_k.startswith(("python_programs", "python_testcases", "test_")) or mod_k in ("conftest",):
            sys.modules.pop(mod_k, None)
    sys.path[:] = [p for p in sys.path if tag not in p]
    importlib.invalidate_caches()


def auditar_fuzz(mod: str, entry_point: str, fixed_code: str, correct_code: str, test_file_rel: str) -> tuple[str, str]:
    import pytest

    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    cwd_orig = os.getcwd()

    with tempfile.TemporaryDirectory(prefix="hef_fuzz_", ignore_cleanup_errors=True) as tmp:
        sub_p = Path(tmp) / "hef_fuzz"
        shutil.copytree(HEF_ABS_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))

        prog_py = sub_p / "python_programs" / f"{mod}.py"
        prog_py.write_text(correct_code, encoding="utf-8")
        target_real = os.path.normcase(os.path.realpath(str(prog_py)))

        fix_py = sub_p / "python_programs" / f"{mod}_fix_audit.py"
        fix_py.write_text(fixed_code, encoding="utf-8")

        _limpar_modulos_tag("hef_fuzz")
        sub_str = str(sub_p.resolve())
        sys.path.insert(0, sub_str)

        seeds = []
        try:
            os.chdir(sub_str)
            coletor = _ColetorPytest()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", test_file_rel], plugins=[coletor])

            target_mods = [
                m for m in list(sys.modules.values())
                if getattr(m, "__file__", None) and os.path.normcase(os.path.realpath(m.__file__)) == target_real
            ]
            if not target_mods:
                target_mods.append(importlib.import_module(f"python_programs.{mod}"))

            fn_g = getattr(target_mods[0], entry_point, None)
            if not callable(fn_g):
                return "ERRO_AUDITORIA", "entry_point ausente no gabarito"

            gab_code_obj = fn_g.__code__

            def gravador(*args, **kwargs):
                try:
                    c_code = sys._getframe(1).f_code
                except ValueError:
                    c_code = None
                if c_code is not gab_code_obj:
                    seeds.append((copy.deepcopy(args), copy.deepcopy(kwargs)))
                return fn_g(*args, **kwargs)

            for m in list(sys.modules.values()):
                mf = str(getattr(m, "__file__", "") or "")
                if "hef_fuzz" in mf or m in target_mods:
                    for k, v in list(m.__dict__.items()):
                        if v is fn_g:
                            m.__dict__[k] = gravador

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["-q", "-p", "no:cacheprovider", test_file_rel])

            for m in list(sys.modules.values()):
                mf = str(getattr(m, "__file__", "") or "")
                if "hef_fuzz" in mf or m in target_mods:
                    for k, v in list(m.__dict__.items()):
                        if v is gravador:
                            m.__dict__[k] = fn_g

            if not seeds:
                return "SEM_SEEDS", "0 seeds capturados"

            spec = importlib.util.spec_from_file_location(f"python_programs.{mod}_fix_audit", str(fix_py))
            mod_f = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod_f)
            fn_f = getattr(mod_f, entry_point, None)
            if not callable(fn_f):
                return "ERRO_AUDITORIA", "entry_point ausente no patch"

            for s_idx, (s_args, s_kw) in enumerate(seeds):
                ok_g, out_g, _ = _executar_isolado(fn_g, s_args, s_kw, budget_s=0.8)
                ok_f, out_f, err_f = _executar_isolado(fn_f, s_args, s_kw, budget_s=0.8)
                if not ok_g:
                    continue
                if not ok_f:
                    return "DIVERGENTE_OVERFIT", f"Seed #{s_idx}: {err_f}"
                if not _saidas_iguais(out_f, out_g):
                    return "DIVERGENTE_OVERFIT", f"Seed #{s_idx}: {out_f[0]!r} vs {out_g[0]!r}"

            rng = random.Random(42)
            fuzz_ok = 0
            gab_timeouts = 0
            for _ in range(N_FUZZ_CASOS):
                b_args, b_kw = rng.choice(seeds)
                f_args = tuple(_mutar_valor(a, rng) for a in b_args)
                f_kw = {k: _mutar_valor(v, rng) for k, v in b_kw.items()}
                ok_g, out_g, err_g = _executar_isolado(fn_g, f_args, f_kw)
                if not ok_g:
                    if err_g == "TIMEOUT":
                        gab_timeouts += 1
                        if gab_timeouts >= 10:
                            break
                    continue
                fuzz_ok += 1
                ok_f, out_f, err_f = _executar_isolado(fn_f, f_args, f_kw)
                if not ok_f:
                    return "DIVERGENTE_OVERFIT", f"Fuzz {f_args!r}: {err_f}"
                if not _saidas_iguais(out_f, out_g):
                    return "DIVERGENTE_OVERFIT", f"Fuzz {f_args!r}: patch={out_f[0]!r} vs gab={out_g[0]!r}"

            return "GENUINO_EQUIVALENTE", f"{len(seeds)} seeds + {fuzz_ok} fuzz OK"
        finally:
            os.chdir(cwd_orig)
            _limpar_modulos_tag("hef_fuzz")


def main():
    fixed_files = sorted(PATCHES_DIR.glob("hef_*_fixed.py"))
    if not fixed_files:
        print("Nenhum `hef_*_fixed.py` encontrado em `_patches_humanevalfix_v3`.")
        return

    itens = [json.loads(l) for l in JSONL_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    total_bench = len(itens)

    print("=" * 120)
    print(f"AUDITORIA REAL DOS PATCHES SALVOS ({len(fixed_files)} PATCHES em {PATCHES_DIR.name} / {total_bench} CASOS)")
    print("=" * 120, flush=True)

    identicos = equivalentes = overfits = falhou_pt = sem_seeds = 0
    por_tipo = defaultdict(lambda: {"total": 0, "gen": 0, "ident": 0, "over": 0})
    for r in itens:
        por_tipo[r.get("bug_type", "unknown")]["total"] += 1

    for fpath in fixed_files:
        mod = fpath.stem.replace("_fixed", "")
        idx = int(mod.replace("hef_", ""))
        row = itens[idx]
        entry_pt = row["entry_point"]
        bt = row.get("bug_type", "unknown")
        test_rel = f"python_testcases/test_{mod}.py"

        code_fix = fpath.read_text(encoding="utf-8")
        code_gab = (CORRECT_DIR / f"{mod}.py").read_text(encoding="utf-8-sig")

        with tempfile.TemporaryDirectory(prefix="hef_pt_", ignore_cleanup_errors=True) as tmp:
            sub_p = Path(tmp) / "hef_pt"
            shutil.copytree(HEF_ABS_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))
            (sub_p / "python_programs" / f"{mod}.py").write_text(code_fix, encoding="utf-8")
            ok_pt = rodar_pytest_subprocesso(sub_p, test_rel, timeout_s=8.0)

        if not ok_pt:
            falhou_pt += 1
            print(f"[{mod} | {entry_pt:<24}] [FALHOU PYTEST     ] | [{bt}]", flush=True)
            continue

        if normalizar_ast_limpa(code_fix) == normalizar_ast_limpa(code_gab):
            identicos += 1
            por_tipo[bt]["gen"] += 1
            por_tipo[bt]["ident"] += 1
            print(f"[{mod} | {entry_pt:<24}] [GENUINO IDENTICO  ] | [{bt:<15}] AST exata ao gabarito", flush=True)
            continue

        status, detalhe = auditar_fuzz(mod, entry_pt, code_fix, code_gab, test_rel)
        if status == "GENUINO_EQUIVALENTE":
            equivalentes += 1
            por_tipo[bt]["gen"] += 1
            print(f"[{mod} | {entry_pt:<24}] [GENUINO EQUIVALENT] | [{bt:<15}] {detalhe}", flush=True)
        elif status == "DIVERGENTE_OVERFIT":
            overfits += 1
            por_tipo[bt]["over"] += 1
            print(f"[{mod} | {entry_pt:<24}] [DIVERGENTE OVERFIT] | [{bt:<15}] {detalhe}", flush=True)
        else:
            sem_seeds += 1
            print(f"[{mod} | {entry_pt:<24}] [{status:<18}] | [{bt:<15}] {detalhe}", flush=True)

    tot_gen = identicos + equivalentes
    tot_plaus = tot_gen + overfits + sem_seeds
    print("\n" + "=" * 120)
    print("PLACAR FINAL AUDITADO — HUMAN-EVAL-FIX (SOMENTE PATCHES SALVOS EM `_patches_humanevalfix_v3`)")
    print("=" * 120)
    print(f"Patches Analisados            : {len(fixed_files)}/{total_bench}")
    print(f"Plausiveis (Pytest Oficial)   : {tot_plaus}/{total_bench} ({tot_plaus/total_bench*100:.1f}%)")
    print(f"Genuinos Comprovados          : {tot_gen}/{total_bench} ({tot_gen/total_bench*100:.1f}%)  [AST Identica: {identicos} | Fuzzing Real: {equivalentes}]")
    print(f"Divergentes / Overfit         : {overfits} ({overfits/max(1,tot_plaus)*100:.1f}% dos plausiveis)")
    print(f"Falhou Pytest / Sem Seeds     : {falhou_pt} / {sem_seeds}")
    print("\nGenuinos por Categoria:")
    for bt, st in sorted(por_tipo.items()):
        t = max(1, st["total"])
        print(f"  - {bt:<18}: {st['gen']:2d}/{st['total']:2d} ({st['gen']/t*100:5.1f}%) | AST Identica: {st['ident']:2d} | Overfit: {st['over']:2d}")
    print("=" * 120)


if __name__ == "__main__":
    main()