# -*- coding: utf-8 -*-
"""
TESTE DE GENERALIZACAO HELD-OUT: HUMAN-EVAL-FIX (bigcode/humanevalpack - Python, 164 casos)
Usa EXATAMENTE o mesmo motor e regras de `run_quixbugs_scientific_audit.py`, sem nenhuma regra nova.
"""

import argparse
import ast
import copy
import json
import shutil
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import run_quixbugs_scientific_audit as rq

HEF_DIR = Path("_bench_humanevalfix")
JSONL_CACHE = HEF_DIR / "humanevalpack_python.jsonl"
PATCHES_HEF_DIR = Path("_patches_humanevalfix")


def normalizar_ast_limpa(codigo: str) -> str:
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


def gerar_arquivo_teste(entry_point: str, mod_name: str, test_src: str) -> str:
    tree = ast.parse(test_src)
    setup_nodes = []
    check_fn = None
    for st in tree.body:
        if isinstance(st, ast.FunctionDef) and st.name == "check":
            check_fn = st
        elif (
            isinstance(st, ast.Expr)
            and isinstance(st.value, ast.Call)
            and isinstance(st.value.func, ast.Name)
            and st.value.func.id == "check"
        ):
            continue
        else:
            setup_nodes.append(st)

    lines = [f"from python_programs.{mod_name} import *"]
    for st in setup_nodes:
        lines.append(ast.unparse(st))

    if check_fn is not None:
        corpo = [
            s
            for s in check_fn.body
            if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))
        ]
        if corpo and all(isinstance(s, ast.Assert) for s in corpo):
            cand_arg = check_fn.args.args[0].arg if check_fn.args.args else "candidate"
            for i, asrt in enumerate(corpo):
                asrt_cp = copy.deepcopy(asrt)
                for sub in ast.walk(asrt_cp):
                    if isinstance(sub, ast.Name) and sub.id == cand_arg:
                        sub.id = entry_point
                lines.append(f"\ndef test_case_{i}():")
                lines.append(f"    {ast.unparse(asrt_cp)}")
        else:
            lines.append("")
            lines.append(ast.unparse(check_fn))
            lines.append("\ndef test_check():")
            lines.append(f"    check({entry_point})")
    else:
        lines.append("\ndef test_raw():")
        for st in tree.body:
            lines.append(f"    {ast.unparse(st)}")
    return "\n".join(lines) + "\n"


def preparar_dataset() -> list[dict]:
    HEF_DIR.mkdir(parents=True, exist_ok=True)
    if not JSONL_CACHE.exists():
        try:
            from datasets import load_dataset
        except ImportError:
            print("Instale `datasets` antes: pip install datasets")
            sys.exit(1)
        print("Baixando HumanEvalFix (bigcode/humanevalpack, python)...", flush=True)
        ds = load_dataset("bigcode/humanevalpack", "python")["test"]
        with open(JSONL_CACHE, "w", encoding="utf-8") as f:
            for row in ds:
                f.write(json.dumps(dict(row), ensure_ascii=False) + "\n")

    itens = []
    with open(JSONL_CACHE, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                itens.append(json.loads(line))

    progs_dir = HEF_DIR / "python_programs"
    corr_dir = HEF_DIR / "correct_python_programs"
    tests_dir = HEF_DIR / "python_testcases"
    for d in (progs_dir, corr_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)
    (progs_dir / "__init__.py").write_text("", encoding="utf-8")
    (tests_dir / "__init__.py").write_text("", encoding="utf-8")

    meta_list = []
    for idx, row in enumerate(itens):
        mod_name = f"hef_{idx:03d}"
        decl = row["declaration"]
        if not decl.endswith("\n"):
            decl += "\n"
        buggy_code = decl + row["buggy_solution"]
        canon_code = decl + row["canonical_solution"]
        test_code = gerar_arquivo_teste(row["entry_point"], mod_name, row["test"])

        (progs_dir / f"{mod_name}.py").write_text(buggy_code, encoding="utf-8")
        (corr_dir / f"{mod_name}.py").write_text(canon_code, encoding="utf-8")
        (tests_dir / f"test_{mod_name}.py").write_text(test_code, encoding="utf-8")
        meta_list.append({
            "mod": mod_name,
            "task_id": row["task_id"],
            "entry": row["entry_point"],
            "bug_type": row.get("bug_type", "unknown"),
        })
    return meta_list


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=40, help="Numero de casos (0 = todos os 164)")
    parser.add_argument("--sem-qrag", action="store_true", help="Desliga Q-RAG para medir so AST+QUBO puro")
    args = parser.parse_args()

    meta_list = preparar_dataset()
    if args.limit > 0:
        meta_list = meta_list[:args.limit]

    # Redireciona o auditor de run_quixbugs_scientific_audit para o benchmark held-out
    rq.CORRECT_DIR = HEF_DIR / "correct_python_programs"
    rq.PATCHES_OUT_DIR = PATCHES_HEF_DIR
    rq.normalizar_ast = normalizar_ast_limpa

    if PATCHES_HEF_DIR.exists():
        shutil.rmtree(PATCHES_HEF_DIR, ignore_errors=True)
    PATCHES_HEF_DIR.mkdir(parents=True, exist_ok=True)

    qrag = None
    if not args.sem_qrag:
        cache_dir = rq.QRAG_CACHE_V2 if (rq.QRAG_CACHE_V2 / "meta_regras.json").exists() else rq.QRAG_CACHE_V1
        if cache_dir.exists() and (cache_dir / "meta_regras.json").exists():
            qrag = rq.QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            qrag.load_snapshot(str(cache_dir))
            qrag.warmup()
            print(f"[Q-RAG 1M] Carregado de `{cache_dir}`.")

    print("=" * 125)
    print(f"TESTE HELD-OUT INDEPENDENTE: HUMAN-EVAL-FIX ({len(meta_list)} CASOS) - MESMO MOTOR ZERO-LLM")
    print("=" * 125, flush=True)

    ok_plausivel = 0
    ok_identico = 0
    skips_base = 0
    tot_ann = 0
    por_tipo = defaultdict(lambda: {"total": 0, "ok": 0, "ident": 0})

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_hef_audit"
        shutil.copytree(HEF_DIR, pasta_tmp)

        for idx, m in enumerate(meta_list, 1):
            rq.limpar_memoria_isolada()
            mod = m["mod"]
            bt = m["bug_type"]
            test_rel = f"python_testcases/test_{mod}.py"

            # Garante que o buggy_solution realmente falha no Python atual antes de tentar reparar
            ja_passa, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=5.0)
            if ja_passa:
                skips_base += 1
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] SKIP (ja passava)", flush=True)
                continue

            por_tipo[bt]["total"] += 1
            res = rq.resolver_caso_unificado(qrag, pasta_tmp, mod, test_rel)
            tot_ann += res["anneals"]

            if res["ok"]:
                ok_plausivel += 1
                por_tipo[bt]["ok"] += 1
                classif, _ = rq.auditar_contra_gabarito(mod, res["fixed_code"])
                if classif.startswith("GENUINE"):
                    ok_identico += 1
                    por_tipo[bt]["ident"] += 1
                    tag = "GENUINO_AST"
                else:
                    tag = "PLAUSIVEL  "
                rq.salvar_artefatos(mod, res["orig_code"], res["fixed_code"], classif, f"{m['task_id']} | {res['desc']}")
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] OK {res['tipo']:<10} | {tag} | [{bt:<15}] Ann:{res['anneals']:3d} | `{res['desc']}`", flush=True)
            else:
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] FALHA         | [{bt:<15}] Ann:{res['anneals']:3d} | Fit:{res['fit']}", flush=True)

    efetivos = len(meta_list) - skips_base
    print("\n" + "=" * 125)
    print("PLACAR HELD-OUT - HUMAN-EVAL-FIX (ZERO REGRAS NOVAS)")
    print("=" * 125)
    print(f"Casos Validos Avaliados       : {efetivos} (Skips: {skips_base})")
    print(f"Plausiveis (Pytest Oficial)   : {ok_plausivel}/{max(1, efetivos)} ({ok_plausivel/max(1, efetivos)*100:.1f}%)")
    print(f"Identicos na AST ao Gabarito  : {ok_identico}/{max(1, efetivos)} ({ok_identico/max(1, efetivos)*100:.1f}%)")
    print(f"Total de Anneals              : {tot_ann}")
    print("\nDesempenho por Categoria de Bug:")
    for bt, st in sorted(por_tipo.items()):
        t = max(1, st["total"])
        print(f"  - {bt:<18}: {st['ok']:2d}/{st['total']:2d} ({st['ok']/t*100:5.1f}%) | AST Identica: {st['ident']:2d}")
    print(f"\nPatches salvos em: `{PATCHES_HEF_DIR.resolve()}`")
    print("=" * 125)


if __name__ == "__main__":
    main()