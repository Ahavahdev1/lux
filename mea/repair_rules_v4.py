# -*- coding: utf-8 -*-
"""
MEA Repair Rules v4 — Conjunto Estrutural Validado (40/40 QuixBugs Zero-LLM)
"""
import ast
import copy

BIN_SWAPS = {
    ast.Add: [(ast.Sub, "+ -> -")],
    ast.Sub: [(ast.Add, "- -> +"), (ast.Mod, "- -> %"), (ast.FloorDiv, "- -> //")],
    ast.Div: [(ast.FloorDiv, "/ -> //"), (ast.Mult, "/ -> *")],
    ast.FloorDiv: [(ast.Div, "// -> /"), (ast.Mult, "// -> *")],
    ast.Mult: [(ast.FloorDiv, "* -> //"), (ast.Div, "* -> /"), (ast.Pow, "* -> **")],
    ast.Mod: [(ast.FloorDiv, "% -> //"), (ast.Sub, "% -> -")],
    ast.Pow: [(ast.Mult, "** -> *")],
    ast.BitXor: [(ast.BitAnd, "^ -> &"), (ast.BitOr, "^ -> |")],
    ast.BitAnd: [(ast.BitXor, "& -> ^"), (ast.BitOr, "& -> |")],
    ast.BitOr: [(ast.BitAnd, "| -> &"), (ast.BitXor, "| -> ^")],
}

CMP_SWAPS = {
    ast.Lt: [(ast.LtE, "< -> <="), (ast.Gt, "< -> >"), (ast.GtE, "< -> >=")],
    ast.LtE: [(ast.Lt, "<= -> <"), (ast.GtE, "<= -> >="), (ast.Gt, "<= -> >")],
    ast.Gt: [(ast.GtE, "> -> >="), (ast.Lt, "> -> <"), (ast.LtE, "> -> <=")],
    ast.GtE: [(ast.Gt, ">= -> >"), (ast.LtE, ">= -> <="), (ast.Lt, ">= -> <")],
    ast.Eq: [(ast.NotEq, "== -> !=")],
    ast.NotEq: [(ast.Eq, "!= -> ==")],
    ast.Is: [(ast.IsNot, "is -> is not")],
    ast.IsNot: [(ast.Is, "is not -> is")],
    ast.In: [(ast.NotIn, "in -> not in")],
    ast.NotIn: [(ast.In, "not in -> in")],
}

BOOL_SWAPS = {
    ast.And: [(ast.Or, "and -> or")],
    ast.Or: [(ast.And, "or -> and")],
}

CALL_SWAPS = {"min": "max", "max": "min", "any": "all", "all": "any"}

BUILTINS_IGNORAR = {
    "len", "range", "enumerate", "min", "max", "sum", "any", "all",
    "int", "float", "str", "list", "dict", "set", "tuple", "bool",
    "sorted", "reversed", "abs", "zip", "map", "filter", "isinstance",
    "None", "True", "False",
}


def _swap_operands(n):
    if hasattr(n, "left") and hasattr(n, "right"):
        n.left, n.right = n.right, n.left


def _mut_bin_ou_aug_v4(node, idx, ctx):
    op_cls = type(node.op)
    ln = getattr(node, "lineno", None)
    out = []
    pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
    if op_cls in BIN_SWAPS:
        for nc, rot in BIN_SWAPS[op_cls]:
            out.append((1, idx, ln, f"{pref}:{op_cls.__name__}->{nc.__name__}", f"L{ln}: {rot}", lambda n, c=nc: setattr(n, "op", c())))
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)):
        out.append((2, idx, ln, "bin:swap_operands", f"L{ln}: swap operands", _swap_operands))
    return out


DISPATCH_V4 = {
    ast.BinOp: _mut_bin_ou_aug_v4,
    ast.AugAssign: _mut_bin_ou_aug_v4,
}


def gerar_mutacoes_estruturais_v4(
    orig_code: str,
    cirurgiao=None,
    ln_prio: int | None = None,
    ignorar_asserts: bool = True,
    limite: int = 160,
) -> list[tuple[str, str, str]]:
    """
    Gera candidatos de reparo AST ordenados por prioridade estrutural.
    Retorna lista de (codigo_candidato, rule_id, descricao).
    """
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return []

    nodes = list(ast.walk(tree))
    parent_map = {id(ch): p for p in nodes for ch in ast.iter_child_nodes(p)}
    assert_ids = set()
    if ignorar_asserts:
        for n in nodes:
            if isinstance(n, ast.Assert):
                for sub in ast.walk(n):
                    assert_ids.add(id(sub))

    def func_pai(n):
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    vars_por_func, attrs_por_func, zeros_por_func = {}, {}, {}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            vs = [a.arg for a in n.args.args]
            attrs, zs = [], set()
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vs:
                    vs.append(sub.id)
                elif isinstance(sub, ast.Attribute) and not sub.attr.startswith("_") and sub.attr not in attrs:
                    attrs.append(sub.attr)
                elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
                    if isinstance(sub.value, ast.Constant) and sub.value.value == 0:
                        zs.add(sub.targets[0].id)
            vars_por_func[id(n)] = [v for v in vs if v not in BUILTINS_IGNORAR]
            attrs_por_func[id(n)] = attrs
            zeros_por_func[id(n)] = zs

    adds_modulo = {
        sub.func.value.id for sub in nodes
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
        and sub.func.attr == "add" and isinstance(sub.func.value, ast.Name)
    }

    cands, vistos = [], {orig_code.strip()}

    def add_tree(prio: int, rid: str, desc: str, t_mut: ast.AST, is_ln_prio: int = 1):
        ast.fix_missing_locations(t_mut)
        try:
            cod = cirurgiao._unparse_preservando_header(t_mut, orig_code) if cirurgiao is not None else ast.unparse(t_mut)
        except Exception:
            cod = ast.unparse(t_mut)
        chave = cod.strip()
        if chave in vistos:
            return
        try:
            compile(cod, "<mut_v4>", "exec")
            vistos.add(chave)
            cands.append((prio, is_ln_prio, cod, rid, desc))
        except SyntaxError:
            pass

    for idx, node in enumerate(nodes):
        if id(node) in assert_ids:
            continue
        f_pai = func_pai(node)
        if f_pai is None:
            continue
        ln = getattr(node, "lineno", None)
        p_ln = 0 if (ln_prio is not None and ln == ln_prio) else 1

        # 1. Comparadores
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            oc = type(node.ops[0])
            if oc in CMP_SWAPS:
                for t_op, (nc, rot) in enumerate(CMP_SWAPS[oc], 1):
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].ops = [nc()]
                    add_tree(t_op, f"cmp:{oc.__name__}->{nc.__name__}", f"L{ln}: {rot}", t2, p_ln)
            if oc is ast.Eq and isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value == 0:
                t2 = copy.deepcopy(tree)
                c2 = list(ast.walk(t2))[idx]
                c2.ops = [ast.LtE()]
                c2.comparators[0] = ast.Constant(value=1)
                add_tree(1, "cmp:Eq_0->LtE_1", f"L{ln}: == 0 -> <= 1", t2, p_ln)

        # 2. Operadores binarios / aumentados + swap operands
        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            for tier, _, _, rid, desc, mfn in _mut_bin_ou_aug_v4(node, idx, {}):
                t2 = copy.deepcopy(tree)
                mfn(list(ast.walk(t2))[idx])
                add_tree(tier, rid, desc, t2, p_ln)

        # 3. Booleanos
        elif isinstance(node, ast.BoolOp):
            for nc, rot in BOOL_SWAPS.get(type(node.op), []):
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].op = nc()
                add_tree(1, f"bool:{type(node.op).__name__}->{nc.__name__}", f"L{ln}: {rot}", t2, p_ln)

        # 4. Calls (swaps, range +/-1, unwrap, mirror slice, len(x)-1, replace in BinOp, wrap set)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                fn = node.func.id
                if fn in CALL_SWAPS:
                    nf = CALL_SWAPS[fn]
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].func.id = nf
                    add_tree(1, f"call:{fn}->{nf}", f"L{ln}: {fn} -> {nf}", t2, p_ln)
                if fn in ("range", f_pai.name):
                    for ai, arg in enumerate(node.args):
                        if isinstance(arg, ast.Name):
                            for op_c, s_r, r_id in ((ast.Add, "+1", "call_arg:+1"), (ast.Sub, "-1", "call_arg:-1")):
                                t2 = copy.deepcopy(tree)
                                c2 = list(ast.walk(t2))[idx]
                                c2.args[ai] = ast.BinOp(left=c2.args[ai], op=op_c(), right=ast.Constant(value=1))
                                add_tree(2, r_id, f"L{ln}: {fn}(..{arg.id}{s_r}..)", t2, p_ln)
                        elif isinstance(arg, ast.BinOp) and isinstance(arg.right, ast.Constant) and arg.right.value == 1 and isinstance(arg.op, (ast.Add, ast.Sub)):
                            t2 = copy.deepcopy(tree)
                            c2 = list(ast.walk(t2))[idx]
                            c2.args[ai] = c2.args[ai].left
                            add_tree(2, "call_arg:strip1", f"L{ln}: {fn}(..strip +/-1..)", t2, p_ln)
                if fn == f_pai.name and len(node.args) == 1:
                    pai = parent_map.get(id(node))
                    if pai is not None and getattr(pai, "value", None) is node:
                        p_idx = nodes.index(pai)
                        t2 = copy.deepcopy(tree)
                        list(ast.walk(t2))[p_idx].value = copy.deepcopy(node.args[0])
                        add_tree(2, "expr:unwrap_call", f"L{ln}: unwrap {fn}(x)->x", t2, p_ln)
                if fn == "len":
                    if len(node.args) == 1:
                        t2 = copy.deepcopy(tree)
                        c2 = list(ast.walk(t2))[idx]
                        c2.args[0] = ast.Call(func=ast.Name(id="set", ctx=ast.Load()), args=[c2.args[0]], keywords=[])
                        add_tree(2, "dyn:len_set", f"L{ln}: len(set(..))", t2, p_ln)
                    pai = parent_map.get(id(node))
                    if isinstance(pai, ast.BinOp):
                        p_idx = nodes.index(pai)
                        for op_c, rot in ((ast.Sub, "- 1"), (ast.Add, "+ 1")):
                            t2 = copy.deepcopy(tree)
                            p2 = list(ast.walk(t2))[p_idx]
                            novo_n = ast.BinOp(left=copy.deepcopy(node), op=op_c(), right=ast.Constant(value=1))
                            if pai.left is node:
                                p2.left = novo_n
                            elif pai.right is node:
                                p2.right = novo_n
                            add_tree(2, "expr:len_adj", f"L{ln}: len(..) {rot}", t2, p_ln)

            if len(node.args) >= 2:
                for ai in range(len(node.args) - 1):
                    t2 = copy.deepcopy(tree)
                    c2 = list(ast.walk(t2))[idx]
                    c2.args[ai], c2.args[ai + 1] = c2.args[ai + 1], c2.args[ai]
                    add_tree(2, "call_arg:swap", f"L{ln}: swap args {ai},{ai+1}", t2, p_ln)
                if any(isinstance(a, ast.Subscript) and isinstance(a.slice, ast.Slice) and isinstance(a.slice.lower, ast.Constant) and a.slice.lower.value == 1 for a in node.args):
                    for ai, a in enumerate(node.args):
                        if isinstance(a, ast.Name):
                            t2 = copy.deepcopy(tree)
                            c2 = list(ast.walk(t2))[idx]
                            c2.args[ai] = ast.Subscript(value=copy.deepcopy(a), slice=ast.Slice(lower=ast.Constant(value=1), upper=None, step=None), ctx=ast.Load())
                            add_tree(2, "call_arg:mirror_slice", f"L{ln}: mirror slice {a.id}[1:]", t2, p_ln)

            pai_call = parent_map.get(id(node))
            if isinstance(pai_call, ast.BinOp):
                p_idx = nodes.index(pai_call)
                for v in vars_por_func.get(id(f_pai), []):
                    t2 = copy.deepcopy(tree)
                    p2 = list(ast.walk(t2))[p_idx]
                    if pai_call.left is node:
                        p2.left = ast.Name(id=v, ctx=ast.Load())
                    elif pai_call.right is node:
                        p2.right = ast.Name(id=v, ctx=ast.Load())
                    add_tree(3, "call:to_var", f"L{ln}: call -> '{v}'", t2, p_ln)

        # 5. Constantes bool / 0-1
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            nb = not node.value
            t2 = copy.deepcopy(tree)
            list(ast.walk(t2))[idx].value = nb
            add_tree(1, f"const:{node.value}->{nb}", f"L{ln}: {node.value} -> {nb}", t2, p_ln)

        elif isinstance(node, ast.Constant) and type(node.value) is int and node.value in (0, 1):
            pai = parent_map.get(id(node))
            if isinstance(pai, (ast.Call, ast.Subscript, ast.Slice, ast.BinOp, ast.Compare, ast.Return)):
                ni = 1 - node.value
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].value = ni
                add_tree(2, f"const:{node.value}->{ni}", f"L{ln}: {node.value} -> {ni}", t2, p_ln)

        # 6. Return (drop_term, []->[[]], []->[arg], True->z==0, rest + ListComp)
        elif isinstance(node, ast.Return):
            if isinstance(node.value, ast.BinOp):
                for side in ("right", "left"):
                    t2 = copy.deepcopy(tree)
                    r2 = list(ast.walk(t2))[idx]
                    r2.value = getattr(r2.value, side)
                    add_tree(2, "expr:drop_term", f"L{ln}: return drop_term ({side})", t2, p_ln)
            elif isinstance(node.value, ast.List) and len(node.value.elts) == 0:
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].value = ast.List(elts=[ast.List(elts=[], ctx=ast.Load())], ctx=ast.Load())
                add_tree(2, "base:nest_list", f"L{ln}: return [] -> [[]]", t2, p_ln)
                for a in f_pai.args.args:
                    t3 = copy.deepcopy(tree)
                    list(ast.walk(t3))[idx].value = ast.List(elts=[ast.Name(id=a.arg, ctx=ast.Load())], ctx=ast.Load())
                    add_tree(2, "base:list_arg", f"L{ln}: return [] -> [{a.arg}]", t3, p_ln)
            elif isinstance(node.value, ast.Constant) and node.value.value is True:
                for zv in zeros_por_func.get(id(f_pai), set()):
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].value = ast.Compare(left=ast.Name(id=zv, ctx=ast.Load()), ops=[ast.Eq()], comparators=[ast.Constant(value=0)])
                    add_tree(2, "ret:zero_check", f"L{ln}: return True -> {zv} == 0", t2, p_ln)
            elif isinstance(node.value, ast.ListComp) and node.value.generators and isinstance(node.value.generators[0].iter, ast.Name):
                it_n = node.value.generators[0].iter.id
                t2 = copy.deepcopy(tree)
                r2 = list(ast.walk(t2))[idx]
                r2.value = ast.BinOp(left=ast.Name(id=it_n, ctx=ast.Load()), op=ast.Add(), right=r2.value)
                add_tree(2, "ret:prepend_iter", f"L{ln}: {it_n} + ListComp", t2, p_ln)

        # 7. Assign (max(var, expr), max(0, expr), LHS subscript from RHS, +/-1)
        elif isinstance(node, ast.Assign):
            if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                v = node.targets[0].id
                if v in zeros_por_func.get(id(f_pai), set()) and not (isinstance(node.value, ast.Constant) and node.value.value == 0):
                    for arg0, r_id, rot in ((ast.Name(id=v, ctx=ast.Load()), "assign:max_var", f"max({v}, ..)"), (ast.Constant(value=0), "assign:max_zero", "max(0, ..)")):
                        t2 = copy.deepcopy(tree)
                        a2 = list(ast.walk(t2))[idx]
                        a2.value = ast.Call(func=ast.Name(id="max", ctx=ast.Load()), args=[copy.deepcopy(arg0), a2.value], keywords=[])
                        add_tree(2, r_id, f"L{ln}: {v} = {rot}", t2, p_ln)
                if isinstance(node.value, ast.Name):
                    for op_c, rot, r_id in ((ast.Sub, "- 1", "assign:var-1"), (ast.Add, "+ 1", "assign:var+1")):
                        t2 = copy.deepcopy(tree)
                        a2 = list(ast.walk(t2))[idx]
                        a2.value = ast.BinOp(left=a2.value, op=op_c(), right=ast.Constant(value=1))
                        add_tree(2, r_id, f"L{ln}: {node.value.id} {rot}", t2, p_ln)
                elif isinstance(node.value, ast.BinOp) and isinstance(node.value.right, ast.Constant) and node.value.right.value == 1 and isinstance(node.value.op, (ast.Add, ast.Sub)):
                    t2 = copy.deepcopy(tree)
                    a2 = list(ast.walk(t2))[idx]
                    a2.value = a2.value.left
                    add_tree(2, "assign:strip1", f"L{ln}: strip +/-1", t2, p_ln)
            elif len(node.targets) == 1 and isinstance(node.targets[0], ast.Subscript):
                lhs_dump = ast.dump(node.targets[0])
                for rs in [s for s in ast.walk(node.value) if isinstance(s, ast.Subscript)]:
                    if ast.dump(rs) != lhs_dump:
                        t2 = copy.deepcopy(tree)
                        a2 = list(ast.walk(t2))[idx]
                        nlhs = copy.deepcopy(rs)
                        nlhs.ctx = ast.Store()
                        a2.targets[0] = nlhs
                        add_tree(2, "assign:lhs_sub", f"L{ln}: LHS -> {ast.unparse(rs)}", t2, p_ln)

        # 8. If / While (not, while True -> pop_var, set_visited guard, cond sub_rhs, sqrt)
        elif isinstance(node, (ast.If, ast.While)):
            if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].test = list(ast.walk(t2))[idx].test.operand
                add_tree(2, "unary:remove_not", f"L{ln}: remove not", t2, p_ln)
            else:
                t2 = copy.deepcopy(tree)
                n2 = list(ast.walk(t2))[idx]
                n2.test = ast.UnaryOp(op=ast.Not(), operand=n2.test)
                add_tree(2, "unary:add_not", f"L{ln}: add not", t2, p_ln)

            if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                pops = [
                    sub.func.value.id for sub in ast.walk(node)
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr in ("popleft", "pop") and isinstance(sub.func.value, ast.Name)
                ]
                for pv in dict.fromkeys(pops):
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].test = ast.Name(id=pv, ctx=ast.Load())
                    add_tree(1, "while:pop_var", f"L{ln}: while True -> {pv}", t2, p_ln)

            if isinstance(node, ast.While):
                for sub in ast.walk(node.test):
                    if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load) and sub.id in vars_por_func.get(id(f_pai), []):
                        pai_s = parent_map.get(id(sub))
                        if isinstance(pai_s, ast.BinOp) and isinstance(pai_s.op, ast.Sub):
                            p_idx = nodes.index(pai_s)
                            t2 = copy.deepcopy(tree)
                            p2 = list(ast.walk(t2))[p_idx]
                            sq = ast.BinOp(left=ast.Name(id=sub.id, ctx=ast.Load()), op=ast.Pow(), right=ast.Constant(value=2))
                            if pai_s.left is sub:
                                p2.left = sq
                            else:
                                p2.right = sq
                            add_tree(2, "expr:square", f"L{ln}: {sub.id} -> {sub.id}**2", t2, p_ln)

            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and len(node.test.ops) == 1:
                if isinstance(node.test.ops[0], ast.In) and isinstance(node.test.left, ast.Name) and isinstance(node.test.comparators[0], ast.Name):
                    elem, conj = node.test.left.id, node.test.comparators[0].id
                    if conj not in adds_modulo:
                        add_stmt = ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=conj, ctx=ast.Load()), attr="add", ctx=ast.Load()), args=[ast.Name(id=elem, ctx=ast.Load())], keywords=[]))
                        t2 = copy.deepcopy(tree)
                        cur = list(ast.walk(t2))[idx]
                        while cur.orelse and len(cur.orelse) == 1 and isinstance(cur.orelse[0], ast.If):
                            cur = cur.orelse[0]
                        if cur.orelse:
                            cur.orelse.insert(0, copy.deepcopy(add_stmt))
                            add_tree(1, "set_guard:add", f"L{ln}: {conj}.add({elem})", t2, p_ln)
                if isinstance(node.test.ops[0], (ast.GtE, ast.Gt)) and isinstance(node.test.left, ast.Name):
                    lhs_n, rhs_n = node.test.left.id, node.test.comparators[0]
                    for sub_i, sub in enumerate(nodes):
                        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == f_pai.name:
                            for ai, a in enumerate(sub.args):
                                if isinstance(a, ast.Name) and a.id == lhs_n:
                                    t2 = copy.deepcopy(tree)
                                    sc2 = list(ast.walk(t2))[sub_i]
                                    sc2.args[ai] = ast.BinOp(left=sc2.args[ai], op=ast.Sub(), right=copy.deepcopy(rhs_n))
                                    add_tree(2, "call_arg:sub_rhs", f"L{ln}: arg {lhs_n} -> {lhs_n}-{ast.unparse(rhs_n)}", t2, p_ln)

        # 9. Yield -> YieldFrom
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Yield) and node.value.value is not None:
            t2 = copy.deepcopy(tree)
            e2 = list(ast.walk(t2))[idx]
            e2.value = ast.YieldFrom(value=e2.value.value)
            add_tree(2, "stmt:YieldFrom", f"L{ln}: yield -> yield from", t2, p_ln)

        # 10. Slice / Subscript / Tuple / Attribute / VarSwap
        elif isinstance(node, ast.Slice):
            for attr_s in ("lower", "upper"):
                sub_v = getattr(node, attr_s)
                if isinstance(sub_v, ast.Name):
                    for op_c, rot, r_id in ((ast.Add, "+1", "slice:+1"), (ast.Sub, "-1", "slice:-1")):
                        t2 = copy.deepcopy(tree)
                        s2 = list(ast.walk(t2))[idx]
                        setattr(s2, attr_s, ast.BinOp(left=copy.deepcopy(sub_v), op=op_c(), right=ast.Constant(value=1)))
                        add_tree(2, r_id, f"L{ln}: slice {attr_s} {rot}", t2, p_ln)

        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Tuple):
            for ti, elt in enumerate(node.slice.elts):
                if isinstance(elt, ast.Name):
                    t2 = copy.deepcopy(tree)
                    sl2 = list(ast.walk(t2))[idx].slice
                    sl2.elts[ti] = ast.BinOp(left=copy.deepcopy(elt), op=ast.Sub(), right=ast.Constant(value=1))
                    add_tree(2, "sub_tuple:-1", f"L{ln}: subscript {elt.id}-1", t2, p_ln)

        elif isinstance(node, ast.Tuple) and len(node.elts) == 2:
            t2 = copy.deepcopy(tree)
            tp2 = list(ast.walk(t2))[idx]
            tp2.elts = [tp2.elts[1], tp2.elts[0]]
            add_tree(2, "tuple:swap", f"L{ln}: tuple swap", t2, p_ln)

        elif isinstance(node, ast.Attribute) and not node.attr.startswith("_"):
            for alt_a in attrs_por_func.get(id(f_pai), []):
                if alt_a != node.attr:
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].attr = alt_a
                    add_tree(2, "attr:swap", f"L{ln}: .{node.attr} -> .{alt_a}", t2, p_ln)

        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            pai = parent_map.get(id(node))
            em_alvo = (
                (isinstance(pai, ast.For) and node is pai.iter)
                or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
                or (isinstance(pai, ast.Call) and node in pai.args)
                or (isinstance(pai, ast.Return) and node is pai.value)
                or isinstance(pai, ast.Tuple)
            )
            if em_alvo:
                locais = vars_por_func.get(id(f_pai), [])
                if 2 <= len(locais) <= 12 and node.id in locais:
                    for outro in locais:
                        if outro != node.id:
                            t2 = copy.deepcopy(tree)
                            list(ast.walk(t2))[idx].id = outro
                            add_tree(1 if isinstance(pai, ast.Tuple) else 2, "var:swap", f"L{ln}: var '{node.id}' -> '{outro}'", t2, p_ln)

    # 11. Regras em nivel FunctionDef (slice prefix loop, guards, linked-list prev, stack push, wrap remainder)
    slices_prefix = [
        (n.value.id, n.slice.upper) for n in nodes
        if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name)
        and isinstance(n.slice, ast.Slice) and n.slice.lower is None and n.slice.upper is not None
    ]
    if slices_prefix:
        for idx, n in enumerate(nodes):
            if id(n) not in assert_ids and isinstance(n, ast.For) and isinstance(n.iter, ast.Name):
                for seq_id, up in slices_prefix:
                    if n.iter.id == seq_id:
                        t2 = copy.deepcopy(tree)
                        list(ast.walk(t2))[idx].iter = ast.Subscript(value=ast.Name(id=seq_id, ctx=ast.Load()), slice=ast.Slice(lower=copy.deepcopy(up), upper=None, step=None), ctx=ast.Load())
                        add_tree(1, "slice:loop_skip", f"L{getattr(n,'lineno',0)}: {seq_id}[{ast.unparse(up)}:]", t2, 0)

    for idx, f_node in enumerate(nodes):
        if not isinstance(f_node, ast.FunctionDef):
            continue
        for st in f_node.body:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Tuple) and isinstance(st.value, ast.Name):
                seq_n = st.value.id
                for rv in (0, []):
                    t2 = copy.deepcopy(tree)
                    g = ast.If(test=ast.UnaryOp(op=ast.Not(), operand=ast.Name(id=seq_n, ctx=ast.Load())), body=[ast.Return(value=ast.Constant(value=rv) if isinstance(rv, int) else ast.List(elts=[], ctx=ast.Load()))], orelse=[])
                    list(ast.walk(t2))[idx].body.insert(0, g)
                    add_tree(1, "guard:empty_seq", f"guard: if not {seq_n}: return {rv}", t2, 0)

        none_vars = {
            st.targets[0].id for st in f_node.body
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)
            and isinstance(st.value, ast.Constant) and st.value.value is None
        }
        for wi, st in enumerate(f_node.body):
            if isinstance(st, ast.While) and isinstance(st.test, ast.Name):
                cur_v = st.test.id
                for pv in none_vars:
                    assigned_w = {sub.targets[0].id for sub in ast.walk(st) if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name)}
                    if pv not in assigned_w and len(st.body) >= 1:
                        t2 = copy.deepcopy(tree)
                        w2 = list(ast.walk(t2))[idx].body[wi]
                        w2.body.insert(-1, ast.Assign(targets=[ast.Name(id=pv, ctx=ast.Store())], value=ast.Name(id=cur_v, ctx=ast.Load())))
                        add_tree(1, "loop:prev_step", f"loop: {pv} = {cur_v}", t2, 0)

        pops = {sub.func.value.id for sub in ast.walk(f_node) if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "pop" and isinstance(sub.func.value, ast.Name)}
        apps = {sub.func.value.id for sub in ast.walk(f_node) if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "append" and isinstance(sub.func.value, ast.Name)}
        for stk in (pops - apps):
            for f_sub in ast.walk(f_node):
                if isinstance(f_sub, ast.For) and isinstance(f_sub.target, ast.Name):
                    ev = f_sub.target.id
                    for st in f_sub.body:
                        if isinstance(st, ast.If) and st.orelse:
                            st_i = nodes.index(st)
                            t2 = copy.deepcopy(tree)
                            list(ast.walk(t2))[st_i].orelse.append(ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=stk, ctx=ast.Load()), attr="append", ctx=ast.Load()), args=[ast.Name(id=ev, ctx=ast.Load())], keywords=[])))
                            add_tree(1, "stack:append", f"stack: {stk}.append({ev})", t2, 0)

        if f_node.body and isinstance(f_node.body[-1], ast.Return) and isinstance(f_node.body[-1].value, ast.Name) and f_node.args.args:
            ret_l, arg0 = f_node.body[-1].value.id, f_node.args.args[0].arg
            t2 = copy.deepcopy(tree)
            list(ast.walk(t2))[idx].body.insert(-1, ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=ret_l, ctx=ast.Load()), attr="append", ctx=ast.Load()), args=[ast.Name(id=arg0, ctx=ast.Load())], keywords=[])))
            add_tree(2, "ret:append_rem", f"ret: {ret_l}.append({arg0})", t2, 0)

    cands.sort(key=lambda x: (x[0], x[1]))
    return [(cod, rid, desc) for _, _, cod, rid, desc in cands[:limite]]
