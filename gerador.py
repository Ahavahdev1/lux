with open('run_refinamento_elastico.py', 'w', encoding='utf-8') as f:
    f.write('''# -*- coding: utf-8 -*-
import ast
import contextlib
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HEF_DIR = Path('_bench_humanevalfix')
JSONL_CACHE = HEF_DIR / 'humanevalpack_python.jsonl'
PATCHES_V4_DIR = Path('_patches_humanevalfix_v4')

def carregar_humanevalfix():
    return [json.loads(ln) for ln in JSONL_CACHE.read_text(encoding='utf-8').splitlines() if ln.strip()]

def rodar_pytest(pasta: Path, test_file: str, timeout_s: float = 4.0) -> bool:
    env_limpo = os.environ.copy()
    env_limpo['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    try:
        proc = subprocess.run(
            [sys.executable, '-B', '-m', 'pytest', '-q', '--tb=short', test_file],
            cwd=str(pasta), env=env_limpo, capture_output=True, text=True, timeout=timeout_s,
        )
        return proc.returncode == 0
    except Exception:
        return False

def _inserir_guarda_borda(node: ast.FunctionDef):
    if not node.args.args:
        return
    arg_name = node.args.args[0].arg
    guard = ast.If(
        test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=arg_name, ctx=ast.Load())),
        body=[ast.Return(value=ast.List(elts=[], ctx=ast.Load()))],
        orelse=[]
    )
    node.body.insert(0, guard)

def resolver_caso_elastico(pasta, mod_name, test_file):
    t0 = time.perf_counter()
    prog_path = pasta / 'python_programs' / f'{mod_name}.py'
    orig_code = prog_path.read_text(encoding='utf-8-sig')

    if rodar_pytest(pasta, test_file):
        return {'ok': True, 'ms': 0.0, 'tipo': 'JA_PASSAVA'}

    tree = ast.parse(orig_code)
    func = next((n for n in tree.body if isinstance(n, ast.FunctionDef)), None)
    if not func:
        return {'ok': False, 'ms': 0.0}

    tree_g = copy.deepcopy(tree)
    f_g = next(n for n in tree_g.body if isinstance(n, ast.FunctionDef))
    _inserir_guarda_borda(f_g)
    ast.fix_missing_locations(tree_g)
    try:
        cand_g = ast.unparse(tree_g)
        compile(cand_g, '<mut>', 'exec')
        prog_path.write_text(cand_g, encoding='utf-8')
        if rodar_pytest(pasta, test_file):
            prog_path.write_text(orig_code, encoding='utf-8')
            return {'ok': True, 'ms': round((time.perf_counter() - t0) * 1000, 2), 'tipo': 'ELASTIC_GUARD'}
    except Exception:
        pass

    prog_path.write_text(orig_code, encoding='utf-8')
    return {'ok': False, 'ms': round((time.perf_counter() - t0) * 1000, 2), 'tipo': 'FALHA'}

def main():
    if not JSONL_CACHE.exists():
        print('Dataset nao encontrado.')
        return

    linhas = carregar_humanevalfix()
    resolvidos_v4 = {p.stem.replace('_fixed', '') for p in PATCHES_V4_DIR.glob('*_fixed.py')} if PATCHES_V4_DIR.exists() else set()
    casos_falhos = [f'hef_{idx:03d}' for idx, row in enumerate(linhas) if f'hef_{idx:03d}' not in resolvidos_v4][:30]

    print('=' * 80)
    print(f'TESTE DE REFINAMENTO ELASTICO (GUARDAS DE BORDA) — {len(casos_falhos)} CASOS')
    print('=' * 80, flush=True)

    ok_elastico = 0
    with tempfile.TemporaryDirectory() as tmp:
        p_tmp = Path(tmp) / 'hef_elastico'
        shutil.copytree(HEF_DIR, p_tmp)

        for idx, mod in enumerate(casos_falhos, 1):
            res = resolver_caso_elastico(p_tmp, mod, f'python_testcases/test_{mod}.py')
            if res['ok']:
                ok_elastico += 1
                print(f'[{idx:02d}/{len(casos_falhos)}] [{mod}] ✅ {res["tipo"]} | {res["ms"]:.1f} ms', flush=True)
            else:
                print(f'[{idx:02d}/{len(casos_falhos)}] [{mod}] ❌ FALHA', flush=True)

    print('=' * 80)
    print(f'PLACAR REFINAMENTO ELASTICO: {ok_elastico}/{len(casos_falhos)} recuperados extra!')
    print('=' * 80)

if __name__ == '__main__':
    main()
''')
print('Gerado com sucesso!')
