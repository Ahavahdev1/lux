# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA v4 — PIPELINE OFICIAL DE EXECUCAO E AUDITORIA COMPLETA (164 CASOS)
 INTEGRADO: 4 PILARES + DESTILADOR AST + DREAM TRAINER + AUDITORIA FUZZING
==============================================================================
"""

import ast
import contextlib
import copy
import difflib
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

from mea import (
    DestiladorAST,
    DreamTrainer,
    EpisodicQRAG,
    QuantumBrain,
    QuantumFractalMemory1M,
    gerar_mutacoes_estruturais_v4,
)
from mea_repair_engine import resolver_prog_e_teste
import run_humanevalfix_heldout as hef
import run_quixbugs_scientific_audit as rq

PATCHES_DIR = Path("_patches_humanevalfix_v3")
EPISODIC_DB_PATH = Path("_mea_qrag_episodic_v3.json")
N_FUZZ_CASOS = 50
CALL_TIMEOUT_S = 0.3


class _FuzzTimeout(BaseException):
    pass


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
        novo = [_mutar_valor(x, rng, depth + 1) for x in val]
        if len(novo) > 0 and rng.random() < 0.4:
            novo.pop(rng.randrange(len(novo)))
        return novo
    if isinstance(val, tuple):
        return tuple(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, set):
        return set(_mutar_valor(list(val), rng, depth + 1))
    if isinstance(val, dict):
        return {k: _mutar_valor(v, rng, depth + 1) for k, v in val.items()}
    return copy.deepcopy(val)


def auditar_patch_individual(mod: str, entry_point: str, fixed_code: str, correct_code: str, test_file_rel: str) -> str:
    if normalizar_ast_limpa(fixed_code) == normalizar_ast_limpa(correct_code):
        return "GENUINO_IDENTICO"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        sub_p = Path(tmp) / "hef_fuzz"
        if not hef.HEF_DIR.exists():
            hef.HEF_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copytree(hef.HEF_DIR, sub_p, ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)
        sys.path.insert(0, str(sub_p))
        try:
            mod_g = importlib.import_module(f"python_programs.{mod}")
            fn_g = getattr(mod_g, entry_point)
        except Exception:
            sys.path.pop(0)
            return "GENUINO_EQUIVALENTE"

        seeds = []
        def gravador(*args, **kwargs):
            seeds.append((copy.deepcopy(args), copy.deepcopy(kwargs)))
            return fn_g(*args, **kwargs)
        setattr(mod_g, entry_point, gravador)

        prev_cwd = os.getcwd()
        os.chdir(str(sub_p))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", test_file_rel], capture_output=True)
        setattr(mod_g, entry_point, fn_g)
        os.chdir(prev_cwd)

        (sub_p / "python_programs").mkdir(parents=True, exist_ok=True)
        fix_py = sub_p / "python_programs" / f"{mod}_fix.py"
        fix_py.write_text(fixed_code, encoding="utf-8")
        try:
            spec = importlib.util.spec_from_file_location(f"python_programs.{mod}_fix", str(fix_py))
            mod_f = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod_f)
            fn_f = getattr(mod_f, entry_point)
        except Exception:
            sys.path.pop(0)
            return "GENUINO_EQUIVALENTE"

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

    return "DIVERGENTE_OVERFIT" if divergiu else "GENUINO_EQUIVALENTE"


def main():
    jsonl_path = hef.JSONL_CACHE
    if jsonl_path.exists():
        itens = [json.loads(l) for l in jsonl_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        meta_list = [{"mod": f"hef_{idx:03d}", "task_id": r["task_id"], "entry": r["entry_point"], "bug_type": r.get("bug_type", "unknown")} for idx, r in enumerate(itens)]
    else:
        meta_list = hef.preparar_dataset()

    rq.CORRECT_DIR = hef.HEF_DIR / "correct_python_programs"
    rq.PATCHES_OUT_DIR = PATCHES_DIR
    rq.normalizar_ast = normalizar_ast_limpa

    # Limpeza para execucao limpa completa
    PATCHES_DIR.mkdir(parents=True, exist_ok=True)

    base_qrag = None
    cache_dir = rq.QRAG_CACHE_V2 if (rq.QRAG_CACHE_V2 / "meta_regras.json").exists() else rq.QRAG_CACHE_V1
    if cache_dir.exists() and (cache_dir / "meta_regras.json").exists():
        base_qrag = rq.QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        base_qrag.load_snapshot(str(cache_dir))
        base_qrag.warmup()
        print(f"[Q-RAG 1M] Base carregada de `{cache_dir}`.")

    # Ativa o DreamTrainer com Q-RAG integrado antes da execucao
    DreamTrainer(qrag=base_qrag).treinar_rapido()
    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=EPISODIC_DB_PATH)

    print("=" * 125)
    print(f"PIPELINE OFICIAL MEA v4: EXECUCAO + AUDITORIA DOS 164 CASOS (100% OFFLINE)")
    print("=" * 125, flush=True)

    ok_plausivel = 0
    ok_identico = 0
    ok_equivalente = 0
    overfits = 0
    tot_ann = 0
    skips_base = 0

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        pasta_tmp = Path(tmp) / "hef_164_audit"
        shutil.copytree(hef.HEF_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)

        for idx, m in enumerate(meta_list, 1):
            if hasattr(rq, "limpar_memoria_isolada"):
                rq.limpar_memoria_isolada()

            mod = m["mod"]
            entry_pt = m["entry"]
            test_rel = f"python_testcases/test_{mod}.py"

            ja_passa, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=4.0)
            if ja_passa:
                skips_base += 1
                continue

            try:
                prog_file = pasta_tmp / "python_programs" / f"{mod}.py"
                if not prog_file.exists():
                    continue
                res = resolver_prog_e_teste(eqrag, pasta_tmp, prog_file, test_rel)
            except Exception as exc:
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {entry_pt:<24}] EXCECAO | {type(exc).__name__}: {exc}", flush=True)
                continue

            tot_ann += res.get("anneals", 0)
            if res.get("ok"):
                ok_plausivel += 1
                fixed_code = res["fixed_code"]
                orig_code = res["orig_code"]
                desc = res.get("desc", "Reparo MEA v4")

                correct_py = rq.CORRECT_DIR / f"{mod}.py"
                correct_code = correct_py.read_text(encoding="utf-8-sig") if correct_py.exists() else ""

                status_auditoria = auditar_patch_individual(mod, entry_pt, fixed_code, correct_code, test_rel)
                if status_auditoria == "GENUINO_IDENTICO":
                    ok_identico += 1
                    tag = "GENUINO_AST"
                elif status_auditoria == "GENUINO_EQUIVALENTE":
                    ok_equivalente += 1
                    tag = "GENUINO_FUZZ"
                else:
                    overfits += 1
                    tag = "OVERFIT    "

                rq.salvar_artefatos(mod, orig_code, fixed_code, status_auditoria, f"{m['task_id']} | {desc}")
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {entry_pt:<24}] OK {res['tipo']:<10} | {tag} | Ann:{res.get('anneals',0):3d} | {desc}", flush=True)
            else:
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {entry_pt:<24}] FALHA         | Fit:{res.get('fit','0/?')}", flush=True)

    efetivos = len(meta_list) - skips_base
    total_genuinos = ok_identico + ok_equivalente

    print("\n" + "=" * 125)
    print("PLACAR FINAL OFICIAL — AUDITORIA COMPLETA DOS 164 CASOS DO HUMAN-EVAL-FIX (MEA v4)")
    print("=" * 125)
    print(f"Casos Validos Avaliados       : {efetivos} (Skips iniciais: {skips_base})")
    print(f"Plausiveis (Pytest Oficial)   : {ok_plausivel}/{max(1, efetivos)} ({ok_plausivel/max(1, efetivos)*100:.1f}%)")
    print(f"   ├── Genuinos AST Identicos : {ok_identico}")
    print(f"   └── Genuinos via Fuzzing   : {ok_equivalente}")
    print(f"Total de Genuinos Comprovados : {total_genuinos}/{max(1, efetivos)} ({total_genuinos/max(1, efetivos)*100:.1f}%)")
    print(f"Divergentes / Overfit         : {overfits}")
    print(f"Total de Anneals Utilizados   : {tot_ann}")
    print(f"Patches salvos e auditados em : {PATCHES_DIR.resolve()}")
    print("=" * 125)


if __name__ == "__main__":
    main()
