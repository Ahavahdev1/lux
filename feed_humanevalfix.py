# -*- coding: utf-8 -*-
"""
ALIMENTADOR EXTERNO ZERO-LLM — MINERADOR AST NO HUMANEVALFIX (164 BUGS PYTHON)
• Baixa `bigcode/humanevalpack` (config `python`) sem tocar no QuixBugs
• Classifica o sintoma de falha real de cada bug
• Minera regras abstratas de AST Diff + vetores associativos para `mea_external_knowledge.json`
"""

import ast
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
import numpy as np

CACHE_DIR = Path("_datasets_cache")
CACHE_JSONL = CACHE_DIR / "humanevalfix_python.jsonl"
KNOWLEDGE_PATH = Path("mea_external_knowledge.json")

VOCAB_FEATURES = [
    "err:TIMEOUT", "err:OFF_BY_ONE", "err:ORDER_MISMATCH", "err:BOOL_FLIP",
    "err:STRUCT_NESTING", "err:RUNTIME_EXC", "err:ASSERT_OTHER",
    "ast:while", "ast:for", "ast:recursion", "ast:dict", "ast:set",
    "ast:listcomp", "ast:bitwise", "ast:augassign", "ast:enumerate",
    "ast:tuple_sub", "ast:return_bool", "ast:yield", "ast:slice",
]


class _ExecTimeout(BaseException):
    pass


def baixar_humanevalfix() -> list[dict]:
    if CACHE_JSONL.exists() and CACHE_JSONL.stat().st_size > 10_000:
        return [json.loads(ln) for ln in CACHE_JSONL.read_text(encoding="utf-8").splitlines() if ln.strip()]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    urls_diretas = [
        "https://huggingface.co/datasets/bigcode/humanevalpack/resolve/main/data/python/data/humanevalpack.jsonl",
        "https://huggingface.co/datasets/bigcode/humanevalpack/resolve/main/data/python/data/humanevalbugs.jsonl",
    ]

    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        for url in urls_diretas:
            try:
                print(f"⬇️  Tentando baixar HumanEvalFix de {url} ...", flush=True)
                r = client.get(url)
                if r.status_code == 200 and len(r.text) > 10_000:
                    CACHE_JSONL.write_text(r.text, encoding="utf-8")
                    rows = [json.loads(ln) for ln in r.text.splitlines() if ln.strip()]
                    print(f"✅ Baixados {len(rows)} problemas em `{CACHE_JSONL}`.")
                    return rows
            except Exception as e:
                print(f"   ⚠️ Falha na URL direta: {e}")

        # Fallback via HuggingFace Datasets Server REST API
        print("⬇️  Tentando fallback via datasets-server.huggingface.co ...", flush=True)
        rows = []
        for offset in (0, 100):
            api_url = f"https://datasets-server.huggingface.co/rows?dataset=bigcode%2Fhumanevalpack&config=python&split=test&offset={offset}&length=100"
            r = client.get(api_url)
            r.raise_for_status()
            for item in r.json().get("rows", []):
                rows.append(item["row"])
        if rows:
            CACHE_JSONL.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
            print(f"✅ Baixados {len(rows)} problemas via API em `{CACHE_JSONL}`.")
            return rows

    raise RuntimeError("Não foi possível baixar o HumanEvalFix.")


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
            nome = type(exc).__name__
            if nome in ("IndexError", "KeyError", "TypeError", "AttributeError", "ZeroDivisionError", "ValueError", "RecursionError"):
                return "RUNTIME_EXC"
        finally:
            sys.settrace(None)

    if "infinite" in sintoma_meta or "timeout" in sintoma_meta:
        return "TIMEOUT"
    if "error" in sintoma_meta or "crash" in sintoma_meta:
        return "RUNTIME_EXC"
    return "ASSERT_OTHER"


def vetorizar_contexto(codigo: str, sintoma: str) -> list[float]:
    tags = {f"err:{sintoma}"}
    try:
        tree = ast.parse(codigo)
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        for n in ast.walk(tree):
            if isinstance(n, ast.While):
                tags.add("ast:while")
            elif isinstance(n, ast.For):
                tags.add("ast:for")
                if isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "enumerate":
                    tags.add("ast:enumerate")
            elif isinstance(n, ast.Dict):
                tags.add("ast:dict")
            elif isinstance(n, ast.Set):
                tags.add("ast:set")
            elif isinstance(n, ast.ListComp):
                tags.add("ast:listcomp")
            elif isinstance(n, ast.AugAssign):
                tags.add("ast:augassign")
                if isinstance(n.op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
                    tags.add("ast:bitwise")
            elif isinstance(n, ast.BinOp) and isinstance(n.op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
                tags.add("ast:bitwise")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs:
                tags.add("ast:recursion")
            elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple):
                tags.add("ast:tuple_sub")
            elif isinstance(n, ast.Slice):
                tags.add("ast:slice")
            elif isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, bool):
                tags.add("ast:return_bool")
            elif isinstance(n, (ast.Yield, ast.YieldFrom)):
                tags.add("ast:yield")
    except SyntaxError:
        pass

    vec = np.array([1.0 if f in tags else 0.0 for f in VOCAB_FEATURES], dtype=np.float64)
    norm = np.linalg.norm(vec)
    return (vec / norm if norm > 0 else vec).tolist()


def extrair_regra_ast_diff(buggy_code: str, fixed_code: str) -> str | None:
    """Abstrai 1 diferença estrutural genérica entre código bugado e corrigido."""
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

        # Comutação a op b -> b op a
        if isinstance(a, ast.BinOp) and type(a.op) is type(b.op) and ast.dump(a.left) == ast.dump(b.right) and ast.dump(a.right) == ast.dump(b.left):
            diffs.append("bin:swap_operands")
            return True

        # Comparação == 0 -> <= 1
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
                    else:
                        pass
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
                if in_enum_iter:
                    diffs.append("tpl:for_enum_var_swap")
                else:
                    diffs.append("var:swap")
                continue

            if not cmp_nodes(va, vb, eh_enum and field == "iter", isinstance(a, ast.For) and field == "iter"):
                return False

        return len(diffs) <= 1

    if cmp_nodes(ta, tb) and len(diffs) == 1:
        return diffs[0]
    return None


def main():
    rows = baixar_humanevalfix()
    print("=" * 95)
    print(f"⛏️  ALIMENTANDO MEA COM HUMANEVALFIX ({len(rows)} BUGS EXTERNOS — ZERO CONTATO COM QUIXBUGS)")
    print("=" * 95, flush=True)

    rule_counts: Counter = Counter()
    bug_types: Counter = Counter()
    episodios: list[dict] = []
    method_swaps: list[list[str]] = []

    for row in rows:
        bug_types[row.get("bug_type", "unknown")] += 1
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
        rule_counts[regra] += 1
        episodios.append({
            "source": row.get("task_id", ""),
            "sintoma": sintoma,
            "rule_id": regra,
            "vec": vetorizar_contexto(buggy, sintoma),
        })
        if regra.startswith("tpl_method:"):
            de, para = regra.replace("tpl_method:", "", 1).split("->", 1)
            if [de, para] not in method_swaps:
                method_swaps.append([de, para])

    conhecimento = {
        "fonte": "bigcode/humanevalpack (python)",
        "total_analisados": len(rows),
        "regras_mineradas": dict(rule_counts.most_common()),
        "method_swaps": method_swaps,
        "episodios": episodios,
    }
    KNOWLEDGE_PATH.write_text(json.dumps(conhecimento, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"📊 Tipos de bug no corpus externo: {dict(bug_types)}")
    print(f"✨ Regras genéricas mineradas automaticamente ({len(rule_counts)} únicas, {len(episodios)} episódios):")
    for r, qtd in rule_counts.most_common():
        print(f"   • {r:<28} : {qtd}x")
    print(f"\n💾 Conhecimento salvo em `{KNOWLEDGE_PATH}`!")


if __name__ == "__main__":
    main()