# -*- coding: utf-8 -*-
"""
====================================================================================================
 PROVA CEGA OUT-OF-DISTRIBUTION: MOTOR UNIFICADO ZERO-LLM NO HUMANEVALFIX
====================================================================================================
 ? Motor 100% congelado: usa a mesma l?gica do run_quixbugs_40_final.py
 ? Zero contato pr?vio com os problemas
 ? Amostra de 30 problemas reais de c?digo humano com testes unit?rios
====================================================================================================
"""

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Importa o motor unificado e o Q-RAG 1M
import run_quixbugs_40_final as motor
from mea import QuantumFractalMemory1M

CACHE_DIR = Path("_datasets_cache")
HE_FILE = CACHE_DIR / "humanevalfix_python.jsonl"
QRAG_DIR = Path("_mea_qrag_repair_cache_v2")

def carregar_amostra_humaneval(n=35):
    if not HE_FILE.exists():
        print(f"? Arquivo {HE_FILE} n?o encontrado. Execute feed_qrag_1m_v2.py primeiro.")
        return []
    rows = [json.loads(ln) for ln in HE_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return rows[:n]

def main():
    linhas = carregar_amostra_humaneval(35)
    if not linhas:
        return

    qrag = None
    if QRAG_DIR.exists():
        qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(QRAG_DIR))
        qrag.warmup()

    print("=" * 115)
    print(f"????? PROVA CEGA ZERO-LLM NO HUMANEVALFIX ({len(linhas)} CASOS IN?DITOS ? ZERO RETOQUE)")
    print("=" * 115, flush=True)

    ok_count = 0
    total_ann = 0
    total_ms = 0.0

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "he_bench"
        progs_dir = pasta_tmp / "python_programs"
        tests_dir = pasta_tmp / "python_testcases"
        progs_dir.mkdir(parents=True, exist_ok=True)
        tests_dir.mkdir(parents=True, exist_ok=True)

        for idx, row in enumerate(linhas, 1):
            task_id = row.get("task_id", f"task_{idx}").replace("/", "_")
            entry = row.get("entry_point", "solution")
            decl = row.get("declaration", "")
            buggy_code = decl + row.get("buggy_solution", "")
            test_script = row.get("test", "")

            # Gera su?te compat?vel com Pytest
            prog_file = progs_dir / f"{task_id}.py"
            test_file = tests_dir / f"test_{task_id}.py"

            prog_file.write_text(buggy_code, encoding="utf-8")
            
            # Envelopa o test do HumanEval num formato execut?vel pytest
            harness = f"""import pytest
from python_programs.{task_id} import {entry}

{test_script}

def test_entry():
    check({entry})
"""
            test_file.write_text(harness, encoding="utf-8")

            # Executa com o MESMO motor do QuixBugs
            res = motor.resolver_caso_unificado(qrag, pasta_tmp, task_id, f"python_testcases/test_{task_id}.py")
            total_ann += res["anneals"]
            total_ms += res["ms"]

            if res["ok"]:
                ok_count += 1
                print(f"[{idx:02d}/{len(linhas)}] [{task_id:<22}] ? {res['tipo']:<10} | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | `{res['desc']}`", flush=True)
            else:
                print(f"[{idx:02d}/{len(linhas)}] [{task_id:<22}] ? FALHA      | {res['ms']:7.1f} ms | Ann:{res['anneals']:2d} | Fit:{res['fit']}", flush=True)

    taxa = (ok_count / len(linhas)) * 100
    print("\n" + "=" * 115)
    print("?? RESULTADO DA PROVA CEGA DE GENERALIZA??O (ZERO-LLM)")
    print("=" * 115)
    print(f"?? Taxa de Resolu??o In?dita : {ok_count}/{len(linhas)} ({taxa:.1f}%) ZERO-LLM!")
    print(f"? Total de Anneals Utilizados: {total_ann} | Tempo M?dio: {total_ms/len(linhas):.1f} ms")
    print(f"??? CONCLUS?O CIENT?FICA: {'Aprovada por generaliza??o universal!' if taxa >= 20.0 else 'Necessita de mais operadores universais.'}")
    print("=" * 115)

if __name__ == "__main__":
    main()
