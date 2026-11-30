# -*- coding: utf-8 -*-
"""
MINERADOR AUTONOMO v2 DE OPERADORES AST (COMMITS REAIS OSS - ZERO-LLM)
"""

import ast
import copy
import difflib
import json
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

REPOS_CACHE = Path("_miner_repos_cache")
OUT_DB = Path("_mea_mined_ast_templates.json")

REPOS_ALVO = [
    ("click", "https://github.com/pallets/click.git"),
    ("requests", "https://github.com/psf/requests.git"),
    ("pluggy", "https://github.com/pytest-dev/pluggy.git"),
    ("httpx", "https://github.com/encode/httpx.git"),
    ("more_itertools", "https://github.com/more-itertools/more-itertools.git"),
    ("toolz", "https://github.com/pytoolz/toolz.git"),
]

SAFE_BUILTINS = {
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "frozenset", "int", "len", "list", "map", "max", "min", "range",
    "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip",
    "True", "False", "None", "isinstance", "ord", "chr", "next", "iter",
}
BUGFIX_KW = ("fix", "bug", "error", "wrong", "crash", "fail", "edge", "issue", "incorrect", "off-by", "empty", "zero", "negative")
BAN_REPOS = ("quix", "humaneval", "mbpp", "leetcode", "codeforces", "hackerrank", "exercism", "kata", "algorithm")


def _run_git(cwd: Path | None, args: list[str], timeout_s: int = 45) -> tuple[int, str]:
    try:
        p = subprocess.run(
            ["git", *args], cwd=str(cwd) if cwd else None,
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=timeout_s,
        )
        return p.returncode, p.stdout
    except Exception:
        return 1, ""


def _coletar_pares_git() -> list[tuple[str, str, str]]:
    if not shutil.which("git"):
        return []
    REPOS_CACHE.mkdir(parents=True, exist_ok=True)
    pares = []
    for nome, url in REPOS_ALVO:
        rdir = REPOS_CACHE / nome
        if not rdir.exists():
            print(f"[Miner] Clonando shallow `{nome}`...", flush=True)
            rc, _ = _run_git(None, ["clone", "--depth=600", "--single-branch", url, str(rdir)], timeout_s=60)
            if rc != 0:
                continue
        rc, log_out = _run_git(rdir, ["log", "-n", "600", "--no-merges", "--pretty=format:%H|||%s"])
        if rc != 0:
            continue
        cands = []
        for line in log_out.splitlines():
            if "|||" not in line:
                continue
            h, msg = line.split("|||", 1)
            if any(k in msg.lower() for k in BUGFIX_KW):
                cands.append(h.strip())
        print(f"[Miner] `{nome}`: {len(cands)} commits bug-fix...", flush=True)
        for h in cands[:160]:
            rc_f, files_out = _run_git(rdir, ["diff-tree", "--no-commit-id", "--name-only", "-r", h], timeout_s=10)
            if rc_f != 0:
                continue
            py_files = [f.strip() for f in files_out.splitlines() if f.strip().endswith(".py") and "test" not in f.lower() and "doc" not in f.lower()]
            if not (1 <= len(py_files) <= 2):
                continue
            for fp in py_files:
                rc1, bef = _run_git(rdir, ["show", f"{h}^:{fp}"], timeout_s=10)
                rc2, aft = _run_git(rdir, ["show", f"{h}:{fp}"], timeout_s=10)
                if rc1 == 0 and rc2 == 0 and bef != aft and len(bef) < 90_000 and len(aft) < 90_000:
                    pares.append((nome, bef, aft))
    return pares


def _coletar_pares_commitpack(max_rows: int = 4500, max_pares: int = 1200) -> list[tuple[str, str, str]]:
    try:
        from datasets import load_dataset
    except ImportError:
        return []
    print(f"[Miner] Streaming ate {max_rows} commits de `bigcode/commitpackft` (python)...", flush=True)
    pares = []
    try:
        ds = load_dataset("bigcode/commitpackft", "python", split="train", streaming=True)
        for idx, row in enumerate(ds):
            if idx >= max_rows or len(pares) >= max_pares:
                break
            subj = str(row.get("subject", "") or "")
            repo = str(row.get("repos", "") or "")
            old_c = str(row.get("old_contents", "") or "")
            new_c = str(row.get("new_contents", "") or "")
            meta_low = (subj + " " + repo + " " + str(row.get("old_file", ""))).lower()
            if any(b in meta_low for b in BAN_REPOS):
                continue
            if old_c != new_c and 20 < len(old_c) < 30_000 and 20 < len(new_c) < 30_000:
                pares.append((f"cp:{repo.split(',')[0][:20]}", old_c, new_c))
    except Exception as exc:
        print(f"[Miner] Aviso commitpackft: {exc}")
    return pares


def _normalizar_ctx_load(node: ast.AST) -> ast.AST:
    cp = copy.deepcopy(node)
    for sub in ast.walk(cp):
        if isinstance(sub, (ast.Name, ast.Attribute, ast.Subscript)) and hasattr(sub, "ctx"):
            sub.ctx = ast.Load()
    return cp


def _subnos_expr_validos(node: ast.AST) -> list[ast.AST]:
    out = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and sub.id not in SAFE_BUILTINS and not sub.id.startswith("__"):
            out.append(sub)
        elif isinstance(sub, (ast.Attribute, ast.Subscript)):
            out.append(sub)
    return out


def _tem_lixo_especifico(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Raise, ast.Assert, ast.Import, ast.ImportFrom)):
            return True
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if len(sub.value) > 6 or "\n" in sub.value or "http" in sub.value:
                return True
        if isinstance(sub, ast.Dict) and len(sub.keys) > 2:
            return True
    return False


def _abstrair_par_ast(na: ast.AST, nb: ast.AST) -> tuple[str, str, int] | None:
    if _tem_lixo_especifico(na) or _tem_lixo_especifico(nb):
        return None
    if sum(1 for _ in ast.walk(na)) > 16 or sum(1 for _ in ast.walk(nb)) > 16:
        return None

    na_cp, nb_cp = copy.deepcopy(na), copy.deepcopy(nb)
    dumps_a = {ast.dump(_normalizar_ctx_load(s), include_attributes=False): s for s in _subnos_expr_validos(na_cp)}
    dumps_b = {ast.dump(_normalizar_ctx_load(s), include_attributes=False) for s in _subnos_expr_validos(nb_cp)}
    root_da = ast.dump(_normalizar_ctx_load(na_cp), include_attributes=False)
    comuns = [d for d in dumps_a if d in dumps_b and d != root_da]
    if not comuns:
        return None
    comuns.sort(key=len, reverse=True)
    hole_map = {d: f"__HOLE_{i}__" for i, d in enumerate(comuns)}

    class SubstA(ast.NodeTransformer):
        def __init__(self):
            self.usados = {}
        def _chk(self, node):
            d = ast.dump(_normalizar_ctx_load(node), include_attributes=False)
            if d in hole_map:
                if d not in self.usados:
                    self.usados[d] = f"__HOLE_{len(self.usados)}__"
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
    ast.fix_missing_locations(ta)
    ast.fix_missing_locations(tb)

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


def _coletar_pares_stmts_recursivo(body_a: list, body_b: list, out: list):
    sa = [ast.dump(s, include_attributes=False) for s in body_a]
    sb = [ast.dump(s, include_attributes=False) for s in body_b]
    sm = difflib.SequenceMatcher(None, sa, sb)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and (i2 - i1) == 1 and (j2 - j1) == 1:
            xa, xb = body_a[i1], body_b[j1]
            if type(xa) is type(xb) and isinstance(xa, (ast.If, ast.For, ast.While, ast.With)):
                # Se a cabeca (test/iter) for igual, desce dentro do bloco
                head_a = ast.dump(getattr(xa, "test", getattr(xa, "iter", xa)), include_attributes=False)
                head_b = ast.dump(getattr(xb, "test", getattr(xb, "iter", xb)), include_attributes=False)
                if head_a == head_b:
                    _coletar_pares_stmts_recursivo(xa.body, xb.body, out)
                    if hasattr(xa, "orelse") and hasattr(xb, "orelse"):
                        _coletar_pares_stmts_recursivo(xa.orelse, xb.orelse, out)
                    continue
            out.append((xa, xb))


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


def minerar_templates():
    pares = _coletar_pares_git() + _coletar_pares_commitpack(max_rows=4500, max_pares=1200)
    print(f"[Miner] Total de arquivos-commit coletados: {len(pares)}", flush=True)

    stats = defaultdict(lambda: {"count": 0, "repos": set(), "holes": 0, "exemplos": []})

    for repo, bef, aft in pares:
        try:
            ta, tb = ast.parse(bef), ast.parse(aft)
        except SyntaxError:
            continue
        funcs_a = {n.name: n for n in ast.walk(ta) if isinstance(n, ast.FunctionDef)}
        funcs_b = {n.name: n for n in ast.walk(tb) if isinstance(n, ast.FunctionDef)}

        for fn_name, fa in funcs_a.items():
            fb = funcs_b.get(fn_name)
            if fb is None:
                continue
            pares_stmt = []
            _coletar_pares_stmts_recursivo(fa.body, fb.body, pares_stmt)
            if not (1 <= len(pares_stmt) <= 3):
                continue
            for stmt_a, stmt_b in pares_stmt:
                if isinstance(stmt_a, ast.Expr) and isinstance(stmt_a.value, ast.Constant):
                    continue
                ma, mb = _extrair_menor_diferenca(stmt_a, stmt_b)
                res = _abstrair_par_ast(ma, mb)
                if res is None:
                    continue
                pa, pb, nh = res
                st = stats[(pa, pb)]
                st["count"] += 1
                st["repos"].add(repo)
                st["holes"] = nh
                if len(st["exemplos"]) < 2:
                    st["exemplos"].append(f"{repo}: {ast.unparse(ma).strip()} -> {ast.unparse(mb).strip()}")

    templates = [
        {"before": pa, "after": pb, "count": info["count"], "repos": sorted(info["repos"]), "holes": info["holes"], "exemplos": info["exemplos"]}
        for (pa, pb), info in stats.items()
    ]
    templates.sort(key=lambda x: (len(x["repos"]), x["count"]), reverse=True)
    OUT_DB.write_text(json.dumps(templates, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 115)
    print(f"MINERACAO v2 CONCLUIDA: {len(templates)} templates AST unicos salvos em `{OUT_DB}`")
    print("=" * 115)
    print("TOP 30 OPERADORES AST APRENDIDOS AUTONOMAMENTE DE COMMITS REAIS:")
    for i, t in enumerate(templates[:30], 1):
        print(f"{i:2d}. [hits={t['count']:2d} | repos={len(t['repos'])}]  `{t['before']}`  ==>  `{t['after']}`")
    print("=" * 115)


if __name__ == "__main__":
    minerar_templates()