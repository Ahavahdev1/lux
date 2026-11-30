# -*- coding: utf-8 -*-
"""
ALIMENTADOR Q-RAG 1M + MINERADOR AST (ZERO-LLM)
• Baixa bugs Python externos (`bigcode/humanevalpack` + amostra `Muennighoff/python-bugs`)
• Extrai tokens estruturais da AST (com `_` para passar intacto no `_stem_pt` do qrag_1m)
• Indexa no `QuantumFractalMemory1M` e salva snapshot em `_mea_qrag_repair_cache`
"""

import ast
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
from mea import QuantumFractalMemory1M

CACHE_DIR = Path("_datasets_cache")
HE_CACHE = CACHE_DIR / "humanevalfix_python.jsonl"
PB_CACHE = CACHE_DIR / "python_bugs_sample.jsonl"
QRAG_CACHE_DIR = Path("_mea_qrag_repair_cache")


class _ExecTimeout(BaseException):
    pass


def baixar_humanevalfix() -> list[dict]:
    if HE_CACHE.exists() and HE_CACHE.stat().st_size > 10_000:
        return [json.loads(ln) for ln in HE_CACHE.read_text(encoding="utf-8").splitlines() if ln.strip()]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        # 1. HuggingFace Datasets Server API (estável para datasets parquet/nao-gated)
        try:
            print("⬇️  Baixando HumanEvalFix (164 bugs Python) via datasets-server.huggingface.co ...", flush=True)
            for offset in (0, 100):
                url = f"https://datasets-server.huggingface.co/rows?dataset=bigcode%2Fhumanevalpack&config=python&split=test&offset={offset}&length=100"
                r = client.get(url)
                if r.status_code == 200:
                    for item in r.json().get("rows", []):
                        rows.append(item["row"])
        except Exception as e:
            print(f"   ⚠️ Falha Datasets Server: {e}")

        # 2. Fallback GitHub raw (bigcode-project/octopack)
        if not rows:
            try:
                gh = "https://raw.githubusercontent.com/bigcode-project/octopack/main/evaluation/create/humaneval-x/data/python/data/humanevalpack.jsonl"
                print(f"⬇️  Tentando fallback GitHub: {gh} ...", flush=True)
                r = client.get(gh)
                if r.status_code == 200 and len(r.text) > 10_000:
                    rows = [json.loads(ln) for ln in r.text.splitlines() if ln.strip()]
            except Exception as e:
                print(f"   ⚠️ Falha GitHub: {e}")

    if rows:
        HE_CACHE.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
        print(f"✅ HumanEvalFix salvo: {len(rows)} problemas em `{HE_CACHE}`.")
    return rows


def baixar_python_bugs_amostra(limite: int = 300) -> list[dict]:
    if PB_CACHE.exists() and PB_CACHE.stat().st_size > 5_000:
        return [json.loads(ln) for ln in PB_CACHE.read_text(encoding="utf-8").splitlines() if ln.strip()]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    try:
        print(f"⬇️  Baixando amostra de commits reais (`Muennighoff/python-bugs`, até {limite} linhas) ...", flush=True)
        with httpx.Client(follow_redirects=True, timeout=30.0) as client:
            for offset in range(0, limite, 100):
                url = f"https://datasets-server.huggingface.co/rows?dataset=Muennighoff%2Fpython-bugs&config=default&split=train&offset={offset}&length=100"
                r = client.get(url)
                if r.status_code != 200:
                    break
                batch = [it["row"] for it in r.json().get("rows", [])]
                if not batch:
                    break
                rows.extend(batch)
    except Exception as e:
        print(f"   ⚠️ Aviso python-bugs (opcional): {e}")

    if rows:
        PB_CACHE.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
        print(f"✅ Muennighoff/python-bugs salvo: {len(rows)} commits em `{PB_CACHE}`.")
    return rows


def extrair_tokens_ast(codigo: str, sintoma: str) -> str:
    """Gera tokens estruturais com `_` para o SimHash/IDF do QuantumFractalMemory1M."""
    toks = [f"err_{sintoma.lower()}", f"err_{sintoma.lower()}"]
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return " ".join(toks)

    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for n in ast.walk(tree):
        if isinstance(n, ast.While):
            toks.append("ast_while_loop")
            if isinstance(n.test, ast.Constant) and n.test.value is True:
                toks.append("ast_while_true")
        elif isinstance(n, ast.For):
            toks.append("ast_for_loop")
            if isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "enumerate":
                toks.append("ast_for_enumerate")
            elif isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "range":
                toks.append("ast_for_range")
        elif isinstance(n, ast.If):
            toks.append("ast_if_branch")
        elif isinstance(n, ast.Compare) and len(n.ops) == 1:
            toks.append(f"ast_cmp_{type(n.ops[0]).__name__.lower()}")
        elif isinstance(n, ast.BinOp):
            toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.AugAssign):
            toks.append(f"ast_aug_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.BoolOp):
            toks.append(f"ast_bool_{type(n.op).__name__.lower()}")
        elif isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, bool):
            toks.append("ast_return_bool")
        elif isinstance(n, ast.Subscript):
            if isinstance(n.slice, ast.Tuple):
                toks.append("ast_tuple_subscript")
            elif isinstance(n.slice, ast.Slice):
                toks.append("ast_slice")
            else:
                toks.append("ast_subscript")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in funcs:
                toks.append("ast_recursion")
            elif n.func.id in ("min", "max", "any", "all"):
                toks.append(f"ast_builtin_{n.func.id}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr in ("append", "extend", "pop"):
                toks.append(f"ast_method_{n.func.attr}")
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            toks.append("ast_generator")

    # Mantém compacto (~14 tokens únicos) para maximizar cov_doc >= 0.24 no qrag_1m
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:16])


def diagnosticar_sintoma_humaneval(buggy_code: str, row: dict) -> str:
    test_code = row.get("test", "")
    entry = row.get("entry_point", "")
    sintoma_meta = str(row.get("failure_symptoms", "")).lower()

    if test_code and entry:
        ns: dict = {}
        deadline = time.perf_counter() + 0.35
        ticks = 0

        def tracer(frame, event, arg):
            nonlocal ticks
            if event in ("call", "line"):
                ticks += 1
                if ticks & 1023 == 0 and time.perf_counter() > deadline:
                    raise _ExecTimeout()
            return tracer

        try:
            sys.settrace(tracer)
            exec(compile(buggy_code, "<he_buggy>", "exec"), ns)
            exec(compile(test_code, "<he_test>", "exec"), ns)
            if "check" in ns and entry in ns:
                ns["check"](ns[entry])
        except _ExecTimeout:
            return "TIMEOUT"
        except AssertionError as exc:
            msg = str(exc).splitlines()[0] if str(exc) else ""
            if "False" in msg or "True" in msg:
                return "BOOL_FLIP"
            return "ASSERT_OTHER"
        except Exception as exc:
            if type(exc).__name__ in ("IndexError", "KeyError", "TypeError", "AttributeError", "ZeroDivisionError", "ValueError", "RecursionError"):
                return "RUNTIME_EXC"
        finally:
            sys.settrace(None)

    if "infinite" in sintoma_meta or "timeout" in sintoma_meta:
        return "TIMEOUT"
    if "error" in sintoma_meta or "crash" in sintoma_meta:
        return "RUNTIME_EXC"
    return "ASSERT_OTHER"


def extrair_regra_ast_diff(buggy_code: str, fixed_code: str) -> str | None:
    try:
        ta = ast.parse(buggy_code)
        tb = ast.parse(fixed_code)
    except SyntaxError:
        return None

    diffs: list[str] = []

    def cmp_nodes(a, b, in_enum_iter: bool = False, in_for_iter: bool = False) -> bool:
        if len(diffs) > 1:
            return False

        if type(a) is not type(b):
            if isinstance(a, ast.Yield) and isinstance(b, ast.YieldFrom):
                diffs.append("stmt:Yield->YieldFrom")
                return True
            if isinstance(a, ast.UnaryOp) and isinstance(a.op, ast.Not) and ast.dump(a.operand) == ast.dump(b):
                diffs.append("unary:remove_not")
                return True
            if isinstance(b, ast.UnaryOp) and isinstance(b.op, ast.Not) and ast.dump(a) == ast.dump(b.operand):
                diffs.append("unary:add_not")
                return True
            if isinstance(a, ast.Constant) and isinstance(a.value, bool) and isinstance(b, ast.Compare):
                if len(b.ops) == 1 and isinstance(b.ops[0], ast.Eq) and len(b.comparators) == 1 and isinstance(b.comparators[0], ast.Constant) and b.comparators[0].value == 0:
                    diffs.append("ret:var_eq_0")
                    return True
            if isinstance(a, ast.Constant) and a.value is True and isinstance(b, ast.Name):
                diffs.append("while:cond_var")
                return True
            if in_for_iter and isinstance(a, ast.Name) and isinstance(b, ast.Subscript) and isinstance(b.value, ast.Name) and b.value.id == a.id and isinstance(b.slice, ast.Slice):
                diffs.append("for:slice_from_arg")
                return True
            if isinstance(a, ast.Name) and isinstance(b, ast.BinOp) and isinstance(b.left, ast.Name) and b.left.id == a.id and isinstance(b.right, ast.Constant) and b.right.value == 1:
                if isinstance(b.op, ast.Add):
                    diffs.append("assign:var+1")
                    return True
                if isinstance(b.op, ast.Sub):
                    diffs.append("assign:var-1")
                    return True
            if isinstance(a, ast.BinOp) and isinstance(a.left, ast.Name) and isinstance(b, ast.Name) and a.left.id == b.id and isinstance(a.right, ast.Constant) and a.right.value == 1:
                diffs.append("assign:strip1")
                return True
            return False

        if isinstance(a, list):
            if len(a) != len(b):
                return False
            return all(cmp_nodes(x, y, in_enum_iter, in_for_iter) for x, y in zip(a, b))

        if not isinstance(a, ast.AST):
            return type(a) is type(b) and a == b

        eh_enum = isinstance(a, ast.For) and isinstance(a.iter, ast.Call) and isinstance(a.iter.func, ast.Name) and a.iter.func.id == "enumerate"

        if isinstance(a, ast.BinOp) and type(a.op) is type(b.op) and ast.dump(a.left) == ast.dump(b.right) and ast.dump(a.right) == ast.dump(b.left):
            diffs.append("bin:swap_operands")
            return True

        if isinstance(a, ast.Compare) and len(a.ops) == 1 and len(b.ops) == 1 and isinstance(a.ops[0], ast.Eq) and isinstance(b.ops[0], ast.LtE):
            if ast.dump(a.left) == ast.dump(b.left) and len(a.comparators) == 1 and len(b.comparators) == 1:
                if isinstance(a.comparators[0], ast.Constant) and a.comparators[0].value == 0 and isinstance(b.comparators[0], ast.Constant) and b.comparators[0].value == 1:
                    diffs.append("cmp:eq0_to_le1")
                    return True

        for field, va in ast.iter_fields(a):
            vb = getattr(b, field)
            if isinstance(a, ast.Compare) and field == "ops" and len(va) == 1 and len(vb) == 1 and type(va[0]) is not type(vb[0]):
                diffs.append(f"cmp:{type(va[0]).__name__}->{type(vb[0]).__name__}")
                continue
            if isinstance(a, ast.BinOp) and field == "op" and type(va) is not type(vb):
                diffs.append(f"bin:{type(va).__name__}->{type(vb).__name__}")
                continue
            if isinstance(a, ast.AugAssign) and field == "op" and type(va) is not type(vb):
                diffs.append(f"aug:{type(va).__name__}->{type(vb).__name__}")
                continue
            if isinstance(a, ast.BoolOp) and field == "op" and type(va) is not type(vb):
                diffs.append(f"bool:{type(va).__name__}->{type(vb).__name__}")
                continue
            if isinstance(a, ast.Attribute) and field == "attr" and va != vb:
                diffs.append(f"tpl_method:{va}->{vb}")
                continue
            if isinstance(a, ast.Call) and field == "func" and isinstance(va, ast.Name) and isinstance(vb, ast.Name) and va.id != vb.id:
                diffs.append(f"call:{va.id}->{vb.id}")
                continue
            if isinstance(a, ast.Call) and field == "args":
                if isinstance(a.func, ast.Attribute) and a.func.attr == "pop" and len(va) == 0 and len(vb) == 1 and isinstance(vb[0], ast.Constant) and vb[0].value == 0:
                    diffs.append("tpl:pop_to_pop0")
                    continue
                if len(va) == len(vb) and len(va) >= 2 and all(ast.dump(x) == ast.dump(y) for x, y in zip(sorted(va, key=ast.dump), sorted(vb, key=ast.dump))) and [ast.dump(x) for x in va] != [ast.dump(y) for y in vb]:
                    diffs.append("call_arg:swap")
                    continue
                if len(va) == len(vb):
                    for xa, xb in zip(va, vb):
                        if ast.dump(xa) != ast.dump(xb):
                            if isinstance(xa, ast.Name) and isinstance(xb, ast.BinOp) and isinstance(xb.left, ast.Name) and xb.left.id == xa.id and isinstance(xb.right, ast.Constant) and xb.right.value == 1:
                                diffs.append("call_arg:+1" if isinstance(xb.op, ast.Add) else "call_arg:-1")
                                break
                            if isinstance(xa, ast.BinOp) and isinstance(xb, ast.Name) and isinstance(xa.left, ast.Name) and xa.left.id == xb.id and isinstance(xa.right, ast.Constant) and xa.right.value == 1:
                                diffs.append("call_arg:strip1")
                                break
                    if len(diffs) == 1 and diffs[0].startswith("call_arg:"):
                        continue
            if isinstance(a, ast.Constant) and field == "value" and (type(va) is not type(vb) or va != vb):
                if type(va) is bool and type(vb) is bool:
                    diffs.append(f"const:{va}->{vb}")
                    continue
                if type(va) is int and type(vb) is int and va in (0, 1) and vb in (0, 1):
                    diffs.append(f"const:{va}->{vb}")
                    continue
                return False
            if isinstance(a, ast.Name) and field == "id" and va != vb:
                diffs.append("tpl:for_enum_var_swap" if in_enum_iter else "var:swap")
                continue

            if not cmp_nodes(va, vb, eh_enum and field == "iter", isinstance(a, ast.For) and field == "iter"):
                return False

        return len(diffs) <= 1

    if cmp_nodes(ta, tb) and len(diffs) == 1:
        return diffs[0]
    return None


def extrair_par_python_bugs(texto: str) -> tuple[str, str] | None:
    """Extrai (before, after) simples de commits no formato `<BEF> ... <MSG> ... <DFF> ...`."""
    m_bef = re.search(r"<BEF>\s*([\s\S]*?)\s*<MSG>", texto)
    m_dff = re.search(r"<DFF>\s*([\s\S]*)$", texto)
    if not m_bef or not m_dff:
        return None
    bef = m_bef.group(1).strip()
    dff = m_dff.group(1).strip()

    # Reconstrói substituições simples de 1 linha (- old / + new)
    linhas_rem = [ln[1:] for ln in dff.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    linhas_add = [ln[1:] for ln in dff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    if len(linhas_rem) != 1 or len(linhas_add) != 1:
        return None
    old_ln = linhas_rem[0].strip()
    new_ln = linhas_add[0].strip()
    if not old_ln or not new_ln or old_ln not in bef:
        return None
    aft = bef.replace(old_ln, new_ln, 1)
    return bef, aft


def main():
    he_rows = baixar_humanevalfix()
    pb_rows = baixar_python_bugs_amostra(limite=300)

    itens_qrag: list[tuple[str, str, str]] = []
    rule_counts: Counter = Counter()
    method_swaps: list[list[str]] = []

    print("=" * 100)
    print("⛏️  MINERANDO AST DIFFS EXTERNOS PARA INDEXAR NO QUANTUM FRACTAL MEMORY 1M (QRAG)")
    print("=" * 100, flush=True)

    # 1. HumanEvalFix (164 problemas limpos com testes)
    for idx, row in enumerate(he_rows):
        decl = row.get("declaration", "")
        buggy = decl + row.get("buggy_solution", "")
        fixed = decl + row.get("canonical_solution", "")
        try:
            ast.parse(buggy)
            ast.parse(fixed)
        except SyntaxError:
            prompt = row.get("prompt", "")
            buggy = prompt + row.get("buggy_solution", "")
            fixed = prompt + row.get("canonical_solution", "")

        regra = extrair_regra_ast_diff(buggy, fixed)
        if not regra:
            continue
        sintoma = diagnosticar_sintoma_humaneval(buggy, row)
        toks = extrair_tokens_ast(buggy, sintoma)
        rule_counts[regra] += 1
        if regra.startswith("tpl_method:"):
            de, para = regra.replace("tpl_method:", "", 1).split("->", 1)
            if [de, para] not in method_swaps:
                method_swaps.append([de, para])
        itens_qrag.append((f"he_{idx:03d}_{regra}", f"{toks} ||RULE={regra}||", "ast_fix"))

    # 2. Amostra Muennighoff/python-bugs (commits reais do GitHub)
    pb_ok = 0
    for idx, row in enumerate(pb_rows):
        txt = row.get("text") or next((str(v) for v in row.values() if isinstance(v, str) and "<BEF>" in v), "")
        par = extrair_par_python_bugs(txt)
        if not par:
            continue
        bef, aft = par
        regra = extrair_regra_ast_diff(bef, aft)
        if not regra:
            continue
        pb_ok += 1
        toks = extrair_tokens_ast(bef, "ASSERT_OTHER")
        rule_counts[regra] += 1
        if regra.startswith("tpl_method:"):
            de, para = regra.replace("tpl_method:", "", 1).split("->", 1)
            if [de, para] not in method_swaps:
                method_swaps.append([de, para])
        itens_qrag.append((f"pb_{idx:04d}_{regra}", f"{toks} ||RULE={regra}||", "ast_fix"))

    print(f"📦 Minerados: {len(itens_qrag)} padrões (HumanEvalFix + {pb_ok} commits reais python-bugs)")
    print(f"✨ Regras únicas descobertas ({len(rule_counts)}):")
    for r, q in rule_counts.most_common():
        print(f"   • {r:<28} : {q}x")

    # Indexa direto no QuantumFractalMemory1M e salva snapshot!
    t0 = time.perf_counter()
    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag.warmup()
    if itens_qrag:
        qrag.remember_batch(itens_qrag, auto_save=False)

    QRAG_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    qrag.save_snapshot(str(QRAG_CACHE_DIR), mtimes={"he": float(len(he_rows)), "pb": float(pb_ok)})

    meta = {
        "regras_mineradas": dict(rule_counts.most_common()),
        "method_swaps": method_swaps,
        "total_itens_qrag": len(itens_qrag),
    }
    (QRAG_CACHE_DIR / "meta_regras.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    ms = round((time.perf_counter() - t0) * 1000, 2)
    print(f"\n⚡ Indexado no QuantumFractalMemory1M + snapshot salvo em `{QRAG_CACHE_DIR}` em {ms} ms!")


if __name__ == "__main__":
    main()