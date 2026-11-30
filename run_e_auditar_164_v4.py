# -*- coding: utf-8 -*-
"""
MEA v15.0 AUTONOMOUS â€” 4 PILARES DE APRENDIZADO AUTONOMO (ZERO-LLM)
1. Closed-Loop Episodic Q-RAG (aprende e reforca regras em disco a cada sucesso)
2. Introspeccao Dinamica (dir() + inspect.signature + probing seguro em runtime)
3. Failure-Driven Guards (guardas sintetizadas comparando inputs pass vs fail)
4. Ingredient Mining (constantes mineradas + Slice + ListComp + wrappers tipados)
"""

import argparse
import ast
import builtins
import contextlib
import copy
import importlib
import inspect
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import run_quixbugs_scientific_audit as rq
import run_humanevalfix_heldout as hef

PATCHES_v4_DIR = Path("_patches_humanevalfix_v4")
EPISODIC_DB_PATH = Path("_mea_qrag_episodic_v4.json")

MAX_VARS_QUBO = 140
MAX_QUBO_ROUNDS_G1 = 75
MAX_QUBO_ROUNDS_G2 = 45
BEAM_TOP_K = 3

SAFE_BUILTINS_1ARG = (
    "abs", "all", "any", "bool", "int", "float", "len", "list",
    "max", "min", "reversed", "round", "set", "sorted", "str", "sum", "tuple",
)
READONLY_TYPES = (str, list, tuple, dict, set, frozenset)
MUTATING_ATTRS = {
    "append", "extend", "insert", "remove", "pop", "clear",
    "sort", "reverse", "update", "add", "discard", "setdefault",
}


# ==============================================================================
# PILAR 1: CLOSED-LOOP EPISODIC Q-RAG
# ==============================================================================
class EpisodicQRAG:
    def __init__(self, base_qrag, db_path: Path):
        self.base_qrag = base_qrag
        self.db_path = db_path
        self.entries: list[dict] = []
        self.total_learned_session = 0
        self.episodic_hits = 0
        self._load()

    def _load(self):
        if self.db_path.exists():
            try:
                data = json.loads(self.db_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.entries = data
            except Exception:
                self.entries = []

    def save(self):
        try:
            self.db_path.write_text(json.dumps(self.entries[-600:], ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def assinatura_tokens(codigo: str, sintoma: str, var_types: dict[str, str] | None = None) -> list[str]:
        base = rq.extrair_tokens_ast(codigo, sintoma).split()
        try:
            tree = ast.parse(codigo)
            for n in ast.walk(tree):
                if isinstance(n, ast.ListComp):
                    base.append("ast_listcomp")
                elif isinstance(n, ast.Slice):
                    base.append("ast_slice")
                elif isinstance(n, ast.AugAssign):
                    base.append(f"ast_aug_{type(n.op).__name__.lower()}")
                elif isinstance(n, ast.Subscript):
                    base.append("ast_subscript")
        except SyntaxError:
            pass
        if var_types:
            for vt in sorted(set(var_types.values()))[:4]:
                base.append(f"type_{vt}")
        vistos = []
        for t in base:
            if t not in vistos:
                vistos.append(t)
        return vistos[:22]

    def recall(self, codigo: str, sintoma: str, var_types: dict[str, str] | None = None):
        res_map, regras, recall_ms = rq.consultar_qrag(self.base_qrag, codigo, sintoma, top_k_regras=16)

        # Adiciona camada episodica aprendida
        toks = set(self.assinatura_tokens(codigo, sintoma, var_types))
        t0 = time.perf_counter()
        ep_scores: dict[str, float] = {}
        for ent in self.entries:
            etoks = set(ent.get("tokens", []))
            if not etoks:
                continue
            inter = len(toks & etoks)
            if inter == 0:
                continue
            jaccard = inter / len(toks | etoks)
            reward = float(ent.get("reward", 0.0))
            sc = jaccard * reward
            for rid in ent.get("rule_ids", []):
                regras.add(rid)
                ep_scores[rid] = ep_scores.get(rid, 0.0) + sc

        for rid, sc in ep_scores.items():
            if sc > 0:
                self.episodic_hits += 1
                res_map[rid] = max(res_map.get(rid, 0.0), min(1.5, sc))
            elif sc < -0.3:
                # Decaimento/punicao de regras que causaram overfit
                res_map[rid] = max(-0.5, res_map.get(rid, 0.0) + sc)

        recall_ms = round(recall_ms + (time.perf_counter() - t0) * 1000.0, 2)
        return res_map, regras, recall_ms

    def record_outcome(self, codigo: str, sintoma: str, var_types: dict[str, str], rule_id: str, ok: bool, overfit: bool = False):
        rids = [r.strip() for r in re.split(r"[+]|->", rule_id) if r.strip()]
        if not rids:
            return
        toks = self.assinatura_tokens(codigo, sintoma, var_types)
        delta = 1.0 if (ok and not overfit) else (-0.8 if overfit else -0.05)
        if ok and not overfit and len(rids) >= 2:
            delta = 1.4

        # Atualiza entrada similar existente ou cria nova
        toks_set = set(toks)
        for ent in self.entries:
            if set(ent.get("tokens", [])) == toks_set and ent.get("rule_ids") == rids:
                ent["reward"] = round(max(-1.0, min(5.0, float(ent.get("reward", 0.0)) + delta)), 3)
                ent["uses"] = int(ent.get("uses", 0)) + 1
                if ok and not overfit:
                    self.total_learned_session += 1
                self.save()
                return

        if ok or overfit:
            self.entries.append({
                "tokens": toks,
                "rule_ids": rids,
                "reward": round(delta, 3),
                "uses": 1,
            })
            if ok and not overfit:
                self.total_learned_session += 1
            self.save()


# ==============================================================================
# AVALIADOR RAM AUTONOMO (CAPTURA PASS/FAIL INPUTS + SAMPLE VALUES + SBFL)
# ==============================================================================
def _safe_copy_val(v):
    if isinstance(v, (int, float, bool, str, type(None))):
        return v
    if isinstance(v, (list, tuple, set, dict)) and len(v) <= 40:
        try:
            return copy.deepcopy(v)
        except Exception:
            return None
    return None


class AvaliadorAutonomoRAM(rq.AvaliadorRapidoRAM):
    def avaliar(self, codigo: str, coletar_sbfl: bool = False, budget_total: float = 2.0) -> dict:
        if not self.suporta_ram or not self.carregar_codigo_em_ram(codigo):
            return {
                "ok": False, "passed": 0, "total": len(self.casos), "fitness": 0.0,
                "sbfl": {}, "first_err": None, "had_timeout": False, "var_types": {},
                "pass_inputs": [], "fail_inputs": [], "sample_locals": {}, "ret_types": set(),
            }

        t_inicio = time.perf_counter()
        passed = skipped = total_fail = 0
        soma_fit = 0.0
        total = len(self.casos)
        pass_ln, fail_ln = {}, {}
        first_err = None
        had_timeout = False
        var_types: dict[str, str] = {}
        pass_inputs: list[dict] = []
        fail_inputs: list[dict] = []
        sample_locals: dict = {}
        ret_types: set[str] = set()
        timeout_caso = 1.2 if coletar_sbfl else 0.7

        for _, fn, params in self.casos:
            if (time.perf_counter() - t_inicio) > budget_total:
                had_timeout = True
                break
            deadline = min(t_inicio + budget_total, time.perf_counter() + timeout_caso)
            ticks = 0
            linhas_exec = set() if coletar_sbfl else None
            snap_tipos = {}
            snap_vals = {}
            entry_snap = None

            def tracer_target(frame, event, arg):
                nonlocal ticks, entry_snap
                if event == "line":
                    ticks += 1
                    if ticks & 4095 == 0 and time.perf_counter() > deadline:
                        raise rq.SBPRTimeout()
                    if linhas_exec is not None:
                        linhas_exec.add(frame.f_lineno)
                    if coletar_sbfl and entry_snap is None:
                        cur_snap = {}
                        for vk, vv in frame.f_locals.items():
                            if not vk.startswith("__"):
                                sv = _safe_copy_val(vv)
                                if sv is not None or vv is None:
                                    cur_snap[vk] = sv
                        entry_snap = cur_snap
                    if coletar_sbfl and ticks <= 12:
                        for vk, vv in frame.f_locals.items():
                            if not vk.startswith(("__", ".")):
                                snap_tipos.setdefault(vk, type(vv).__name__)
                                if vk not in snap_vals:
                                    sv = _safe_copy_val(vv)
                                    if sv is not None:
                                        snap_vals[vk] = sv
                elif coletar_sbfl and event in ("return", "exception"):
                    if event == "return" and arg is not None:
                        ret_types.add(type(arg).__name__)
                    for vk, vv in frame.f_locals.items():
                        if not vk.startswith("__"):
                            snap_tipos[vk] = type(vv).__name__
                            if vk not in snap_vals:
                                sv = _safe_copy_val(vv)
                                if sv is not None:
                                    snap_vals[vk] = sv
                return tracer_target

            def tracer(frame, event, arg):
                nonlocal ticks
                if event == "call":
                    ticks += 1
                    if ticks & 1023 == 0 and time.perf_counter() > deadline:
                        raise rq.SBPRTimeout()
                    if frame.f_code.co_filename == self.target_file:
                        return tracer_target
                    return None
                return None

            args_copia = copy.deepcopy(params) if params else {}
            ok_caso = foi_skip = False
            score_parcial = 0.0
            try:
                sys.settrace(tracer)
                fn(**args_copia)
                ok_caso = True
            except rq.SBPRTimeout:
                had_timeout = True
                if first_err is None:
                    first_err = ("TIMEOUT", None)
            except BaseException as exc:
                if type(exc).__name__ == "Skipped":
                    foi_skip = True
                else:
                    score_parcial = rq._distancia_subteste(exc)
                    if first_err is None:
                        ln_err = None
                        tb = exc.__traceback__
                        while tb is not None:
                            if os.path.normcase(os.path.realpath(tb.tb_frame.f_code.co_filename)) == self.target_file:
                                ln_err = tb.tb_lineno
                            tb = tb.tb_next
                        first_err = (f"{type(exc).__name__}: {exc}", ln_err)
            finally:
                sys.settrace(None)

            if foi_skip:
                skipped += 1
            elif ok_caso:
                passed += 1
                soma_fit += 1.0
                if entry_snap:
                    pass_inputs.append(entry_snap)
                if snap_tipos:
                    for vk, vt in snap_tipos.items():
                        var_types.setdefault(vk, vt)
                if snap_vals:
                    for vk, sv in snap_vals.items():
                        sample_locals.setdefault(vk, sv)
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        pass_ln[ln] = pass_ln.get(ln, 0) + 1
            else:
                total_fail += 1
                soma_fit += score_parcial
                if entry_snap:
                    fail_inputs.append(entry_snap)
                if snap_tipos:
                    var_types.update(snap_tipos)
                if snap_vals:
                    sample_locals.update(snap_vals)
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        fail_ln[ln] = fail_ln.get(ln, 0) + 1

        sbfl = {}
        if coletar_sbfl and total_fail > 0:
            for ln in set(fail_ln) | set(pass_ln):
                ef, ep = fail_ln.get(ln, 0), pass_ln.get(ln, 0)
                denom = math.sqrt(total_fail * (ef + ep))
                sbfl[ln] = (ef / denom) if denom > 0 else 0.0

        efetivos = max(0, total - skipped)
        return {
            "ok": passed == efetivos and efetivos > 0,
            "passed": passed,
            "total": efetivos,
            "fitness": (soma_fit / efetivos) if efetivos > 0 else 0.0,
            "sbfl": sbfl,
            "first_err": first_err,
            "had_timeout": had_timeout,
            "var_types": var_types,
            "pass_inputs": pass_inputs,
            "fail_inputs": fail_inputs,
            "sample_locals": sample_locals,
            "ret_types": ret_types,
        }


# ==============================================================================
# PILAR 2: INTROSPECCAO AUTONOMA DE METODOS E BUILTINS (dir() + signature)
# ==============================================================================
def _resolver_valor_ast(node, sample_locals: dict):
    if isinstance(node, ast.Constant):
        return True, node.value
    if isinstance(node, ast.Name) and node.id in sample_locals:
        return True, sample_locals[node.id]
    return False, None


def _descobrir_metodos_compativeis(node: ast.Call, ctx: dict) -> list[tuple]:
    """Usa dir(tipo) + inspect.signature + probing seguro em runtime."""
    out = []
    if not isinstance(node.func, ast.Attribute) or not isinstance(node.func.value, ast.AST):
        return out

    ln = getattr(node, "lineno", None)
    idx = ctx["_node_idx"]
    cur_attr = node.func.attr
    sample_locals = ctx.get("sample_locals", {})
    pai = ctx["parent_map"].get(id(node))
    em_expressao = not isinstance(pai, ast.Expr)

    # Descobre instancia ou tipo do receptor
    ok_recv, recv_val = _resolver_valor_ast(node.func.value, sample_locals)
    recv_cls = type(recv_val) if ok_recv else None
    if recv_cls is None and isinstance(node.func.value, ast.Name):
        tname = ctx["var_types"].get(node.func.value.id)
        recv_cls = {"str": str, "list": list, "tuple": tuple, "dict": dict, "set": set}.get(tname)

    if recv_cls is None or not issubclass(recv_cls, READONLY_TYPES):
        return out

    # Resolve argumentos se possivel para probing ao vivo
    n_args = len(node.args)
    resolved_args = []
    pode_probing = ok_recv and not node.keywords
    if pode_probing:
        for arg in node.args:
            ok_a, val_a = _resolver_valor_ast(arg, sample_locals)
            if not ok_a:
                pode_probing = False
                break
            resolved_args.append(val_a)

    orig_ret = None
    orig_ok = False
    if pode_probing and cur_attr not in MUTATING_ATTRS:
        try:
            orig_ret = getattr(copy.deepcopy(recv_val), cur_attr)(*copy.deepcopy(resolved_args))
            orig_ok = True
        except Exception:
            orig_ok = False

    cands = []
    for m_name in dir(recv_cls):
        if m_name.startswith("_") or m_name == cur_attr:
            continue
        if em_expressao and m_name in MUTATING_ATTRS:
            continue
        m_obj = getattr(recv_cls, m_name, None)
        if not callable(m_obj):
            continue
        try:
            sig = inspect.signature(m_obj)
            params = [
                p for p in sig.parameters.values()
                if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
            # params[0] eh `self`
            req_args = sum(1 for p in params[1:] if p.default is inspect.Parameter.empty)
            max_args = len(params) - 1
            if not (req_args <= n_args <= max_args):
                continue
        except (ValueError, TypeError):
            continue

        if pode_probing and orig_ok and m_name not in MUTATING_ATTRS:
            try:
                cand_ret = getattr(copy.deepcopy(recv_val), m_name)(*copy.deepcopy(resolved_args))
                if cand_ret is None:
                    continue
                if type(cand_ret) is not type(orig_ret):
                    continue
                if cand_ret == orig_ret:
                    continue
                cands.append((1, m_name))
            except Exception:
                continue
        else:
            cands.append((2, m_name))

    for tier, m_name in cands[:8]:
        out.append((tier, idx, ln, "dyn:method_swap", f"L{ln}: .{cur_attr}() -> .{m_name}()", lambda n, m=m_name: setattr(n.func, "attr", m)))
    return out


def _descobrir_builtins_compativeis(node: ast.Call, ctx: dict) -> list[tuple]:
    """Troca chamadas de builtins 1-arg (len, sorted, set, abs, etc.) por similares compativeis."""
    out = []
    if not isinstance(node.func, ast.Name) or len(node.args) != 1 or node.keywords:
        return out
    fn = node.func.id
    if fn not in SAFE_BUILTINS_1ARG:
        return out

    ln = getattr(node, "lineno", None)
    idx = ctx["_node_idx"]
    sample_locals = ctx.get("sample_locals", {})
    ok_a, val_a = _resolver_valor_ast(node.args[0], sample_locals)

    orig_ret = None
    orig_ok = False
    if ok_a:
        try:
            orig_ret = getattr(builtins, fn)(copy.deepcopy(val_a))
            orig_ok = True
        except Exception:
            orig_ok = False

    for b_name in SAFE_BUILTINS_1ARG:
        if b_name == fn:
            continue
        b_fn = getattr(builtins, b_name, None)
        if not callable(b_fn):
            continue
        if ok_a and orig_ok:
            try:
                cret = b_fn(copy.deepcopy(val_a))
                if type(cret) is not type(orig_ret) or cret == orig_ret:
                    continue
                out.append((1, idx, ln, "dyn:builtin_swap", f"L{ln}: {fn}() -> {b_name}()", lambda n, bn=b_name: setattr(n.func, "id", bn)))
            except Exception:
                continue
    return out[:6]


def _emit_safe_wrappers(node, attr: str, idx: int, ln: int | None, ctx: dict, out: list):
    """Envolve expressoes (Return, Assign, Call.arg) com wrappers puros compativeis (sorted, set, abs, list)."""
    sub = getattr(node, attr, None)
    if sub is None:
        return
    # Evita duplo wrap identico
    cur_fn = sub.func.id if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) else None
    g = None
    if isinstance(sub, ast.Name):
        g = rq._grupo_tipo(ctx["var_types"].get(sub.id))
    elif isinstance(sub, (ast.List, ast.ListComp, ast.SetComp)):
        g = "SEQ"
    elif isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
        if sub.func.id in ("list", "set", "sorted", "reversed"):
            g = "SEQ"
        elif sub.func.id in ("abs", "sum", "len"):
            g = "NUM"

    wrappers = []
    if g in ("SEQ", "COLL", "STR", None) and not isinstance(sub, ast.Constant):
        for w in ("sorted", "set", "list"):
            if w != cur_fn:
                wrappers.append(w)
    if g in ("NUM", None) and isinstance(sub, (ast.Name, ast.BinOp, ast.Call)) and cur_fn != "abs":
        wrappers.append("abs")

    for w in wrappers:
        out.append((
            2, idx, ln, "dyn:wrap_builtin", f"L{ln}: wrap {w}(..)",
            lambda n, a=attr, wn=w: setattr(n, a, ast.Call(func=ast.Name(id=wn, ctx=ast.Load()), args=[getattr(n, a)], keywords=[]))
        ))


# ==============================================================================
# PILAR 3: FAILURE-DRIVEN GUARDS (PASS vs FAIL INPUT DISCRIMINATOR)
# ==============================================================================
def _sintetizar_guardas_falha(f_node: ast.FunctionDef, idx: int, ctx: dict) -> list[tuple]:
    pass_inputs = ctx.get("pass_inputs", [])
    fail_inputs = ctx.get("fail_inputs", [])
    if not pass_inputs or not fail_inputs:
        return []

    args_nomes = [a.arg for a in f_node.args.args if a.arg not in rq.BUILTINS_IGNORAR]
    if not args_nomes:
        return []

    # Coleta valores de retorno ja existentes na funcao + neutros gerais
    ret_cands = []
    vistos_ret = set()
    for sub in ast.walk(f_node):
        if isinstance(sub, ast.Return) and sub.value is not None:
            if isinstance(sub.value, (ast.Constant, ast.Name, ast.List)) and not (isinstance(sub.value, ast.List) and sub.value.elts):
                d = ast.dump(sub.value)
                if d not in vistos_ret:
                    vistos_ret.add(d)
                    ret_cands.append((sub.value, ast.unparse(sub.value)))

    neutros = [
        (ast.Constant(value=False), "False"),
        (ast.Constant(value=True), "True"),
        (ast.Constant(value=0), "0"),
        (ast.Constant(value=1), "1"),
        (ast.List(elts=[], ctx=ast.Load()), "[]"),
        (ast.Constant(value=""), '""'),
    ]
    for nv, nt in neutros:
        d = ast.dump(nv)
        if d not in vistos_ret:
            vistos_ret.add(d)
            ret_cands.append((nv, nt))

    predicados = []
    for a in args_nomes:
        vals_f = [fi[a] for fi in fail_inputs if a in fi]
        vals_p = [pi[a] for pi in pass_inputs if a in pi]
        if not vals_f or not vals_p:
            continue
        exemplo = vals_f[0]
        if isinstance(exemplo, (list, tuple, str, set, dict)):
            predicados.append((
                f"len({a}) == 0",
                ast.Compare(left=ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[ast.Name(id=a, ctx=ast.Load())], keywords=[]), ops=[ast.Eq()], comparators=[ast.Constant(value=0)]),
                lambda inp, k=a: hasattr(inp.get(k), "__len__") and len(inp[k]) == 0,
            ))
            predicados.append((
                f"len({a}) <= 1",
                ast.Compare(left=ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[ast.Name(id=a, ctx=ast.Load())], keywords=[]), ops=[ast.LtE()], comparators=[ast.Constant(value=1)]),
                lambda inp, k=a: hasattr(inp.get(k), "__len__") and len(inp[k]) <= 1,
            ))
        elif isinstance(exemplo, (int, float)) and not isinstance(exemplo, bool):
            for op_cls, op_txt, fn_op in (
                (ast.Eq, "== 0", lambda v: v == 0),
                (ast.LtE, "<= 0", lambda v: v <= 0),
                (ast.Lt, "< 0", lambda v: v < 0),
                (ast.LtE, "<= 1", lambda v: v <= 1),
            ):
                cmp_val = 1 if op_txt == "<= 1" else 0
                predicados.append((
                    f"{a} {op_txt}",
                    ast.Compare(left=ast.Name(id=a, ctx=ast.Load()), ops=[op_cls()], comparators=[ast.Constant(value=cmp_val)]),
                    lambda inp, k=a, f=fn_op: isinstance(inp.get(k), (int, float)) and not isinstance(inp.get(k), bool) and f(inp[k]),
                ))

    # Filtra apenas predicados 100% silenciosos nos testes que PASSAM e ativos nos que FALHAM
    discriminantes = []
    for p_txt, p_ast, p_fn in predicados:
        if any(p_fn(fi) for fi in fail_inputs) and all(not p_fn(pi) for pi in pass_inputs):
            discriminantes.append((p_txt, p_ast))

    if not discriminantes:
        return []

    # Posicao apos docstring se existir
    pos_ins = 0
    if f_node.body and isinstance(f_node.body[0], ast.Expr) and isinstance(f_node.body[0].value, ast.Constant) and isinstance(f_node.body[0].value.value, str):
        pos_ins = 1

    ln = getattr(f_node, "lineno", None)
    out = []
    for p_txt, p_ast in discriminantes[:3]:
        for rv_ast, rv_txt in ret_cands[:5]:
            guard_stmt = ast.If(test=copy.deepcopy(p_ast), body=[ast.Return(value=copy.deepcopy(rv_ast))], orelse=[])
            out.append((
                1, idx, ln, "fail:edge_guard",
                f"L{ln}: guard `if {p_txt}: return {rv_txt}`",
                lambda n, pos=pos_ins, gs=guard_stmt: n.body.insert(pos, copy.deepcopy(gs)),
            ))
    return out


# ==============================================================================
# PILAR 4: INGREDIENT MINING (CONSTANTES + SLICES + LISTCOMP)
# ==============================================================================
def _minerar_ingredientes_func_v4(f_node: ast.FunctionDef, tree_mod: ast.Module) -> dict:
    num_consts = []
    str_consts = []
    for sub in ast.walk(tree_mod):
        if isinstance(sub, ast.Constant):
            if isinstance(sub.value, bool):
                continue
            if isinstance(sub.value, (int, float)):
                if sub.value not in num_consts and len(num_consts) < 8:
                    num_consts.append(sub.value)
            elif isinstance(sub.value, str) and len(sub.value) <= 6 and "\n" not in sub.value:
                if sub.value not in str_consts and len(str_consts) < 8:
                    str_consts.append(sub.value)
    for base_n in (0, 1, 2, -1):
        if base_n not in num_consts:
            num_consts.append(base_n)
    for base_s in ("", " "):
        if base_s not in str_consts:
            str_consts.append(base_s)
    return {"mined_nums": num_consts, "mined_strs": str_consts}


def _mut_constant_v4(node, idx, ctx):
    ln = getattr(node, "lineno", None)
    pai = ctx["parent_map"].get(id(node))
    if isinstance(pai, ast.Expr):
        return []
    out = []
    if isinstance(node.value, bool):
        if isinstance(pai, ast.Return):
            return []
        nb = not node.value
        return [(1, idx, ln, f"const:{node.value}->{nb}", f"L{ln}: {node.value} -> {nb}", lambda n, v=nb: setattr(n, "value", v))]

    if isinstance(node.value, (int, float)):
        cur = node.value
        tentados = {cur}
        if type(cur) is int and cur in (0, 1, 2):
            if cur in (0, 1):
                ni = 1 - cur
                tentados.add(ni)
                out.append((1 if isinstance(pai, (ast.Assign, ast.AugAssign, ast.Tuple)) else 2, idx, ln, f"const:{cur}->{ni}", f"L{ln}: {cur} -> {ni}", lambda n, v=ni: setattr(n, "value", v)))
            elif cur == 2:
                tentados.add(1)
                out.append((2, idx, ln, "const:2->1", f"L{ln}: 2 -> 1", lambda n: setattr(n, "value", 1)))
        for cand_v in ctx.get("mined_nums", []):
            if cand_v in tentados:
                continue
            tentados.add(cand_v)
            out.append((2, idx, ln, "mine:const_num", f"L{ln}: {cur!r} -> {cand_v!r}", lambda n, v=cand_v: setattr(n, "value", v)))
        return out[:6]

    if isinstance(node.value, str) and len(node.value) <= 6 and "\n" not in node.value:
        cur = node.value
        tentados = {cur}
        if cur.isalpha():
            for s_alt in (cur.swapcase(), cur.lower(), cur.upper()):
                if s_alt not in tentados:
                    tentados.add(s_alt)
                    out.append((1, idx, ln, "mine:const_str", f"L{ln}: {cur!r} -> {s_alt!r}", lambda n, v=s_alt: setattr(n, "value", v)))
        for cand_s in ctx.get("mined_strs", []):
            if cand_s not in tentados:
                tentados.add(cand_s)
                out.append((2, idx, ln, "mine:const_str", f"L{ln}: {cur!r} -> {cand_s!r}", lambda n, v=cand_s: setattr(n, "value", v)))
        return out[:5]
    return []


def _mut_subscript_v4(node, idx, ctx):
    out = rq._mut_subscript(node, idx, ctx)
    if not isinstance(node.slice, ast.Slice):
        return out
    ln = getattr(node, "lineno", None)
    sl = node.slice
    # Mutacoes de step (ex: x[::1] <-> x[::-1] <-> x[::2])
    if sl.step is None:
        out.append((2, idx, ln, "slice:step", f"L{ln}: slice[::-1]", lambda n: setattr(n.slice, "step", ast.Constant(value=-1))))
    elif isinstance(sl.step, ast.UnaryOp) and isinstance(sl.step.op, ast.USub) and isinstance(sl.step.operand, ast.Constant) and sl.step.operand.value == 1:
        out.append((2, idx, ln, "slice:step", f"L{ln}: strip ::-1", lambda n: setattr(n.slice, "step", None)))
    # Mutacoes de lower/upper (+/-1 ou None)
    if sl.lower is None:
        out.append((2, idx, ln, "slice:+1", f"L{ln}: slice[1:]", lambda n: setattr(n.slice, "lower", ast.Constant(value=1))))
    elif isinstance(sl.lower, ast.Constant) and type(sl.lower.value) is int and sl.lower.value in (0, 1):
        nv = 1 - sl.lower.value
        out.append((2, idx, ln, "slice:+1", f"L{ln}: slice lower {sl.lower.value}->{nv}", lambda n, v=nv: setattr(n.slice, "lower", ast.Constant(value=v))))
    if sl.upper is None:
        out.append((2, idx, ln, "slice:-1", f"L{ln}: slice[:-1]", lambda n: setattr(n.slice, "upper", ast.Constant(value=-1))))
    elif isinstance(sl.upper, ast.BinOp) and isinstance(sl.upper.right, ast.Constant) and sl.upper.right.value == 1:
        out.append((2, idx, ln, "slice:-1", f"L{ln}: slice strip +/-1 upper", lambda n: setattr(n.slice, "upper", n.slice.upper.left)))
    elif isinstance(sl.upper, (ast.Name, ast.Call)):
        out.append((2, idx, ln, "slice:+1", f"L{ln}: slice upper + 1", lambda n: setattr(n.slice, "upper", ast.BinOp(left=n.slice.upper, op=ast.Add(), right=ast.Constant(value=1)))))
        out.append((2, idx, ln, "slice:-1", f"L{ln}: slice upper - 1", lambda n: setattr(n.slice, "upper", ast.BinOp(left=n.slice.upper, op=ast.Sub(), right=ast.Constant(value=1)))))
    return out


def _mut_comp_v4(node, idx, ctx):
    """Muta filtros `if` dentro de ListComp / SetComp / GeneratorExp."""
    out = []
    ln = getattr(node, "lineno", None)
    for gi, gen in enumerate(node.generators):
        if gen.ifs:
            for ii, cond in enumerate(gen.ifs):
                out.append((2, idx, ln, "comp:drop_if", f"L{ln}: drop comp if", lambda n, g=gi, k=ii: n.generators[g].ifs.pop(k)))
                if isinstance(cond, ast.UnaryOp) and isinstance(cond.op, ast.Not):
                    out.append((1, idx, ln, "unary:remove_not", f"L{ln}: comp remove not", lambda n, g=gi, k=ii: n.generators[g].ifs.__setitem__(k, n.generators[g].ifs[k].operand)))
                else:
                    out.append((1, idx, ln, "unary:add_not", f"L{ln}: comp add not", lambda n, g=gi, k=ii: n.generators[g].ifs.__setitem__(k, ast.UnaryOp(op=ast.Not(), operand=n.generators[g].ifs[k]))))
    return out


# ==============================================================================
# DISPATCH UNIFICADO v4 (PILARES 1-4 + OPERADORES GENERICOS)
# ==============================================================================
def _mut_name_swap_v4(node, idx, ctx):
    if not isinstance(node.ctx, ast.Load):
        return []
    pai = ctx["parent_map"].get(id(node))
    em_alvo = (
        (isinstance(pai, ast.For) and node is pai.iter)
        or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
        or (isinstance(pai, ast.Call) and node in pai.args)
        or (isinstance(pai, ast.Return) and node is pai.value)
        or isinstance(pai, (ast.Tuple, ast.BinOp, ast.Compare, ast.Assign, ast.AugAssign, ast.UnaryOp, ast.If, ast.While, ast.BoolOp, ast.comprehension))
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


def _mut_return_v4(node, idx, ctx):
    out = rq._mut_return(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    if node.value is not None:
        _emit_simplify_attr(node, "value", idx, ln, out)
        _emit_safe_wrappers(node, "value", idx, ln, ctx, out)
    return out


def _mut_assign_v4(node, idx, ctx):
    out = rq._mut_assign(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    _emit_simplify_attr(node, "value", idx, ln, out)
    _emit_safe_wrappers(node, "value", idx, ln, ctx, out)
    return out


def _mut_call_v4(node, idx, ctx):
    out = rq._mut_call(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    ctx["_node_idx"] = idx
    out.extend(_descobrir_metodos_compativeis(node, ctx))
    out.extend(_descobrir_builtins_compativeis(node, ctx))
    for ai, arg in enumerate(node.args):
        if isinstance(arg, ast.BinOp):
            out.append((2, idx, ln, "expr:drop_term", f"L{ln}: arg[{ai}] drop right", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))
            out.append((2, idx, ln, "expr:drop_term", f"L{ln}: arg[{ai}] drop left", lambda n, i=ai: n.args.__setitem__(i, n.args[i].right)))
        elif isinstance(arg, ast.Name) and isinstance(node.func, ast.Name) and node.func.id == "len":
            out.append((1, idx, ln, "dyn:wrap_builtin", f"L{ln}: len(set({arg.id}))", lambda n, i=ai: n.args.__setitem__(i, ast.Call(func=ast.Name(id="set", ctx=ast.Load()), args=[n.args[i]], keywords=[]))))
    return out


def _mut_func_v4(node, idx, ctx):
    out = rq._mut_block_plastic(node, idx, ctx)
    _add_stmt_delete(node, idx, ctx, out)
    out.extend(_sintetizar_guardas_falha(node, idx, ctx))
    return out


def _mut_for_v4(node, idx, ctx):
    out = rq._mut_for(node, idx, ctx)
    _add_stmt_delete(node, idx, ctx, out)
    return out


def _mut_cond_v4(node, idx, ctx):
    out = rq._mut_cond_branch(node, idx, ctx)
    ln = getattr(node, "lineno", None)
    _emit_simplify_attr(node, "test", idx, ln, out)
    _add_stmt_delete(node, idx, ctx, out)
    return out


DISPATCH_v4 = {
    **rq.DISPATCH_MUTADORES,
    ast.Constant: _mut_constant_v4,
    ast.Name: _mut_name_swap_v4,
    ast.Return: _mut_return_v4,
    ast.Assign: _mut_assign_v4,
    ast.Call: _mut_call_v4,
    ast.Subscript: _mut_subscript_v4,
    ast.ListComp: _mut_comp_v4,
    ast.SetComp: _mut_comp_v4,
    ast.GeneratorExp: _mut_comp_v4,
    ast.FunctionDef: _mut_func_v4,
    ast.For: _mut_for_v4,
    ast.If: _mut_cond_v4,
    ast.While: _mut_cond_v4,
}

REGRAS_EXTRAS_v4 = {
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
    "dyn:method_swap", "dyn:builtin_swap", "dyn:wrap_builtin",
    "fail:edge_guard", "mine:const_num", "mine:const_str",
    "slice:step", "slice:+1", "slice:-1", "comp:drop_if",
}


def extrair_candidatos_v4(cirurgiao, orig_code, base_ev, sintoma, regras_permitidas, res_qrag):
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return None, []

    nodes = list(ast.walk(tree))
    node_to_idx = {id(n): i for i, n in enumerate(nodes)}
    parent_map = {id(ch): p for p in nodes for ch in ast.iter_child_nodes(p)}
    var_types = base_ev["var_types"]
    sbfl_scores = base_ev["sbfl"]
    ln_prioritaria = base_ev["first_err"][1] if base_ev["first_err"] else None

    def func_pai(n):
        if isinstance(n, ast.FunctionDef):
            return n
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    ing_por_func = {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            p = parent_map.get(id(n))
            enc = func_pai(p) if p is not None else None
            parent_ing = ing_por_func.get(id(enc)) if enc is not None else None
            base_ing = rq.extrair_ingredientes_func(n, var_types, parent_ing=parent_ing)
            base_ing.update(_minerar_ingredientes_func_v4(n, tree))
            ing_por_func[id(n)] = base_ing

    brutos = []
    for idx, node in enumerate(nodes):
        handler = DISPATCH_v4.get(type(node))
        f_pai = func_pai(node) if handler else None
        if f_pai is None:
            continue
        ing = ing_por_func[id(f_pai)]
        ctx = {
            "func_pai": f_pai,
            "parent_map": parent_map,
            "var_types": var_types,
            "codigo_src": orig_code,
            "pass_inputs": base_ev.get("pass_inputs", []),
            "fail_inputs": base_ev.get("fail_inputs", []),
            "sample_locals": base_ev.get("sample_locals", {}),
            **ing,
        }
        for item in handler(node, idx, ctx):
            if item[3] in regras_permitidas:
                brutos.append(item)

    def score_inicial(item):
        tier, idx, ln, rid, _, _ = item
        sbfl = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        res = res_qrag.get(rid, 0.0)
        return (tier - min(0.8, res * 0.6), -sbfl, -res, idx)

    brutos.sort(key=score_inicial)

    candidatos, vistos = [], {orig_code.strip()}
    for tier, idx, ln, rid, desc, mut_fn in brutos:
        if len(candidatos) >= MAX_VARS_QUBO:
            break
        tree_mut = copy.deepcopy(tree)
        mut_fn(list(ast.walk(tree_mut))[idx])
        ast.fix_missing_locations(tree_mut)
        try:
            cand = cirurgiao._unparse_preservando_header(tree_mut, orig_code)
        except Exception:
            cand = ast.unparse(tree_mut)
        chave = cand.strip()
        if chave in vistos:
            continue
        try:
            compile(cand, "<mut>", "exec")
        except SyntaxError:
            continue
        vistos.add(chave)

        anc = set()
        cur = nodes[idx]
        while cur is not None:
            anc.add(node_to_idx[id(cur)])
            cur = parent_map.get(id(cur))
        sbfl_val = (sbfl_scores or {}).get(ln, 0.0) + (1.0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 0.0)
        candidatos.append({
            "idx": idx, "ln": ln, "tier": tier, "rid": rid, "desc": desc, "mut_fn": mut_fn,
            "code": cand, "sbfl": sbfl_val, "res": res_qrag.get(rid, 0.0), "ancestors": anc,
        })
    return tree, candidatos


def rodar_onda_qubo_v4(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, base_code, eqrag: EpisodicQRAG, max_rounds):
    base_ev = avaliador.avaliar(base_code, coletar_sbfl=True, budget_total=2.0)
    best_passed = base_ev["passed"]
    best_fitness = base_ev["fitness"]
    total_casos = base_ev["total"]
    var_types = base_ev["var_types"]
    sintoma = rq.diagnosticar_sintoma_log(base_ev["first_err"])
    res_qrag, regras_permitidas, recall_ms = eqrag.recall(base_code, sintoma, var_types)
    regras_permitidas = set(regras_permitidas) | REGRAS_EXTRAS_v4

    tree_base, cands = extrair_candidatos_v4(cirurgiao, base_code, base_ev, sintoma, regras_permitidas, res_qrag)
    n_vars = len(cands)
    if tree_base is None or n_vars == 0:
        return {"ok": False, "anneals": 0, "recall_ms": recall_ms, "beam": [], "best_passed": best_passed, "total": total_casos, "best_fit": best_fitness, "sintoma": sintoma, "var_types": var_types}

    Q, conflitos = {}, set()
    for i, ci in enumerate(cands):
        Q[(i, i)] = round(0.5 * ci["tier"] - 2.4 * ci["sbfl"] - 2.0 * ci["res"], 4)
    for i in range(n_vars):
        for j in range(i + 1, n_vars):
            ci, cj = cands[i], cands[j]
            if (ci["idx"] in cj["ancestors"]) or (cj["idx"] in ci["ancestors"]):
                Q[(i, j)] = 50.0
                conflitos.add((i, j))
            elif ci["ln"] == cj["ln"]:
                Q[(i, j)] = 10.0
            else:
                Q[(i, j)] = 4.2

    testados_single, testados_combos, qubo_calls = set(), set(), 0
    beam_pool = []

    for _ in range(max_rounds):
        qubo_calls += 1
        ativos = sorted(i for i, v in brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {}).items() if v == 1 and i < n_vars)
        if not ativos:
            break
        chave_combo = tuple(ativos)
        if all(i in testados_single for i in ativos) and (len(ativos) == 1 or chave_combo in testados_combos):
            for i in ativos:
                Q[(i, i)] += 14.0
            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0
            continue

        for i in ativos:
            if i in testados_single:
                continue
            testados_single.add(i)
            ev = avaliador.avaliar(cands[i]["code"], coletar_sbfl=False, budget_total=1.5)
            if ev["ok"] or (ev.get("had_timeout") and ev["passed"] >= max(1, total_casos - 1)):
                rq.escrever_seguro(prog_path, cands[i]["code"])
                ok_sub, _, _ = rq.rodar_pytest_subprocesso(prog_path.parent.parent, test_file, timeout_s=6.0)
                rq.escrever_seguro(prog_path, orig_code)
                if ok_sub:
                    return {
                        "ok": True, "tipo": "QUBO_1P", "anneals": qubo_calls, "recall_ms": recall_ms,
                        "rule_id": cands[i]["rid"], "desc": cands[i]["desc"], "sintoma": sintoma,
                        "fixed_code": cands[i]["code"], "var_types": var_types,
                    }

            if ev["fitness"] > base_ev["fitness"] + 1e-4:
                beam_pool.append((ev["fitness"], ev["passed"], cands[i]["code"], cands[i]["desc"], cands[i]["rid"]))
            if ev["fitness"] > best_fitness + 1e-4:
                ganho = ev["fitness"] - best_fitness
                best_fitness = ev["fitness"]
                best_passed = max(best_passed, ev["passed"])
                brain.pulse(True, severity=0.2)
                Q[(i, i)] = Q[(i, i)] - 6.0 - 4.0 * ganho
                for j in range(n_vars):
                    if j != i:
                        a, b = min(i, j), max(i, j)
                        if (a, b) not in conflitos:
                            Q[(a, b)] = -0.9
            else:
                brain.pulse(False, severity=0.12)
                Q[(i, i)] += 14.0

        if len(ativos) >= 2 and chave_combo not in testados_combos:
            testados_combos.add(chave_combo)
            tem_conflito = any((ativos[a], ativos[b]) in conflitos for a in range(len(ativos)) for b in range(a + 1, len(ativos)))
            cand_combo = None if tem_conflito else rq.compor_mutacoes_qubo(cirurgiao, tree_base, base_code, cands, ativos)
            if cand_combo is not None:
                ev_c = avaliador.avaliar(cand_combo, coletar_sbfl=False, budget_total=1.5)
                if ev_c["ok"] or (ev_c.get("had_timeout") and ev_c["passed"] >= max(1, total_casos - 1)):
                    rq.escrever_seguro(prog_path, cand_combo)
                    ok_sub, _, _ = rq.rodar_pytest_subprocesso(prog_path.parent.parent, test_file, timeout_s=6.0)
                    rq.escrever_seguro(prog_path, orig_code)
                    if ok_sub:
                        rid_c = "+".join(cands[i]["rid"] for i in ativos)
                        desc_c = "+".join(cands[i]["desc"] for i in ativos)
                        return {
                            "ok": True, "tipo": "QUBO_MULTI", "anneals": qubo_calls, "recall_ms": recall_ms,
                            "rule_id": rid_c, "desc": desc_c, "sintoma": sintoma,
                            "fixed_code": cand_combo, "var_types": var_types,
                        }
                if ev_c["fitness"] > best_fitness + 1e-4:
                    best_fitness = ev_c["fitness"]
                    best_passed = max(best_passed, ev_c["passed"])
                    beam_pool.append((
                        ev_c["fitness"], ev_c["passed"], cand_combo,
                        "+".join(cands[i]["desc"] for i in ativos),
                        "+".join(cands[i]["rid"] for i in ativos),
                    ))

            for a_idx in range(len(ativos)):
                for b_idx in range(a_idx + 1, len(ativos)):
                    p_ab = (ativos[a_idx], ativos[b_idx])
                    Q[p_ab] = Q.get(p_ab, 4.2) + 18.0

    beam_pool.sort(key=lambda x: x[0], reverse=True)
    vistos_b, top_beam = set(), []
    for fit_b, pas_b, cod_b, desc_b, rid_b in beam_pool:
        if cod_b not in vistos_b:
            vistos_b.add(cod_b)
            top_beam.append((fit_b, pas_b, cod_b, desc_b, rid_b))
        if len(top_beam) >= BEAM_TOP_K:
            break
    return {
        "ok": False, "anneals": qubo_calls, "recall_ms": recall_ms, "beam": top_beam,
        "best_passed": best_passed, "total": total_casos, "best_fit": best_fitness,
        "sintoma": sintoma, "var_types": var_types,
    }


def resolver_caso_v4(eqrag: EpisodicQRAG, pasta: Path, prog_name: str, test_file: str):
    brain = rq.QuantumBrain()
    brain.reset(math.pi / 2)
    cirurgiao = rq.MEABugSurgeonQuix()
    t0 = time.perf_counter()
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # 1. Triagem de Crash AST
    modificou = False
    ultimo_cod = orig_code
    for _ in range(1, 4):
        ok, saida, timed_out = rq.rodar_pytest_subprocesso(pasta, test_file, timeout_s=6.0)
        if ok and modificou:
            rq.escrever_seguro(prog_path, orig_code)
            eqrag.record_outcome(orig_code, "RUNTIME_EXC", {}, "crash:runtime_ast", True)
            return {
                "ok": True, "tipo": "CRASH", "ms": round((time.perf_counter() - t0) * 1000, 2),
                "anneals": 0, "recall_ms": 0.0, "sintoma": "RUNTIME_EXC", "rule_id": "crash:runtime_ast",
                "desc": "Crash AST Curation", "fixed_code": ultimo_cod, "orig_code": orig_code,
            }
        matches = re.findall(rf"{re.escape(prog_name)}\.py:(\d+):", saida)
        if timed_out:
            break
        err_match = re.findall(r"^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$", saida, flags=re.MULTILINE)
        if not matches or not err_match:
            break
        ln_alvo, err_line = int(matches[-1]), err_match[-1].strip()
        cod_atual = prog_path.read_text(encoding="utf-8-sig")
        novo_cod, diag = cirurgiao._curar_extremo_ast(cod_atual, err_line, ln_alvo)
        if not diag:
            exc_obj = cirurgiao._instanciar_excecao(err_line)
            if exc_obj:
                novo_cod, diag = cirurgiao._curar_runtime_ast(cod_atual, exc_obj, ln_alvo, {})
        if not diag or novo_cod == cod_atual:
            break
        rq.escrever_seguro(prog_path, novo_cod)
        ultimo_cod = novo_cod
        modificou = True

    if modificou:
        rq.escrever_seguro(prog_path, orig_code)

    avaliador = AvaliadorAutonomoRAM(pasta, prog_path, test_file)
    if not avaliador.suporta_ram:
        return {"ok": False, "tipo": "NO_RAM", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": 0, "recall_ms": 0.0, "sintoma": "NO_RAM", "fit": "0/?"}

    # Geracao 1
    r1 = rodar_onda_qubo_v4(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, orig_code, eqrag, MAX_QUBO_ROUNDS_G1)
    tot_ann = r1["anneals"]
    rec_ms = r1["recall_ms"]
    if r1["ok"]:
        eqrag.record_outcome(orig_code, r1["sintoma"], r1["var_types"], r1["rule_id"], True)
        return {
            "ok": True, "tipo": r1["tipo"], "ms": round((time.perf_counter() - t0) * 1000, 2),
            "anneals": tot_ann, "recall_ms": rec_ms, "sintoma": r1["sintoma"], "rule_id": r1["rule_id"],
            "desc": r1["desc"], "fixed_code": r1["fixed_code"], "orig_code": orig_code,
        }

    # Geracao 2: Beam Search
    best_p, best_f, total_c = r1["best_passed"], r1["best_fit"], r1["total"]
    for _, _, beam_code, beam_desc, beam_rid in r1["beam"]:
        r2 = rodar_onda_qubo_v4(brain, cirurgiao, avaliador, prog_path, orig_code, test_file, beam_code, eqrag, MAX_QUBO_ROUNDS_G2)
        tot_ann += r2["anneals"]
        if r2["ok"]:
            full_rid = f"{beam_rid}->{r2['rule_id']}"
            eqrag.record_outcome(orig_code, r1["sintoma"], r1["var_types"], full_rid, True)
            return {
                "ok": True, "tipo": "QUBO_GEN2", "ms": round((time.perf_counter() - t0) * 1000, 2),
                "anneals": tot_ann, "recall_ms": rec_ms, "sintoma": r1["sintoma"], "rule_id": full_rid,
                "desc": f"{beam_desc} -> {r2['desc']}", "fixed_code": r2["fixed_code"], "orig_code": orig_code,
            }
        if r2["best_fit"] > best_f:
            best_f = r2["best_fit"]
            best_p = max(best_p, r2["best_passed"])

    rq.escrever_seguro(prog_path, orig_code)
    return {"ok": False, "tipo": "FALHA", "ms": round((time.perf_counter() - t0) * 1000, 2), "anneals": tot_ann, "recall_ms": rec_ms, "sintoma": r1["sintoma"], "fit": f"{best_p}/{total_c} ({best_f*100:.0f}%)"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--reset-episodic", action="store_true")
    args = parser.parse_args()

    rq.BIN_SWAPS.update({
        ast.Mult: [(ast.FloorDiv, "* -> //"), (ast.Div, "* -> /")],
        ast.Mod: [(ast.FloorDiv, "% -> //")],
    })
    rq.CORRECT_DIR = hef.HEF_DIR / "correct_python_programs"
    rq.PATCHES_OUT_DIR = PATCHES_v4_DIR
    rq.normalizar_ast = hef.normalizar_ast_limpa

    if args.reset_episodic and EPISODIC_DB_PATH.exists():
        EPISODIC_DB_PATH.unlink()
    if PATCHES_v4_DIR.exists():
        shutil.rmtree(PATCHES_v4_DIR, ignore_errors=True)
    PATCHES_v4_DIR.mkdir(parents=True, exist_ok=True)

    meta_list = hef.preparar_dataset()
    if args.limit > 0:
        meta_list = meta_list[:args.limit]

    base_qrag = None
    cache_dir = rq.QRAG_CACHE_V2 if (rq.QRAG_CACHE_V2 / "meta_regras.json").exists() else rq.QRAG_CACHE_V1
    if cache_dir.exists() and (cache_dir / "meta_regras.json").exists():
        base_qrag = rq.QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        base_qrag.load_snapshot(str(cache_dir))
        base_qrag.warmup()
        print(f"[Q-RAG 1M] Base carregada de `{cache_dir}`.")

    eqrag = EpisodicQRAG(base_qrag, EPISODIC_DB_PATH)
    print(f"[Episodic Q-RAG] Memorias previas carregadas: {len(eqrag.entries)}")
    print("=" * 125)
    print(f"HUMAN-EVAL-FIX v4 AUTONOMOUS ({len(meta_list)} CASOS) - 4 PILARES DE APRENDIZADO AUTONOMO")
    print("=" * 125, flush=True)

    ok_plausivel = 0
    ok_identico = 0
    skips_base = 0
    tot_ann = 0
    por_tipo = defaultdict(lambda: {"total": 0, "ok": 0, "ident": 0})
    por_pilar = defaultdict(int)

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_hef_v4"
        shutil.copytree(hef.HEF_DIR, pasta_tmp)

        for idx, m in enumerate(meta_list, 1):
            rq.limpar_memoria_isolada()
            mod, bt = m["mod"], m["bug_type"]
            test_rel = f"python_testcases/test_{mod}.py"

            try:
                ja_passa, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=5.0)
            except Exception:
                ja_passa = False
            if ja_passa:
                skips_base += 1
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] SKIP", flush=True)
                continue

            por_tipo[bt]["total"] += 1
            try:
                res = resolver_caso_v4(eqrag, pasta_tmp, mod, test_rel)
            except Exception as exc:
                print(f"[{idx:03d}/{len(meta_list)}] [{m['task_id']:<10} {m['entry']:<24}] EXCECAO | {type(exc).__name__}: {exc}", flush=True)
                continue

            tot_ann += res["anneals"]
            if res["ok"]:
                ok_plausivel += 1
                por_tipo[bt]["ok"] += 1
                for pkey in ("dyn:", "fail:", "mine:", "slice:", "comp:"):
                    if pkey in res["rule_id"]:
                        por_pilar[pkey.rstrip(":")] += 1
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
    print("PLACAR HELD-OUT v4 - MEA AUTONOMOUS (4 PILARES)")
    print("=" * 125)
    print(f"Casos Validos Avaliados       : {efetivos} (Skips: {skips_base})")
    print(f"Plausiveis (Pytest Oficial)   : {ok_plausivel}/{max(1, efetivos)} ({ok_plausivel/max(1, efetivos)*100:.1f}%)")
    print(f"Identicos na AST ao Gabarito  : {ok_identico}/{max(1, efetivos)} ({ok_identico/max(1, efetivos)*100:.1f}%)")
    print(f"Total de Anneals              : {tot_ann}")
    print(f"Episodic Q-RAG Aprendidos     : {eqrag.total_learned_session} novos | Reuso de hits: {eqrag.episodic_hits} | Total DB: {len(eqrag.entries)}")
    print(f"Resolucoes pelos Novos Pilares: {dict(por_pilar)}")
    print("\nDesempenho por Categoria de Bug:")
    for bt, st in sorted(por_tipo.items()):
        t = max(1, st["total"])
        print(f"  - {bt:<18}: {st['ok']:2d}/{st['total']:2d} ({st['ok']/t*100:5.1f}%) | AST Identica: {st['ident']:2d}")
    print(f"\nPatches salvos em: `{PATCHES_v4_DIR.resolve()}`")
    print("=" * 125)


if __name__ == "__main__":
    main()