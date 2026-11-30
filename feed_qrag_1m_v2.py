# -*- coding: utf-8 -*-
"""
PILAR B: ALIMENTADOR Q-RAG 1M v2 (1.000 COMMITS PYTHON-BUGS + HUMANEVALFIX + TEMPLATES DE INSERÇÃO)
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
PB_CACHE_1K = CACHE_DIR / "python_bugs_1k.jsonl"
QRAG_CACHE_V2 = Path("_mea_qrag_repair_cache_v2")


class _ExecTimeout(BaseException):
    pass


def carregar_humanevalfix() -> list[dict]:
    if HE_CACHE.exists() and HE_CACHE.stat().st_size > 10_000:
        return [json.loads(ln) for ln in HE_CACHE.read_text(encoding="utf-8").splitlines() if ln.strip()]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        for offset in (0, 100):
            url = f"https://datasets-server.huggingface.co/rows?dataset=bigcode%2Fhumanevalpack&config=python&split=test&offset={offset}&length=100"
            r = client.get(url)
            if r.status_code == 200:
                rows.extend(it["row"] for it in r.json().get("rows", []))
    if rows:
        HE_CACHE.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
    return rows


def carregar_python_bugs_1k() -> list[dict]:
    if PB_CACHE_1K.exists() and PB_CACHE_1K.stat().st_size > 20_000:
        return [json.loads(ln) for ln in PB_CACHE_1K.read_text(encoding="utf-8").splitlines() if ln.strip()]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    print("⬇️  Baixando 1.000 commits reais (`Muennighoff/python-bugs`) ...", flush=True)
    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        for offset in range(0, 1000, 100):
            url = f"https://datasets-server.huggingface.co/rows?dataset=Muennighoff%2Fpython-bugs&config=default&split=train&offset={offset}&length=100"
            r = client.get(url)
            if r.status_code != 200:
                break
            batch = [it["row"] for it in r.json().get("rows", [])]
            if not batch:
                break
            rows.extend(batch)
    if rows:
        PB_CACHE_1K.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
        print(f"✅ Salvos {len(rows)} commits em `{PB_CACHE_1K}`.")
    return rows


def extrair_tokens_ast(codigo: str, sintoma: str) -> str:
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
            toks.append("ast_tuple_subscript" if isinstance(n.slice, ast.Tuple) else ("ast_slice" if isinstance(n.slice, ast.Slice) else "ast_subscript"))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in funcs:
                toks.append("ast_recursion")
            elif n.func.id in ("min", "max", "any", "all"):
                toks.append(f"ast_builtin_{n.func.id}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("append", "extend", "pop", "add"):
            toks.append(f"ast_method_{n.func.attr}")
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            toks.append("ast_generator")
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:16])


def diagnosticar_sintoma_he(buggy_code: str, row: dict) -> str:
    test_code, entry = row.get("test", ""), row.get("entry_point", "")
    if test_code and entry:
        ns, deadline, ticks = {}, time.perf_counter() + 0.35, 0

        def tracer(frame, event, arg):
            nonlocal ticks
            if event in ("call", "line"):
                ticks += 1
                if ticks & 1023 == 0 and time.perf_counter() > deadline:
                    raise _ExecTimeout()
            return tracer

        try:
            sys.settrace(tracer)
            exec(compile(buggy_code, "<he>", "exec"), ns)
            exec(compile(test_code, "<het>", "exec"), ns)
            if "check" in ns and entry in ns:
                ns["check"](ns[entry])
        except _ExecTimeout:
            return "TIMEOUT"
        except AssertionError as exc:
            msg = str(exc).splitlines()[0] if str(exc) else ""
            return "BOOL_FLIP" if ("False" in msg or "True" in msg) else "ASSERT_OTHER"
        except Exception:
            return "RUNTIME_EXC"
        finally:
            sys.settrace(None)
    return "ASSERT_OTHER"


def classificar_insercao_ast(linha_nova: str) -> str:
    try:
        mod = ast.parse(linha_nova.strip())
    except SyntaxError:
        return "ins:other"
    if not mod.body:
        return "ins:other"
    st = mod.body[0]
    if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(st.value.func, ast.Attribute):
        if st.value.func.attr == "add":
            return "plast:set_add"
        if st.value.func.attr in ("append", "extend"):
            return "plast:post_loop_flush"
    if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) and isinstance(st.value, ast.Name):
        return "plast:chain_assign"
    if isinstance(st, ast.If):
        return "ins:if_guard"
    if isinstance(st, ast.Return):
        return "ins:return_stmt"
    return "ins:stmt"


def extrair_regra_ast_diff(buggy_code: str, fixed_code: str) -> str | None:
    try:
        ta = ast.parse(buggy_code)
        tb = ast.parse(fixed_code)
    except SyntaxError:
        return None
    diffs = []

    def cmp_nodes(a, b, in_enum_iter=False, in_for_iter=False):
        if len(diffs) > 1:
            return False
        if type(a) is not type(b):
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
            if isinstance(b, ast.Call) and isinstance(b.func, ast.Name) and b.func.id in ("max", "min") and len(b.args) == 2:
                if ast.dump(a) == ast.dump(b.args[1]):
                    diffs.append(f"assign:wrap_{b.func.id}")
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
                    if len(diffs) == 1 and diffs[0].startswith("call_arg:"):
                        continue
            if isinstance(a, ast.Constant) and field == "value" and (type(va) is not type(vb) or va != vb):
                if (type(va) is bool and type(vb) is bool) or (type(va) is int and type(vb) is int and va in (0, 1) and vb in (0, 1)):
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


def extrair_commit_python_bugs_v2(texto: str) -> tuple[str, str, str | None] | None:
    m_bef = re.search(r"<BEF>\s*([\s\S]*?)\s*<MSG>", texto)
    m_dff = re.search(r"<DFF>\s*([\s\S]*)$", texto)
    if not m_bef or not m_dff:
        return None
    bef = m_bef.group(1).strip()
    dff = m_dff.group(1).strip()

    rem = [ln[1:] for ln in dff.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    add = [ln[1:] for ln in dff.splitlines() if ln.startswith("+") and not ln.startswith("+++")]

    # Caso 1: substituição 1x1
    if len(rem) == 1 and len(add) == 1:
        o, n = rem[0].strip(), add[0].strip()
        if o and n and o in bef:
            aft = bef.replace(o, n, 1)
            return bef, aft, extrair_regra_ast_diff(bef, aft)

    # Caso 2: inserção pura de 1 linha (Pilar B!)
    if len(rem) == 0 and len(add) == 1:
        nova_ln = add[0]
        if nova_ln.strip():
            regra_ins = classificar_insercao_ast(nova_ln)
            return bef, bef, regra_ins
    return None


def main():
    he_rows = carregar_humanevalfix()
    pb_rows = carregar_python_bugs_1k()

    itens_qrag = []
    rule_counts = Counter()
    insercoes = 0

    for idx, row in enumerate(he_rows):
        decl = row.get("declaration", "")
        buggy, fixed = decl + row.get("buggy_solution", ""), decl + row.get("canonical_solution", "")
        try:
            ast.parse(buggy); ast.parse(fixed)
        except SyntaxError:
            prompt = row.get("prompt", "")
            buggy, fixed = prompt + row.get("buggy_solution", ""), prompt + row.get("canonical_solution", "")
        regra = extrair_regra_ast_diff(buggy, fixed)
        if regra:
            sintoma = diagnosticar_sintoma_he(buggy, row)
            rule_counts[regra] += 1
            itens_qrag.append((f"he_{idx:03d}_{regra}", f"{extrair_tokens_ast(buggy, sintoma)} ||RULE={regra}||", "ast_fix"))

    pb_ok = 0
    for idx, row in enumerate(pb_rows):
        txt = row.get("text") or next((str(v) for v in row.values() if isinstance(v, str) and "<BEF>" in v), "")
        res = extrair_commit_python_bugs_v2(txt)
        if not res:
            continue
        bef, _, regra = res
        if not regra:
            continue
        pb_ok += 1
        if regra.startswith(("plast:", "ins:")):
            insercoes += 1
        rule_counts[regra] += 1
        itens_qrag.append((f"pb_{idx:04d}_{regra}", f"{extrair_tokens_ast(bef, 'ASSERT_OTHER')} ||RULE={regra}||", "ast_fix"))

    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag.warmup()
    if itens_qrag:
        qrag.remember_batch(itens_qrag, auto_save=False)

    QRAG_CACHE_V2.mkdir(parents=True, exist_ok=True)
    qrag.save_snapshot(str(QRAG_CACHE_V2), mtimes={"total": float(len(itens_qrag))})
    (QRAG_CACHE_V2 / "meta_regras.json").write_text(
        json.dumps({"regras": dict(rule_counts.most_common()), "insercoes": insercoes, "total": len(itens_qrag)}, indent=2),
        encoding="utf-8",
    )

    print("=" * 95)
    print(f"⛏️  PILAR B CONCLUÍDO: {len(itens_qrag)} padrões indexados ({pb_ok} de commits reais, {insercoes} de INSERÇÃO!)")
    print(f"✨ Top-15 regras mineradas ({len(rule_counts)} únicas):")
    for r, q in rule_counts.most_common(15):
        print(f"   • {r:<28} : {q}x")
    print(f"💾 Snapshot salvo em `{QRAG_CACHE_V2}`!")
    print("=" * 95)


if __name__ == "__main__":
    main()