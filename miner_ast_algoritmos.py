# -*- coding: utf-8 -*-
"""
MINERADOR AUTONOMO EM REPOSITORIOS DE ALGORITMOS PUROS (TheAlgorithms + Sympy)
- Zero vazamento de benchmarks
- Foco em expressoes matematicas, operadores, loops, indices e colecoes
"""

import ast
import copy
import json
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

REPOS_CACHE = Path("_miner_repos_cache")
OUT_DB = Path("_mea_mined_ast_templates.json")
OUT_META = Path("_mea_mined_meta_ops.json")

REPOS_ALGORITMICOS = [
    ("TheAlgorithms", "https://github.com/TheAlgorithms/Python.git"),
    ("sympy", "https://github.com/sympy/sympy.git"),
    ("more_itertools", "https://github.com/more-itertools/more-itertools.git"),
    ("toolz", "https://github.com/pytoolz/toolz.git"),
    ("networkx", "https://github.com/networkx/networkx.git"),
]

SAFE_BUILTINS = {
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "frozenset", "int", "len", "list", "map", "max", "min", "range",
    "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip",
    "True", "False", "None", "isinstance", "ord", "chr", "next", "iter",
}
BUGFIX_KW = ("fix", "bug", "error", "wrong", "crash", "fail", "edge", "issue", "incorrect", "off-by", "modulo", "index")


def _run_git(cwd: Path | None, args: list[str], timeout_s: int = 90) -> tuple[int, str]:
    try:
        p = subprocess.run(
            ["git", *args], cwd=str(cwd) if cwd else None,
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=timeout_s,
        )
        return p.returncode, p.stdout
    except Exception:
        return 1, ""


def _parse_linha_py(ln: str) -> ast.AST | None:
    s = ln.strip()
    if not s or s.startswith("#") or len(s) > 130:
        return None
    if s.startswith(("elif ", "else:")):
        return None
    cand = f"{s}\n    pass" if s.endswith(":") else s
    try:
        t = ast.parse(cand)
        return t.body[0] if t.body else None
    except SyntaxError:
        return None


def _normalizar_ctx_load(node: ast.AST) -> ast.AST:
    cp = copy.deepcopy(node)
    for sub in ast.walk(cp):
        if isinstance(sub, (ast.Name, ast.Attribute, ast.Subscript)) and hasattr(sub, "ctx"):
            sub.ctx = ast.Load()
    return cp


def _tem_lixo(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Raise, ast.Assert, ast.Import, ast.ImportFrom)):
            return True
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if len(sub.value) > 6 or "\n" in sub.value or "http" in sub.value:
                return True
        if isinstance(sub, ast.Dict) and len(sub.keys) > 2:
            return True
    return False


def _extrair_menor_diferenca(na: ast.AST, nb: ast.AST) -> tuple[ast.AST, ast.AST]:
    while type(na) is type(nb):
        if isinstance(na, ast.expr) and sum(1 for _ in ast.walk(na)) <= 6:
            break
        campos = getattr(na, "_fields", ())
        diffs = []
        for f in campos:
            va, vb = getattr(na, f), getattr(nb, f)
            if isinstance(va, ast.AST) and isinstance(vb, ast.AST):
                if ast.dump(va, include_attributes=False) != ast.dump(vb, include_attributes=False):
                    diffs.append((f, va, vb))
            elif isinstance(va, list) and isinstance(vb, list):
                if len(va) != len(vb) or any(
                    (ast.dump(x, include_attributes=False) if isinstance(x, ast.AST) else x)
                    != (ast.dump(y, include_attributes=False) if isinstance(y, ast.AST) else y)
                    for x, y in zip(va, vb)
                ):
                    diffs.append((f, None, None))
            elif va != vb:
                diffs.append((f, None, None))
        if len(diffs) == 1 and diffs[0][1] is not None:
            na, nb = diffs[0][1], diffs[0][2]
        else:
            break
    return na, nb


def _extrair_meta_op(ma: ast.AST, mb: ast.AST) -> list[str]:
    ops = []
    # 1. BinOp (Add, Sub, Mod, FloorDiv, Mult, Pow)
    if isinstance(ma, ast.BinOp) and isinstance(mb, ast.BinOp) and type(ma.op) is not type(mb.op):
        if ast.dump(ma.left) == ast.dump(mb.left) and ast.dump(ma.right) == ast.dump(mb.right):
            ops.append(f"meta:bin:{type(ma.op).__name__}->{type(mb.op).__name__}")
    # 2. Compare (Lt, LtE, Gt, GtE, Eq, NotEq, In, NotIn)
    elif isinstance(ma, ast.Compare) and isinstance(mb, ast.Compare) and len(ma.ops) == 1 and len(mb.ops) == 1 and type(ma.ops[0]) is not type(mb.ops[0]):
        if ast.dump(ma.left) == ast.dump(mb.left) and ast.dump(ma.comparators[0]) == ast.dump(mb.comparators[0]):
            ops.append(f"meta:cmp:{type(ma.ops[0]).__name__}->{type(mb.ops[0]).__name__}")
    # 3. AugAssign -> Assign
    elif isinstance(ma, ast.AugAssign) and isinstance(mb, ast.Assign) and len(mb.targets) == 1:
        if ast.dump(ma.target, include_attributes=False) == ast.dump(mb.targets[0], include_attributes=False):
            ops.append("meta:aug_to_assign")
    elif isinstance(ma, ast.AugAssign) and isinstance(mb, ast.AugAssign) and type(ma.op) is not type(mb.op):
        ops.append(f"meta:aug:{type(ma.op).__name__}->{type(mb.op).__name__}")
    # 4. Builtins & Wrappers
    elif isinstance(ma, ast.Call) and isinstance(mb, ast.Call):
        if isinstance(ma.func, ast.Name) and isinstance(mb.func, ast.Name) and ma.func.id != mb.func.id:
            if ma.func.id in SAFE_BUILTINS and mb.func.id in SAFE_BUILTINS:
                ops.append(f"meta:builtin:{ma.func.id}->{mb.func.id}")
        if ast.dump(ma.func) == ast.dump(mb.func):
            kws_a = {k.arg for k in ma.keywords if k.arg}
            kws_b = {k.arg for k in mb.keywords if k.arg}
            for k in sorted(kws_b - kws_a):
                if k in ("reverse", "key", "default"):
                    ops.append(f"meta:call_add_kw:{k}")
    elif isinstance(ma, ast.expr) and isinstance(mb, ast.Call) and isinstance(mb.func, ast.Name) and mb.func.id in SAFE_BUILTINS and len(mb.args) == 1:
        if ast.dump(ma) == ast.dump(mb.args[0]):
            ops.append(f"meta:wrap:{mb.func.id}")
    # 5. Indices Subscript (+/- 1)
    elif isinstance(ma, ast.Subscript) and isinstance(mb, ast.Subscript) and ast.dump(ma.value) == ast.dump(mb.value):
        if isinstance(mb.slice, ast.BinOp) and ast.dump(ma.slice) == ast.dump(mb.slice.left) and isinstance(mb.slice.right, ast.Constant):
            ops.append(f"meta:sub_idx:{type(mb.slice.op).__name__}:{mb.slice.right.value}")
    # 6. Troca de variaveis em Load ou Store
    elif isinstance(ma, ast.Name) and isinstance(mb, ast.Name) and ma.id != mb.id:
        if isinstance(ma.ctx, ast.Store):
            ops.append("meta:var_swap_store")
        else:
            ops.append("meta:var_swap_load")
    return ops


def _abstrair_par_ast(na: ast.AST, nb: ast.AST) -> tuple[str, str, int] | None:
    if _tem_lixo(na) or _tem_lixo(nb):
        return None
    if sum(1 for _ in ast.walk(na)) > 14 or sum(1 for _ in ast.walk(nb)) > 14:
        return None
    na_cp, nb_cp = copy.deepcopy(na), copy.deepcopy(nb)
    sub_a = [s for s in ast.walk(na_cp) if (isinstance(s, ast.Name) and s.id not in SAFE_BUILTINS and not s.id.startswith("__")) or isinstance(s, (ast.Attribute, ast.Subscript))]
    sub_b = [s for s in ast.walk(nb_cp) if (isinstance(s, ast.Name) and s.id not in SAFE_BUILTINS and not s.id.startswith("__")) or isinstance(s, (ast.Attribute, ast.Subscript))]
    dumps_a = {ast.dump(_normalizar_ctx_load(s), include_attributes=False): s for s in sub_a}
    dumps_b = {ast.dump(_normalizar_ctx_load(s), include_attributes=False) for s in sub_b}
    root_da = ast.dump(_normalizar_ctx_load(na_cp), include_attributes=False)
    comuns = sorted([d for d in dumps_a if d in dumps_b and d != root_da], key=len, reverse=True)
    if not comuns:
        return None
    hole_map = {d: f"__HOLE_{i}__" for i, d in enumerate(comuns)}

    class SubstA(ast.NodeTransformer):
        def __init__(self): self.usados = {}
        def _chk(self, node):
            d = ast.dump(_normalizar_ctx_load(node), include_attributes=False)
            if d in hole_map:
                if d not in self.usados: self.usados[d] = f"__HOLE_{len(self.usados)}__"
                return ast.Name(id=self.usados[d], ctx=copy.deepcopy(getattr(node, "ctx", ast.Load())))
            return self.generic_visit(node)
        def visit_Attribute(self, n): return self._chk(n)
        def visit_Subscript(self, n): return self._chk(n)
        def visit_Name(self, n): return self._chk(n)

    sa_tr = SubstA()
    ta = sa_tr.visit(na_cp)

    class SubstB(ast.NodeTransformer):
        def _chk(self, node):
            d = ast.dump(_normalizar_ctx_load(node), include_attributes=False)
            if d in sa_tr.usados:
                return ast.Name(id=sa_tr.usados[d], ctx=copy.deepcopy(getattr(node, "ctx", ast.Load())))
            return self.generic_visit(node)
        def visit_Attribute(self, n): return self._chk(n)
        def visit_Subscript(self, n): return self._chk(n)
        def visit_Name(self, n): return self._chk(n)

    tb = SubstB().visit(nb_cp)
    ast.fix_missing_locations(ta); ast.fix_missing_locations(tb)
    if not (1 <= len(sa_tr.usados) <= 4):
        return None
    holes_validos = set(sa_tr.usados.values())
    for n in ast.walk(tb):
        if isinstance(n, ast.Name) and n.id not in holes_validos and n.id not in SAFE_BUILTINS:
            return None
    try:
        pa, pb = ast.unparse(ta).strip(), ast.unparse(tb).strip()
    except Exception:
        return None
    if not pa or not pb or pa == pb or not any(h in pb for h in holes_validos):
        return None
    return pa, pb, len(holes_validos)


def minerar():
    if not shutil.which("git"):
        print("git nao encontrado.")
        return
    REPOS_CACHE.mkdir(parents=True, exist_ok=True)
    tpl_stats = defaultdict(lambda: {"count": 0, "repos": set(), "holes": 0})
    meta_stats = Counter()
    total_hunks = 0

    for nome, url in REPOS_ALGORITMICOS:
        rdir = REPOS_CACHE / nome
        if not rdir.exists():
            print(f"[Miner] Clonando shallow `{nome}` (algoritmos)...", flush=True)
            rc, _ = _run_git(None, ["clone", "--depth=800", "--single-branch", url, str(rdir)], timeout_s=120)
            if rc != 0:
                print(f"[Miner] Falha ao clonar `{nome}`, pulando.")
                continue

        rc, log_txt = _run_git(rdir, ["log", "-n", "800", "--no-merges", "--unified=0", "--no-color", "--pretty=format:===COMMIT:%s", "--", "*.py"], timeout_s=90)
        if rc != 0:
            continue

        em_bugfix = True
        arquivo_ok = False
        cur_minus, cur_plus = [], []

        def processar_hunk():
            nonlocal total_hunks
            if len(cur_minus) == 1 and len(cur_plus) == 1 and arquivo_ok and em_bugfix:
                sa = _parse_linha_py(cur_minus[0])
                sb = _parse_linha_py(cur_plus[0])
                if sa is not None and sb is not None:
                    total_hunks += 1
                    ma, mb = _extrair_menor_diferenca(sa, sb)
                    for mop in _extrair_meta_op(ma, mb):
                        meta_stats[mop] += 1
                    res = _abstrair_par_ast(ma, mb)
                    if res is not None:
                        pa, pb, nh = res
                        st = tpl_stats[(pa, pb)]
                        st["count"] += 1
                        st["repos"].add(nome)
                        st["holes"] = nh
            cur_minus.clear(); cur_plus.clear()

        for line in log_txt.splitlines():
            if line.startswith("===COMMIT:"):
                processar_hunk()
                msg = line[10:].lower()
                em_bugfix = any(k in msg for k in BUGFIX_KW)
                arquivo_ok = False
            elif line.startswith("diff --git "):
                processar_hunk()
                low = line.lower()
                arquivo_ok = ("test" not in low and "doc" not in low and "bench" not in low)
            elif line.startswith("@@ "):
                processar_hunk()
            elif line.startswith("---") or line.startswith("+++"):
                continue
            elif line.startswith("-"):
                cur_minus.append(line[1:])
            elif line.startswith("+"):
                cur_plus.append(line[1:])
        processar_hunk()
        print(f"[Miner] `{nome}` processado com sucesso.", flush=True)

    templates = [
        {"before": pa, "after": pb, "count": inf["count"], "repos": sorted(inf["repos"]), "holes": inf["holes"]}
        for (pa, pb), inf in tpl_stats.items()
    ]
    templates.sort(key=lambda x: (len(x["repos"]), x["count"]), reverse=True)
    OUT_DB.write_text(json.dumps(templates, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_META.write_text(json.dumps(meta_stats.most_common(), ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 115)
    print(f"MINERACAO ALGORITMICA CONCLUIDA: {total_hunks} hunks | {len(templates)} templates | {len(meta_stats)} meta-ops")
    print("=" * 115)
    print("TOP 25 META-OPERADORES AST APRENDIDOS AUTONOMAMENTE:")
    for op, cnt in meta_stats.most_common(25):
        print(f"  {cnt:4d}x  {op}")
    print("\nTOP 20 TEMPLATES DE SUBARVORE MINERADOS:")
    for i, t in enumerate(templates[:20], 1):
        print(f"  {i:2d}. [hits={t['count']:2d} | repos={','.join(t['repos'])}]  `{t['before']}`  ==>  `{t['after']}`")
    print("=" * 115)


if __name__ == "__main__":
    minerar()