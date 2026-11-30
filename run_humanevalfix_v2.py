# -*- coding: utf-8 -*-
"""
HELD-OUT GENERALIZATION TEST v2: HUMAN-EVAL-FIX (MOTOR COMPLETO MEA + DESTRAVAMENTO GENERICO AST)
Mantem 100% do QUBO, SBFL, Q-RAG, Beam Search e MEABugSurgeon; apenas remove bloqueios artificiais.
"""

import argparse
import ast
import copy
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

import run_quixbugs_scientific_audit as rq
import run_humanevalfix_heldout as hef

PATCHES_V2_DIR = Path("_patches_humanevalfix_v2")


def _mut_constant_gen(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    pai = ctx["parent_map"].get(id(node))
    if isinstance(node.value, bool):
        if isinstance(pai, ast.Return):
            return []
        nb = not node.value
        return [(1, idx, ln, f"const:{node.value}->{nb}", f"L{ln}: {node.value} -> {nb}", lambda n, v=nb: setattr(n, "value", v))]
    if type(node.value) is int and node.value in (0, 1, 2):
        if isinstance(pai, ast.Expr):
            return []
        if node.value in (0, 1):
            ni = 1 - node.value
            tier = 1 if isinstance(pai, (ast.Assign, ast.AugAssign, ast.Tuple)) else 2
            return [(tier, idx, ln, f"const:{node.value}->{ni}", f"L{ln}: {node.value} -> {ni}", lambda n, v=ni: setattr(n, "value", v))]
        if node.value == 2:
            return [(2, idx, ln, "const:2->1", f"L{ln}: 2 -> 1", lambda n: setattr(n, "value", 1))]
    return []


def _mut_name_swap_gen(node, idx, ctx):
    if not isinstance(node.ctx, ast.Load):
        return []
    pai = ctx["parent_map"].get(id(node))
    em_alvo = (
        (isinstance(pai, ast.For) and node is pai.iter)
        or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
        or (isinstance(pai, ast.Call) and node in pai.args)
        or (isinstance(pai, ast.Return) and node is pai.value)
        or isinstance(pai, (ast.Tuple, ast.BinOp, ast.Compare, ast.Assign, ast.AugAssign, ast.UnaryOp, ast.If, ast.While, ast.BoolOp))
    )
    if not em_alvo or node.id not in ctx["vars_func"] or not (2 <= len(ctx["vars_func"]) <= 12):
        return []
    ln = getattr(node, "lineno", None)
    vtypes = ctx["var_types"]
    g_atual = rq._grupo_tipo(vtypes.get(node.id))
    out = []
    for outro in ctx["vars_func"]:
        if outro == node.id:
            continue
        if g_atual is not None:
            g_outro = rq._grupo_tipo(vtypes.get(outro))
            if g_outro is not None and g_atual != g_outro:
                continue
        tier = 1 if isinstance(pai, (ast.Tuple, ast.Compare, ast.BinOp)) and g_atual else (2 if g_atual else 3)
        out.append((tier, idx, ln, "var:swap", f"L{ln}: var '{node.id}' -> '{outro}'", lambda n, v=outro: setattr(n, "id", v)))
    return out


def _emit_simplify_attr(node, attr, idx, ln, out):
    sub = getattr(node, attr, None)
    if isinstance(sub, ast.BinOp):
        out.append((1, idx, ln, "expr:drop_term", f"L{ln}: drop right ({ast.unparse(sub.left)})", lambda n, a=attr: setattr(n, a, getattr(n, a).left)))
        out.append((2, idx, ln, "expr:drop_term", f"L{ln}: drop left ({ast.unparse(sub.right)})", lambda n, a=attr: setattr(n, a, getattr(n, a).right)))
    elif isinstance(sub, ast.BoolOp) and len(sub.values) >= 2:
        for vi in range(len(sub.values)):
            def _drop_bool(n, a=attr, k=vi):
                b = getattr(n, a)
                rem = [v for j, v in enumerate(b.values) if j != k]
                setattr(n, a, rem[0] if len(rem) == 1 else ast.BoolOp(op=b.op, values=rem))
            out.append((2, idx, ln, "expr:drop_term", f"L{ln}: drop bool clause #{vi}", _drop_bool))
    elif isinstance(sub, ast.UnaryOp) and isinstance(sub.op, (ast.USub, ast.Not)):
        out.append((2, idx, ln, "expr:drop_term", f"L{ln}: strip unary", lambda n, a=attr: setattr(n, a, getattr(n, a).operand)))


def _mut_return_gen(node, idx, ctx):
    out = rq._mut_return(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    if node.value is not None:
        _emit_simplify_attr(node, "value", idx, ln, out)
    return out


def _mut_assign_gen(node, idx, ctx):
    out = rq._mut_assign(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    _emit_simplify_attr(node, "value", idx, ln, out)
    return out


def _mut_call_gen(node, idx, ctx):
    out = rq._mut_call(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    for ai, arg in enumerate(node.args):
        if isinstance(arg, ast.BinOp):
            out.append((2, idx, ln, "expr:drop_term", f"L{ln}: arg[{ai}] drop right", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))
            out.append((2, idx, ln, "expr:drop_term", f"L{ln}: arg[{ai}] drop left", lambda n, i=ai: n.args.__setitem__(i, n.args[i].right)))
    return out


def _deletar_stmt_seguro(n, k):
    if hasattr(n, "body") and 0 <= k < len(n.body):
        n.body.pop(k)


def _add_stmt_delete(node, idx, ctx, out):
    if not hasattr(node, "body") or not isinstance(node.body, list) or len(node.body) < 2:
        return
    ln = getattr(node, "lineno", None)
    for k, stmt in enumerate(node.body):
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and isinstance(stmt, ast.Return) and k == len(node.body) - 1:
            continue
        sln = getattr(stmt, "lineno", ln)
        out.append((2, idx, sln, "stmt:delete", f"L{sln}: delete stmt", lambda n, kk=k: _deletar_stmt_seguro(n, kk)))


def _mut_block_gen(node, idx, ctx):
    out = rq._mut_block_plastic(node, idx, ctx)
    _add_stmt_delete(node, idx, ctx, out)
    return out


def _mut_for_gen(node, idx, ctx):
    out = rq._mut_for(node, idx, ctx)
    _add_stmt_delete(node, idx, ctx, out)
    return out


def _mut_cond_branch_gen(node, idx, ctx):
    out = rq._mut_cond_branch(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    _emit_simplify_attr(node, "test", idx, ln, out)
    _add_stmt_delete(node, idx, ctx, out)
    return out


def ativar_generalizacao():
    rq.MAX_VARS_QUBO = 130
    rq.BIN_SWAPS.update({
        ast.Mult: [(ast.FloorDiv, "* -> //"), (ast.Div, "* -> /")],
        ast.Mod: [(ast.FloorDiv, "% -> //")],
    })
    rq.DISPATCH_MUTADORES.update({
        ast.Constant: _mut_constant_gen,
        ast.Name: _mut_name_swap_gen,
        ast.Return: _mut_return_gen,
        ast.Assign: _mut_assign_gen,
        ast.Call: _mut_call_gen,
        ast.FunctionDef: _mut_block_gen,
        ast.For: _mut_for_gen,
        ast.If: _mut_cond_branch_gen,
        ast.While: _mut_cond_branch_gen,
    })

    extras_gerais = {
        "cmp:Lt->LtE", "cmp:LtE->Lt", "cmp:Gt->GtE", "cmp:GtE->Gt",
        "cmp:Lt->Gt", "cmp:Gt->Lt", "cmp:LtE->GtE", "cmp:GtE->LtE",
        "cmp:Eq->NotEq", "cmp:NotEq->Eq", "cmp:In->NotIn", "cmp:NotIn->In",
        "bin:Add->Sub", "bin:Sub->Add", "bin:Div->FloorDiv", "bin:FloorDiv->Div",
        "bin:Mult->FloorDiv", "bin:Mult->Div", "bin:Mod->FloorDiv", "bin:swap_operands",
        "aug:Add->Sub", "aug:Sub->Add", "aug:Mult->FloorDiv",
        "bool:And->Or", "bool:Or->And", "unary:add_not", "unary:remove_not",
        "const:0->1", "const:1->0", "const:2->1", "const:True->False", "const:False->True",
        "var:swap", "call_arg:+1", "call_arg:-1", "call_arg:swap",
        "expr:drop_term", "stmt:delete",
    }
    for k in list(rq.REGRAS_BASE.keys()):
        rq.REGRAS_BASE[k] = set(rq.REGRAS_BASE[k]) | extras_gerais


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()

    ativar_generalizacao()
    meta_list = hef.preparar_dataset()
    if args.limit > 0:
        meta_list = meta_list[:args.limit]

    rq.CORRECT_DIR = hef.HEF_DIR / "correct_python_programs"
    rq.PATCHES_OUT_DIR = PATCHES_V2_DIR
    rq.normalizar_ast = hef.normalizar_ast_limpa

    if PATCHES_V2_DIR.exists():
        shutil.rmtree(PATCHES_V2_DIR, ignore_errors=True)
    PATCHES_V2_DIR.mkdir(parents=True, exist_ok=True)

    qrag = None
    cache_dir = rq.QRAG_CACHE_V2 if (rq.QRAG_CACHE_V2 / "meta_regras.json").exists() else rq.QRAG_CACHE_V1
    if cache_dir.exists() and (cache_dir / "meta_regras.json").exists():
        qrag = rq.QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        qrag.load_snapshot(str(cache_dir))
        qrag.warmup()
        print(f"[Q-RAG 1M] Carregado de `{cache_dir}`.")

    print("=" * 125)
    print(f"HUMAN-EVAL-FIX v2 ({len(meta_list)} CASOS) - MOTOR COMPLETO MEA + DESTRAVAMENTO AST GENERICO")
    print("=" * 125, flush=True)

    ok_plausivel = 0
    ok_identico = 0
    skips_base = 0
    tot_ann = 0
    por_tipo = defaultdict(lambda: {"total": 0, "ok": 0, "ident": 0})

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_hef_v2"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for idx, m in enumerate(meta_list, 1):
            rq.limpar_memoria_isolada()
            mod, bt = m["mod"], m["bug_type"]
            test_rel = f"python_testcases/test_{mod}.py"

            ja_passa, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=5.0)
            if ja_passa:
                skips_base += 1
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] SKIP", flush=True)
                continue

            por_tipo[bt]["total"] += 1
            try:
                res = rq.resolver_caso_unificado(qrag, pasta_tmp, mod, test_rel)
            except Exception as exc:
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] EXCECAO | {type(exc).__name__}: {exc}", flush=True)
                continue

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
    print("PLACAR HELD-OUT v2 - HUMAN-EVAL-FIX (MOTOR COMPLETO + OPERADORES GENERICOS)")
    print("=" * 125)
    print(f"Casos Validos Avaliados       : {efetivos} (Skips: {skips_base})")
    print(f"Plausiveis (Pytest Oficial)   : {ok_plausivel}/{max(1, efetivos)} ({ok_plausivel/max(1, efetivos)*100:.1f}%)")
    print(f"Identicos na AST ao Gabarito  : {ok_identico}/{max(1, efetivos)} ({ok_identico/max(1, efetivos)*100:.1f}%)")
    print(f"Total de Anneals              : {tot_ann}")
    print("\nDesempenho por Categoria de Bug:")
    for bt, st in sorted(por_tipo.items()):
        t = max(1, st["total"])
        print(f"  - {bt:<18}: {st['ok']:2d}/{st['total']:2d} ({st['ok']/t*100:5.1f}%) | AST Identica: {st['ident']:2d}")
    print(f"\nPatches salvos em: `{PATCHES_V2_DIR.resolve()}`")
    print("=" * 125)


if __name__ == "__main__":
    main()