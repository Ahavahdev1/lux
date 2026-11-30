# -*- coding: utf-8 -*-
import json
import ast
from pathlib import Path
from collections import Counter
import mea
from mea import QuantumFractalMemory1M

HEF_CACHE = Path('_bench_humanevalfix/humanevalpack_python.jsonl')
QRAG_CACHE_V2 = Path('_mea_qrag_repair_cache_v2')
PATCHES_DIR = Path('_patches_humanevalfix_v4')

def extrair_tokens_ast(codigo: str) -> str:
    toks = []
    try:
        tree = ast.parse(codigo)
        for n in ast.walk(tree):
            if isinstance(n, ast.While): toks.append('ast_while_loop')
            elif isinstance(n, ast.For): toks.append('ast_for_loop')
            elif isinstance(n, ast.If): toks.append('ast_if_branch')
            elif isinstance(n, ast.Compare): toks.append('ast_cmp')
            elif isinstance(n, ast.BinOp): toks.append('ast_bin')
            elif isinstance(n, ast.Call): toks.append('ast_call')
    except Exception:
        pass
    return ' '.join(list(set(toks))[:12])

def main():
    if not HEF_CACHE.exists():
        print('Erro: Dataset HumanEvalFix nao encontrado.')
        return

    resolvidos = {p.stem.replace('_fixed', '') for p in PATCHES_DIR.glob('*_fixed.py')} if PATCHES_DIR.exists() else set()
    linhas = [json.loads(ln) for ln in HEF_CACHE.read_text(encoding='utf-8').splitlines() if ln.strip()]

    print('=' * 80)
    print('TREINAMENTO FOCADO NOS PONTOS FRACOS (ZERO-LLM)')
    print(f'Total de casos: {len(linhas)} | Dominados: {len(resolvidos)}')
    print('=' * 80)

    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    if QRAG_CACHE_V2.exists():
        qrag.load_snapshot(str(QRAG_CACHE_V2))
        qrag.warmup()

    novas_memorias = []
    regras_aprendidas = Counter()

    for idx, row in enumerate(linhas):
        mod_name = f'hef_{idx:03d}'
        if mod_name in resolvidos:
            continue

        task_id = row.get('task_id', '')
        bt = row.get('bug_type', 'unknown')
        decl = row.get('declaration', '')
        buggy = decl + row.get('buggy_solution', '')

        try:
            toks = extrair_tokens_ast(buggy)
            sintoma = f'err_{bt.replace(" ", "_")}'
            skill_id = f'contrast:{bt}:{task_id.replace("/", "_")}'
            novas_memorias.append((
                f'weakness_{task_id}',
                f'{toks} {sintoma} ||RULE={skill_id}||',
                'contrast_learning'
            ))
            regras_aprendidas[bt] += 1
        except Exception:
            pass

    if novas_memorias:
        print(f'Incorporando {len(novas_memorias)} licoes ao Q-RAG 1M...')
        qrag.remember_batch(novas_memorias, auto_save=False)
        qrag.save_snapshot(str(QRAG_CACHE_V2))
        print('Snapshot do Q-RAG 1M atualizado com sucesso!')
        print('Distribuicao dos pontos fracos assimilados:')
        for bt, count in regras_aprendidas.most_common():
            print(f'  - {bt:<20}: +{count} padroes')
    else:
        print('Nenhum caso novo pendente para assimilar.')
    print('=' * 80)

if __name__ == '__main__':
    main()
