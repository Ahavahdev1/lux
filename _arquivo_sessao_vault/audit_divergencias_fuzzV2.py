# -*- coding: utf-8 -*-
"""
AUDITORIA DIFERENCIAL OFICIAL: PATCHES vs. GABARITO (AST + DIFFERENTIAL FUZZING)
1. Confirma aprovação na suíte oficial do pytest.
2. Verifica identidade estrutural na AST (removendo docstrings de topo e rodapé).
3. Para ASTs diferentes, executa Differential Fuzzing comparando saída e estado
   contra `correct_python_programs/` em seeds reais + 100 entradas mutadas.
"""

import ast
import copy
import importlib
import importlib.util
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

PATCHES_DIR = Path("_patches_gerados")
CORRECT_DIR = Path("_bench_quixbugs/correct_python_programs")
QUIX_DIR = Path("_bench_quixbugs")

N_FUZZ_CASOS = 100
CALL_TIMEOUT_S = 0.25


class _FuzzTimeout(BaseException):
    pass

class _ColetorPytest:
    def __init__(self):
        self.items = []
    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


def limpar_memoria_isolada() -> None:
    for mod_k, mod_v in list(sys.modules.items()):
        mf = str(getattr(mod_v, "__file__", "") or "")
        if (
            "quix_audit" in mf
            or mod_k.startswith(("python_programs", "python_testcases", "test_"))
            or mod_k in ("node", "conftest", "load_testdata")
        ):
            sys.modules.pop(mod_k, None)
    sys.path[:] = [p for p in sys.path if "quix_audit" not in p]
    importlib.invalidate_caches()


def normalizar_ast(codigo: str) -> str:
    """Remove todas as docstrings/strings soltas (topo e rodapé) e normaliza a AST."""
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return codigo.strip()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            node.body = [
                st
                for st in node.body
                if not (
                    isinstance(st, ast.Expr)
                    and isinstance(st.value, ast.Constant)
                    and isinstance(st.value.value, str)
                )
            ]
    return ast.unparse(tree).strip()


def rodar_pytest_subprocesso(pasta: Path, test_file: str, timeout_s: float = 8.0) -> tuple[bool, str, bool]:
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
        return False, "TIMEOUT", True


def _normalizar_saida(val, memo: dict[int, int] | None = None):
    """Serializa saídas (inclusive geradores e grafos Node com ciclos) para comparação."""
    if memo is None:
        memo = {}
    if isinstance(val, (types.GeneratorType, map, filter, zip)):
        return ("__GEN__", [_normalizar_saida(x, memo) for x in val])
    if val is None or isinstance(val, (bool, int, str)):
        return val
    if isinstance(val, float):
        if math.isnan(val):
            return ("__NAN__",)
        return val
    if isinstance(val, list):
        return [_normalizar_saida(x, memo) for x in val]
    if isinstance(val, tuple):
        return ("__TUP__", [_normalizar_saida(x, memo) for x in val])
    if isinstance(val, (set, frozenset)):
        itens = [_normalizar_saida(x, memo) for x in val]
        return ("__SET__", sorted(itens, key=repr))
    if isinstance(val, dict):
        pares = [(_normalizar_saida(k, memo), _normalizar_saida(v, memo)) for k, v in val.items()]
        return ("__DICT__", sorted(pares, key=repr))
    if hasattr(val, "__dict__"):
        oid = id(val)
        if oid in memo:
            return ("__CYCLE__", memo[oid])
        memo[oid] = len(memo)
        campos = sorted(
            (k, _normalizar_saida(v, memo))
            for k, v in val.__dict__.items()
            if not k.startswith("__")
        )
        return ("__OBJ__", type(val).__name__, campos)
    return repr(val)


def _saidas_iguais(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-9)
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_saidas_iguais(x, y) for x, y in zip(a, b))
    return a == b


def _executar_isolado(fn, args, kwargs, budget_s: float = CALL_TIMEOUT_S):
    deadline = time.perf_counter() + budget_s
    ticks = 0

    def tracer(frame, event, arg):
        nonlocal ticks
        if event in ("line", "call"):
            ticks += 1
            if ticks & 2047 == 0 and time.perf_counter() > deadline:
                raise _FuzzTimeout()
        return tracer

    a_cp = copy.deepcopy(args)
    kw_cp = copy.deepcopy(kwargs)
    try:
        sys.settrace(tracer)
        ret = fn(*a_cp, **kw_cp)
        ret_n = _normalizar_saida(ret)
        args_n = _normalizar_saida(a_cp)
        kw_n = _normalizar_saida(kw_cp)
        return True, (ret_n, args_n, kw_n), None
    except _FuzzTimeout:
        return False, None, "TIMEOUT"
    except BaseException as exc:
        return False, None, f"{type(exc).__name__}: {exc}"
    finally:
        sys.settrace(None)


def _mutar_grafo_node(raiz, rng: random.Random):
    visitados = {}
    fila = [raiz]
    while fila:
        cur = fila.pop(0)
        if id(cur) in visitados or not hasattr(cur, "__dict__"):
            continue
        visitados[id(cur)] = cur
        for attr, aval in list(cur.__dict__.items()):
            if attr == "value" and isinstance(aval, int) and not isinstance(aval, bool):
                if rng.random() < 0.4:
                    cur.value = aval + rng.randint(-3, 3)
            elif hasattr(aval, "__dict__"):
                fila.append(aval)
            elif isinstance(aval, list):
                for item in aval:
                    if hasattr(item, "__dict__"):
                        fila.append(item)
                    elif isinstance(item, tuple) and len(item) == 2 and hasattr(item[0], "__dict__"):
                        fila.append(item[0])
    return raiz


def _mutar_valor(val, rng: random.Random, depth: int = 0):
    if depth > 4:
        return copy.deepcopy(val)
    if isinstance(val, bool):
        return not val if rng.random() < 0.5 else val
    if isinstance(val, int):
        if 0 <= val <= 15:
            return rng.choice([0, 1, max(0, val + rng.randint(-3, 3))])
        return rng.choice([0, 1, max(0, val + rng.randint(-50, 50)), val + rng.randint(-5, 5)])
    if isinstance(val, float):
        if val >= 0:
            return max(0.0, val + rng.uniform(-2.0, 2.0))
        return val + rng.uniform(-2.0, 2.0)
    if isinstance(val, str):
        if len(val) == 0:
            return rng.choice(["", "a", "()"])
        chars = list(val)
        op = rng.choice(["del", "ins", "swap", "empty", "keep"])
        if op == "empty":
            return ""
        if op == "del" and len(chars) > 1:
            chars.pop(rng.randrange(len(chars)))
        elif op == "ins" and len(chars) < 9:
            chars.insert(rng.randrange(len(chars) + 1), rng.choice(list(val) + ["a", "b", "(", ")"]))
        elif op == "swap" and len(chars) >= 2:
            i, j = rng.sample(range(len(chars)), 2)
            chars[i], chars[j] = chars[j], chars[i]
        return "".join(chars)
    if isinstance(val, list):
        if not val:
            return [] if rng.random() < 0.3 else [rng.randint(-5, 10) for _ in range(rng.randint(1, 4))]
        estava_ordenado = False
        if len(val) >= 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in val):
            estava_ordenado = (val == sorted(val))
        novo = [_mutar_valor(x, rng, depth + 1) for x in val]
        op = rng.choice(["drop", "dup", "shuffle", "empty", "keep"])
        if op == "empty":
            return []
        if op == "drop" and len(novo) > 1:
            novo.pop(rng.randrange(len(novo)))
        elif op == "dup" and len(novo) < 12:
            novo.append(copy.deepcopy(rng.choice(novo)))
        elif op == "shuffle" and len(novo) >= 2 and not estava_ordenado:
            rng.shuffle(novo)
        if estava_ordenado and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in novo):
            novo.sort()
        return novo
    if isinstance(val, tuple):
        return tuple(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, set):
        return set(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, dict):
        novo = copy.deepcopy(val)
        for k in list(novo.keys()):
            if rng.random() < 0.4:
                novo[k] = _mutar_valor(novo[k], rng, depth + 1)
        return novo
    if hasattr(val, "__dict__"):
        return _mutar_grafo_node(copy.deepcopy(val), rng)
    return copy.deepcopy(val)


def coletar_seeds_e_comparar(prog: str, code_fix: str, code_gab: str, rng: random.Random) -> tuple[str, str]:
    """
    Executa a suíte oficial no gabarito para capturar seeds reais de entrada
    e compara `code_fix` vs `code_gab` nos seeds e em N_FUZZ_CASOS mutações.
    """
    import contextlib
    import io
    import pytest

    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    test_file_rel = f"python_testcases/test_{prog}.py"

    with tempfile.TemporaryDirectory(prefix="quix_audit_") as tmp:
        sub_p = Path(tmp) / "quix_audit"
        shutil.copytree(QUIX_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))

        prog_py = sub_p / "python_programs" / f"{prog}.py"
        prog_py.write_text(code_gab, encoding="utf-8")
        target_real = os.path.normcase(os.path.realpath(str(prog_py)))

        fix_py = sub_p / "python_programs" / f"{prog}_fix_audit.py"
        fix_py.write_text(code_fix, encoding="utf-8")

        limpar_memoria_isolada()
        cwd_antigo = os.getcwd()
        sub_str = str(sub_p.resolve())
        progs_str = str((sub_p / "python_programs").resolve())
        for p in (progs_str, sub_str):
            if p not in sys.path:
                sys.path.insert(0, p)

        seeds: list[tuple[tuple, dict]] = []
        try:
            os.chdir(sub_str)

            coletor = _ColetorPytest()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", test_file_rel], plugins=[coletor])

            target_mods = []
            for mod in list(sys.modules.values()):
                mf = getattr(mod, "__file__", None)
                if mf and os.path.normcase(os.path.realpath(mf)) == target_real:
                    target_mods.append(mod)
            if not target_mods:
                target_mods.append(importlib.import_module(f"python_programs.{prog}"))

            fn_gab = getattr(target_mods[0], prog, None)
            if not callable(fn_gab):
                return "ERRO_AUDITORIA", f"Funcao `{prog}` nao encontrada no gabarito"

            gab_code = fn_gab.__code__

            def gravador(*args, **kwargs):
                try:
                    caller_code = sys._getframe(1).f_code
                except ValueError:
                    caller_code = None
                if caller_code is not gab_code:
                    seeds.append((copy.deepcopy(args), copy.deepcopy(kwargs)))
                return fn_gab(*args, **kwargs)

            for m in list(sys.modules.values()):
                mf = str(getattr(m, "__file__", "") or "")
                if "quix_audit" in mf or m in target_mods:
                    for k, v in list(m.__dict__.items()):
                        if v is fn_gab:
                            m.__dict__[k] = gravador

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["-q", "-p", "no:cacheprovider", test_file_rel])

            for m in list(sys.modules.values()):
                mf = str(getattr(m, "__file__", "") or "")
                if "quix_audit" in mf or m in target_mods:
                    for k, v in list(m.__dict__.items()):
                        if v is gravador:
                            m.__dict__[k] = fn_gab

            if not seeds:
                return "SEM_SEEDS", "Nenhum seed capturado durante execucao da suite oficial"

            # 2. Carrega módulo do patch no mesmo ambiente (mesma classe Node)
            spec_fix = importlib.util.spec_from_file_location(f"python_programs.{prog}_fix_audit", str(fix_py))
            mod_fix = importlib.util.module_from_spec(spec_fix)
            spec_fix.loader.exec_module(mod_fix)
            fn_fix = getattr(mod_fix, prog, None)
            if not callable(fn_fix):
                return "ERRO_AUDITORIA", f"Funcao `{prog}` nao encontrada no patch"

            # 3. Compara exatamente em todos os seeds oficiais
            for s_idx, (s_args, s_kw) in enumerate(seeds):
                ok_g, out_g, err_g = _executar_isolado(fn_gab, s_args, s_kw, budget_s=0.8)
                ok_f, out_f, err_f = _executar_isolado(fn_fix, s_args, s_kw, budget_s=0.8)
                if not ok_g:
                    continue
                if not ok_f:
                    return "DIVERGENTE_OVERFIT", f"Seed #{s_idx}: patch falhou ({err_f}) onde gabarito funcionou"
                if not _saidas_iguais(out_f, out_g):
                    return "DIVERGENTE_OVERFIT", f"Seed #{s_idx}: patch={out_f[0]!r} vs gabarito={out_g[0]!r}"

            # 4. Differential Fuzzing com entradas mutadas
            fuzz_validos = 0
            gab_timeouts = 0
            for _ in range(N_FUZZ_CASOS):
                base_args, base_kw = rng.choice(seeds)
                f_args = tuple(_mutar_valor(a, rng) for a in base_args)
                f_kw = {k: _mutar_valor(v, rng) for k, v in base_kw.items()}

                ok_g, out_g, err_g = _executar_isolado(fn_gab, f_args, f_kw, budget_s=CALL_TIMEOUT_S)
                if not ok_g:
                    if err_g == "TIMEOUT":
                        gab_timeouts += 1
                        if gab_timeouts >= 12:
                            break
                    continue

                fuzz_validos += 1
                ok_f, out_f, err_f = _executar_isolado(fn_fix, f_args, f_kw, budget_s=CALL_TIMEOUT_S)
                if not ok_f:
                    return (
                        "DIVERGENTE_OVERFIT",
                        f"Fuzz input={f_args!r}: patch falhou ({err_f}) onde gabarito retornou {out_g[0]!r}",
                    )
                if not _saidas_iguais(out_f, out_g):
                    return (
                        "DIVERGENTE_OVERFIT",
                        f"Fuzz input={f_args!r}: patch={out_f[0]!r} vs gabarito={out_g[0]!r}",
                    )

            return (
                "GENUINO_EQUIVALENTE",
                f"{len(seeds)} seeds + {fuzz_validos} casos de fuzzing 100% identicos ao gabarito",
            )
        finally:
            os.chdir(cwd_antigo)
            limpar_memoria_isolada()


def main():
    if not PATCHES_DIR.exists() or not CORRECT_DIR.exists():
        print("Pastas `_patches_gerados` ou `_bench_quixbugs/correct_python_programs` nao encontradas.")
        return

    diffs = sorted(PATCHES_DIR.glob("*.diff"))
    if not diffs:
        print("Nenhum patch encontrado em `_patches_gerados/`.")
        return

    print("=" * 120)
    print(f"AUDITORIA DIFERENCIAL OFICIAL DE EQUIVALENCIA ({len(diffs)} PATCHES) - AST + DIFFERENTIAL FUZZING")
    print("=" * 120, flush=True)

    identicos = 0
    equivalentes_fuzz = 0
    divergentes_reais = 0
    falhou_pytest = 0
    sem_gabarito = 0
    erros_auditoria = 0

    rng = random.Random(20261125)

    for df in diffs:
        prog = df.stem
        fixed_py = PATCHES_DIR / f"{prog}_fixed.py"
        correct_py = CORRECT_DIR / f"{prog}.py"
        test_file_rel = f"python_testcases/test_{prog}.py"

        if not fixed_py.exists():
            print(f"[{prog:<25}] [ERRO]                | Arquivo `{fixed_py.name}` ausente")
            erros_auditoria += 1
            continue
        if not correct_py.exists():
            print(f"[{prog:<25}] [SEM GABARITO]        | Nao encontrado em correct_python_programs/")
            sem_gabarito += 1
            continue

        code_fix = fixed_py.read_text(encoding="utf-8")
        code_gab = correct_py.read_text(encoding="utf-8-sig")

        # Etapa 1: Confirmar que passa na suíte oficial do pytest
        with tempfile.TemporaryDirectory(prefix="quix_pytest_") as tmp:
            sub_p = Path(tmp) / "quix_test"
            shutil.copytree(QUIX_DIR, sub_p, ignore=shutil.ignore_patterns(".git"))
            (sub_p / "python_programs" / f"{prog}.py").write_text(code_fix, encoding="utf-8")
            ok_pytest, _, _ = rodar_pytest_subprocesso(sub_p, test_file_rel, timeout_s=8.0)

        if not ok_pytest:
            falhou_pytest += 1
            print(f"[{prog:<25}] [FALHOU PYTEST]       | Patch nao passou na suite oficial")
            continue

        # Etapa 2: Checagem estrita de AST (sem docstrings)
        if normalizar_ast(code_fix) == normalizar_ast(code_gab):
            identicos += 1
            print(f"[{prog:<25}] [GENUINO IDENTICO]    | Pytest OK + AST exatamente igual ao gabarito")
            continue

        # Etapa 3: Differential Fuzzing real contra correct_python_programs/
        status, detalhe = coletar_seeds_e_comparar(prog, code_fix, code_gab, rng)
        if status == "GENUINO_EQUIVALENTE":
            equivalentes_fuzz += 1
            print(f"[{prog:<25}] [GENUINO EQUIVALENTE] | {detalhe}")
        elif status == "DIVERGENTE_OVERFIT":
            divergentes_reais += 1
            print(f"[{prog:<25}] [DIVERGENTE OVERFIT]  | {detalhe}")
        else:
            erros_auditoria += 1
            print(f"[{prog:<25}] [{status:<19}] | {detalhe}")

    total_genuinos = identicos + equivalentes_fuzz
    total_avaliados = len(diffs)

    print("\n" + "=" * 120)
    print("RESULTADO CONSOLIDADO DA AUDITORIA DIFERENCIAL REAL")
    print("=" * 120)
    print(f"Total de Patches Genuinos Comprovados : {total_genuinos}/{total_avaliados} ({(total_genuinos/max(1, total_avaliados))*100:.1f}%)")
    print(f"   ├── Identicos na AST ao Gabarito   : {identicos}")
    print(f"   └── Equivalentes via Fuzzing Real  : {equivalentes_fuzz}")
    print(f"Divergentes / Overfitting Detectado   : {divergentes_reais}")
    print(f"Reprovados no Pytest Oficial          : {falhou_pytest}")
    print(f"Sem Gabarito / Erros de Auditoria     : {sem_gabarito + erros_auditoria}")
    print("=" * 120)


if __name__ == "__main__":
    main()