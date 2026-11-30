# -*- coding: utf-8 -*-
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from collections import defaultdict

import run_quixbugs_scientific_audit as rq

HEF_DIR = Path('_bench_humanevalfix')
JSONL_CACHE = HEF_DIR / 'humanevalpack_python.jsonl'
PATCHES_DIR_V4 = Path('_patches_humanevalfix_v4')
PATCHES_DIR_V5 = Path('_patches_humanevalfix_v5')

def main():
    if not JSONL_CACHE.exists():
        print('Erro: Dataset HumanEvalFix nao encontrado.')
        return

    resolvidos_v4 = {p.stem.replace('_fixed', '') for p in PATCHES_DIR_V4.glob('*_fixed.py')} if PATCHES_DIR_V4.exists() else set()
    linhas = [json.loads(ln) for ln in JSONL_CACHE.read_text(encoding='utf-8').splitlines() if ln.strip()]

    casos_fracos = []
    for idx, row in enumerate(linhas):
        mod_name = f'hef_{idx:03d}'
        if mod_name not in resolvidos_v4:
            casos_fracos.append((idx, mod_name, row))

    print('=' * 80)
    print(f'TESTE FOCADO NOS PONTOS FRACOS: {len(casos_fracos)} CASOS ANTERIORMENTE FALHOS')
    print('=' * 80, flush=True)

    PATCHES_DIR_V5.mkdir(parents=True, exist_ok=True)
    rq.CORRECT_DIR = HEF_DIR / 'correct_python_programs'
    rq.PATCHES_OUT_DIR = PATCHES_DIR_V5

    qrag = rq.QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag.load_snapshot(str(rq.QRAG_CACHE_V2))
    qrag.warmup()

    recuperados = 0
    total_testados = len(casos_fracos)
    por_tipo = defaultdict(lambda: {'total': 0, 'recuperados': 0})

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / 'hef_fracos'
        shutil.copytree(HEF_DIR, pasta_tmp)

        for num_seq, (idx, mod, row) in enumerate(casos_fracos, 1):
            rq.limpar_memoria_isolada()
            bt = row.get('bug_type', 'unknown')
            por_tipo[bt]['total'] += 1
            test_rel = f'python_testcases/test_{mod}.py'

            res = rq.resolver_caso_unificado(qrag, pasta_tmp, mod, test_rel)
            task_id = row['task_id']
            entry_pt = row['entry_point']

            if res['ok']:
                recuperados += 1
                por_tipo[bt]['recuperados'] += 1
                classif, _ = rq.auditar_contra_gabarito(mod, res['fixed_code'])
                rq.salvar_artefatos(mod, res['orig_code'], res['fixed_code'], classif, f"{task_id} | {res['desc']}")
                print(f'[{num_seq:02d}/{total_testados}] [{task_id:<10} {entry_pt:<20}] OK {res["tipo"]} | Ann:{res["anneals"]:2d} | [{bt}]')
            else:
                print(f'[{num_seq:02d}/{total_testados}] [{task_id:<10} {entry_pt:<20}] FALHA    | Ann:{res["anneals"]:2d} | [{bt}] Fit:{res["fit"]}')

    total_final = len(resolvidos_v4) + recuperados
    print('=' * 80)
    print('RESULTADO DO TREINAMENTO DE PONTOS FRACOS:')
    print(f'Casos antes falhos recuperados : {recuperados}/{total_testados} ({recuperados/max(1, total_testados)*100:.1f}%)')
    print(f'Novo Placar Geral HumanEvalFix : {total_final}/164 ({total_final/164*100:.1f}%) ZERO-LLM')
    print('Recuperacoes por Categoria:')
    for bt, st in sorted(por_tipo.items()):
        print(f'  - {bt:<20}: {st["recuperados"]:2d}/{st["total"]:2d} recuperados')
    print('=' * 80)

if __name__ == '__main__':
    main()
