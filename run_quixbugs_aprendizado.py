# -*- coding: utf-8 -*-
"""
BENCHMARK QUIXBUGS (40 CASOS) — 100% ZERO-LLM COM AUTOAPRENDIZADO PRÓPRIO DA MEA
• Zero Ollama / Zero tokens / Zero rede
• Estágio 1A: MEABugSurgeon (crashes + Set changed size)
• Estágio 1B: SBPR Mutação AST expandida (operadores, args recursivos, vars no escopo, slices)
• Memória Própria (`mea_zero_memory.json`): aprende por reforço quais regras resolvem mais bugs
"""

import ast
import copy
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
PROGS_DIR = QUIX_DIR / "python_programs"
TESTS_DIR = QUIX_DIR / "python_testcases"
MEMORY_PATH = Path("mea_zero_memory.json")
MAX_MUTACOES_AST = 60


class MEABugSurgeonQuix(MEABugSurgeon):
    """Adiciona guarda Zero-LLM para RuntimeError: Set/Dict changed size during iteration."""

    def _curar_extremo_ast(self, codigo: str, trace: str, ln_err: int | None) -> tuple[str, str | None]:
        novo, diag = super()._curar_extremo_ast(codigo, trace, ln_err)
        if diag and novo != codigo:
            return novo, diag

        if ln_err is not None and "changed size during iteration" in trace:
            try:
                tree = ast.parse(codigo)
            except SyntaxError:
                return codigo, None

            class SetIterGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_For(self, node):
                    node = self.generic_visit(node)
                    if not self.aplicado and getattr(node, "lineno", None) == ln_err:
                        if not (isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "list"):
                            self.aplicado = True
                            node.iter = ast.Call(func=ast.Name(id="list", ctx=ast.Load()), args=[node.iter], keywords=[])
                    return node

            tr = SetIterGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Envolveu iterador em list(...) contra mutacao em loop"

        return codigo, None


def escrever_seguro(caminho: Path, conteudo: str, tentativas: int = 8) -> None:
    """Evita OSError transitório do Windows ao sobrescrever arquivos em %TEMP% entre subprocessos."""
    for i in range(tentativas):
        try:
            with open(caminho, "w", encoding="utf-8", newline="\n") as f:
                f.write(conteudo)
            return
        except OSError:
            if i == tentativas - 1:
                raise
            time.sleep(0.08 * (i + 1))


def carregar_memoria() -> dict:
    if MEMORY_PATH.exists():
        try:
            data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
            data.setdefault("rule_stats", {})
            data.setdefault("descobertas", {})
            return data
        except Exception:
            pass
    return {"rule_stats": {}, "descobertas": {}}


def registrar_descoberta(memoria: dict, prog_name: str, rule_id: str, desc: str, orig_code: str, fixed_code: str) -> None:
    st = memoria["rule_stats"].setdefault(rule_id, {"hits": 0})
    st["hits"] += 1

    diff_txt = "\n".join(
        difflib.unified_diff(
            orig_code.splitlines(),
            fixed_code.splitlines(),
            fromfile="buggy.py",
            tofile="fixed.py",
            n=1,
            lineterm="",
        )
    )
    memoria["descobertas"][prog_name] = {
        "rule_id": rule_id,
        "desc": desc,
        "diff": diff_txt,
    }
    MEMORY_PATH.write_text(json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8")


def gerar_mutacoes_ast(
    cirurgiao: MEABugSurgeonQuix,
    orig_code: str,
    memoria: dict,
    ln_prioritaria: int | None = None,
    limite: int = MAX_MUTACOES_AST,
) -> list[tuple[str, str, str]]:
    """Gera mutações genéricas de AST priorizando regras com mais acertos na memória da MEA."""
    try:
        tree = ast.parse(orig_code)
    except SyntaxError:
        return []

    nodes = list(ast.walk(tree))
    parent_map: dict[int, ast.AST] = {}
    for p in nodes:
        for ch in ast.iter_child_nodes(p):
            parent_map[id(ch)] = p

    def funcao_pai(n: ast.AST) -> ast.FunctionDef | None:
        cur = parent_map.get(id(n))
        while cur is not None:
            if isinstance(cur, ast.FunctionDef):
                return cur
            cur = parent_map.get(id(cur))
        return None

    # Mapeia variáveis locais por função para VarSwap genérico
    vars_por_func: dict[int, list[str]] = {}
    builtins_ignorar = {"len", "range", "enumerate", "min", "max", "sum", "any", "all", "int", "float", "str", "list", "dict", "set", "tuple", "bool", "sorted", "reversed", "abs", "zip", "map", "filter", "isinstance", "None", "True", "False"}
    for n in nodes:
        if isinstance(n, ast.FunctionDef):
            vs: list[str] = []
            for a in n.args.args:
                if a.arg not in vs:
                    vs.append(a.arg)
            for sub in ast.walk(n):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in vs:
                    vs.append(sub.id)
            vars_por_func[id(n)] = [v for v in vs if v not in builtins_ignorar]

    cmp_swaps = {
        ast.Lt: [(ast.LtE, "< -> <="), (ast.Gt, "< -> >")],
        ast.LtE: [(ast.Lt, "<= -> <"), (ast.GtE, "<= -> >=")],
        ast.Gt: [(ast.GtE, "> -> >="), (ast.Lt, "> -> <")],
        ast.GtE: [(ast.Gt, ">= -> >"), (ast.LtE, ">= -> <=")],
        ast.Eq: [(ast.NotEq, "== -> !=")],
        ast.NotEq: [(ast.Eq, "!= -> ==")],
        ast.Is: [(ast.IsNot, "is -> is not")],
        ast.IsNot: [(ast.Is, "is not -> is")],
        ast.In: [(ast.NotIn, "in -> not in")],
        ast.NotIn: [(ast.In, "not in -> in")],
    }
    bin_swaps = {
        ast.Add: [(ast.Sub, "+ -> -")],
        ast.Sub: [(ast.Add, "- -> +")],
        ast.Div: [(ast.FloorDiv, "/ -> //")],
        ast.FloorDiv: [(ast.Div, "// -> /")],
        ast.BitXor: [(ast.BitAnd, "^ -> &"), (ast.BitOr, "^ -> |")],
        ast.BitAnd: [(ast.BitXor, "& -> ^"), (ast.BitOr, "& -> |")],
        ast.BitOr: [(ast.BitAnd, "| -> &"), (ast.BitXor, "| -> ^")],
    }
    call_swaps = {"min": "max", "max": "min", "any": "all", "all": "any"}
    rule_stats = memoria.get("rule_stats", {})

    def hits(rid: str) -> int:
        return int(rule_stats.get(rid, {}).get("hits", 0))

    especs: list[tuple[int, int, int, int, str, str, object]] = []

    for idx, node in enumerate(nodes):
        f_pai = funcao_pai(node)
        if f_pai is None:
            continue

        ln = getattr(node, "lineno", None)
        prio_ln = 0 if (ln_prioritaria is not None and ln == ln_prioritaria) else 1

        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op_cls = type(node.ops[0])
            if op_cls in cmp_swaps:
                for tier_op, (novo_cls, rot) in enumerate(cmp_swaps[op_cls], start=1):
                    rid = f"cmp:{op_cls.__name__}->{novo_cls.__name__}"
                    especs.append((tier_op, -hits(rid), prio_ln, idx, rid, f"L{ln}: {rot}", lambda n, c=novo_cls: setattr(n, "ops", [c()])))

        elif isinstance(node, (ast.BinOp, ast.AugAssign)):
            op_cls = type(node.op)
            if op_cls in bin_swaps:
                pref = "aug" if isinstance(node, ast.AugAssign) else "bin"
                suf = "=" if isinstance(node, ast.AugAssign) else ""
                for novo_cls, rot in bin_swaps[op_cls]:
                    rid = f"{pref}:{op_cls.__name__}->{novo_cls.__name__}"
                    especs.append((1, -hits(rid), prio_ln, idx, rid, f"L{ln}: {rot}{suf}", lambda n, c=novo_cls: setattr(n, "op", c())))

        elif isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                rid = "bool:And->Or"
                especs.append((1, -hits(rid), prio_ln, idx, rid, f"L{ln}: and -> or", lambda n: setattr(n, "op", ast.Or())))
            elif isinstance(node.op, ast.Or):
                rid = "bool:Or->And"
                especs.append((1, -hits(rid), prio_ln, idx, rid, f"L{ln}: or -> and", lambda n: setattr(n, "op", ast.And())))

        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = node.func.id
            if fn in call_swaps:
                novo_fn = call_swaps[fn]
                rid = f"call:{fn}->{novo_fn}"
                especs.append((1, -hits(rid), prio_ln, idx, rid, f"L{ln}: {fn} -> {novo_fn}", lambda n, nf=novo_fn: setattr(n.func, "id", nf)))

            # Argumentos +/-1 e troca de ordem em range() ou chamada recursiva
            if fn in ("range", f_pai.name):
                for ai, arg in enumerate(node.args):
                    if isinstance(arg, ast.Name):
                        rid_p = "call_arg:+1"
                        rid_m = "call_arg:-1"
                        especs.append((2, -hits(rid_p), prio_ln, idx, rid_p, f"L{ln}: {fn}(..{arg.id}+1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Add(), right=ast.Constant(value=1)))))
                        especs.append((2, -hits(rid_m), prio_ln, idx, rid_m, f"L{ln}: {fn}(..{arg.id}-1..)", lambda n, i=ai: n.args.__setitem__(i, ast.BinOp(left=n.args[i], op=ast.Sub(), right=ast.Constant(value=1)))))
                    elif (
                        isinstance(arg, ast.BinOp)
                        and isinstance(arg.right, ast.Constant)
                        and type(arg.right.value) is int
                        and arg.right.value == 1
                        and isinstance(arg.op, (ast.Add, ast.Sub))
                    ):
                        rid_s = "call_arg:strip1"
                        especs.append((2, -hits(rid_s), prio_ln, idx, rid_s, f"L{ln}: {fn}(..remove +/-1..)", lambda n, i=ai: n.args.__setitem__(i, n.args[i].left)))

                if fn == f_pai.name and len(node.args) >= 2:
                    for ai in range(len(node.args) - 1):
                        rid_sw = "call_arg:swap"
                        especs.append((2, -hits(rid_sw), prio_ln, idx, rid_sw, f"L{ln}: {fn}(swap args {ai},{ai+1})", lambda n, i=ai: (n.args.__setitem__(i, n.args[i + 1]) if False else n.args.__setitem__(slice(i, i + 2), [n.args[i + 1], n.args[i]]))))

        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            novo_b = not node.value
            rid = f"const:{node.value}->{novo_b}"
            especs.append((1, -hits(rid), prio_ln, idx, rid, f"L{ln}: {node.value} -> {novo_b}", lambda n, v=novo_b: setattr(n, "value", v)))

        elif isinstance(node, ast.Constant) and type(node.value) is int and node.value in (0, 1):
            pai = parent_map.get(id(node))
            em_range = isinstance(pai, ast.Call) and isinstance(pai.func, ast.Name) and pai.func.id == "range"
            if em_range or isinstance(pai, (ast.Subscript, ast.Slice, ast.BinOp, ast.Compare, ast.Return)):
                novo_i = 1 - node.value
                rid = f"const:{node.value}->{novo_i}"
                especs.append((2, -hits(rid), prio_ln, idx, rid, f"L{ln}: {node.value} -> {novo_i}", lambda n, v=novo_i: setattr(n, "value", v)))

        elif isinstance(node, (ast.If, ast.While)):
            if isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not):
                rid = "unary:remove_not"
                especs.append((2, -hits(rid), prio_ln, idx, rid, f"L{ln}: remove 'not'", lambda n: setattr(n, "test", n.test.operand)))
            else:
                rid = "unary:add_not"
                especs.append((2, -hits(rid), prio_ln, idx, rid, f"L{ln}: add 'not'", lambda n: setattr(n, "test", ast.UnaryOp(op=ast.Not(), operand=n.test))))

        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Yield) and node.value.value is not None:
            rid = "stmt:Yield->YieldFrom"
            especs.append((2, -hits(rid), prio_ln, idx, rid, f"L{ln}: yield -> yield from", lambda n: setattr(n, "value", ast.YieldFrom(value=n.value.value))))

        elif isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Name):
                especs.append((2, -hits("assign:var-1"), prio_ln, idx, "assign:var-1", f"L{ln}: {node.value.id} -> {node.value.id} - 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Sub(), right=ast.Constant(value=1)))))
                especs.append((2, -hits("assign:var+1"), prio_ln, idx, "assign:var+1", f"L{ln}: {node.value.id} -> {node.value.id} + 1", lambda n: setattr(n, "value", ast.BinOp(left=n.value, op=ast.Add(), right=ast.Constant(value=1)))))
            elif (
                isinstance(node.value, ast.BinOp)
                and isinstance(node.value.right, ast.Constant)
                and type(node.value.right.value) is int
                and node.value.right.value == 1
                and isinstance(node.value.op, (ast.Add, ast.Sub))
            ):
                especs.append((2, -hits("assign:strip1"), prio_ln, idx, "assign:strip1", f"L{ln}: remove +/- 1", lambda n: setattr(n, "value", n.value.left)))

        elif isinstance(node, ast.Slice):
            if isinstance(node.lower, ast.Name):
                especs.append((2, -hits("slice:+1"), prio_ln, idx, "slice:+1", f"L{ln}: slice lower +1", lambda n: setattr(n, "lower", ast.BinOp(left=n.lower, op=ast.Add(), right=ast.Constant(value=1)))))
                especs.append((2, -hits("slice:-1"), prio_ln, idx, "slice:-1", f"L{ln}: slice lower -1", lambda n: setattr(n, "lower", ast.BinOp(left=n.lower, op=ast.Sub(), right=ast.Constant(value=1)))))
            if isinstance(node.upper, ast.Name):
                especs.append((2, -hits("slice:+1"), prio_ln, idx, "slice:+1", f"L{ln}: slice upper +1", lambda n: setattr(n, "upper", ast.BinOp(left=n.upper, op=ast.Add(), right=ast.Constant(value=1)))))
                especs.append((2, -hits("slice:-1"), prio_ln, idx, "slice:-1", f"L{ln}: slice upper -1", lambda n: setattr(n, "upper", ast.BinOp(left=n.upper, op=ast.Sub(), right=ast.Constant(value=1)))))

        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            pai = parent_map.get(id(node))
            em_alvo_var = (
                (isinstance(pai, ast.For) and node is pai.iter)
                or (isinstance(pai, ast.Subscript) and node in (pai.value, pai.slice))
                or (isinstance(pai, ast.Call) and node in pai.args)
                or (isinstance(pai, ast.Return) and node is pai.value)
            )
            if em_alvo_var:
                locais = vars_por_func.get(id(f_pai), [])
                if 2 <= len(locais) <= 6 and node.id in locais:
                    rid = "var:swap"
                    for outro in locais:
                        if outro != node.id:
                            especs.append((3, -hits(rid), prio_ln, idx, rid, f"L{ln}: var '{node.id}' -> '{outro}'", lambda n, v=outro: setattr(n, "id", v)))

    especs.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    mutacoes: list[tuple[str, str, str]] = []
    vistos: set[str] = {orig_code.strip()}

    for _, _, _, idx, rid, desc, mut_fn in especs:
        if len(mutacoes) >= limite:
            break
        tree_mut = copy.deepcopy(tree)
        alvo = list(ast.walk(tree_mut))[idx]
        mut_fn(alvo)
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
        mutacoes.append((cand, rid, desc))

    return mutacoes


def rodar_pytest_isolado(pasta: Path, test_file: str, timeout_s: float = 2.0) -> tuple[bool, str, bool]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_file],
            cwd=str(pasta),
            env=env_limpo,
            capture_output=True,
            text=True,
            timeout=timeout_s
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip(), False
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT: Execution exceeded {timeout_s}s", True


def resolver_caso_zero_llm(cirurgiao: MEABugSurgeonQuix, memoria: dict, pasta: Path, prog_name: str, test_file: str) -> dict:
    t0 = time.perf_counter()
    prog_path = pasta / "python_programs" / f"{prog_name}.py"
    orig_code = prog_path.read_text(encoding="utf-8-sig")

    # ==========================================================================
    # ESTÁGIO 1A: TRIAGEM DETERMINÍSTICA (CRASHES / RUNTIME AST)
    # ==========================================================================
    modificou_estagio1 = False
    ln_prioritaria: int | None = None

    for t_mea in range(1, 4):
        ok, saida, timed_out = rodar_pytest_isolado(pasta, test_file, timeout_s=3.0)
        if ok:
            fixed_code = prog_path.read_text(encoding="utf-8-sig")
            if t_mea > 1:
                registrar_descoberta(memoria, prog_name, "crash:runtime_ast", f"Crash AST ({t_mea - 1} rounds)", orig_code, fixed_code)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"status": "ZERO_LLM_CRASH", "ms": ms, "rounds": t_mea - 1}

        matches = re.findall(rf'{re.escape(prog_name)}\.py:(\d+):', saida)
        if matches and ln_prioritaria is None:
            ln_prioritaria = int(matches[-1])

        if timed_out:
            break

        err_match = re.findall(r'^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$', saida, flags=re.MULTILINE)
        if not matches or not err_match:
            break

        ln_alvo = int(matches[-1])
        err_line = err_match[-1].strip()
        cod_atual = prog_path.read_text(encoding="utf-8-sig")

        novo_cod, diag = cirurgiao._curar_extremo_ast(cod_atual, err_line, ln_alvo)
        if not diag:
            exc_obj = cirurgiao._instanciar_excecao(err_line)
            if exc_obj:
                novo_cod, diag = cirurgiao._curar_runtime_ast(cod_atual, exc_obj, ln_alvo, {})

        if not diag or novo_cod == cod_atual:
            break

        escrever_seguro(prog_path, novo_cod)
        modificou_estagio1 = True

    if modificou_estagio1:
        escrever_seguro(prog_path, orig_code)

    # ==========================================================================
    # ESTÁGIO 1B: MUTAÇÃO AST + APRENDIZADO POR REFORÇO (0 TOKENS, SEM OLLAMA)
    # ==========================================================================
    mutacoes = gerar_mutacoes_ast(cirurgiao, orig_code, memoria, ln_prioritaria=ln_prioritaria, limite=MAX_MUTACOES_AST)
    for idx_mut, (cand_mut, rid, desc_mut) in enumerate(mutacoes, 1):
        escrever_seguro(prog_path, cand_mut)
        ok_mut, _, _ = rodar_pytest_isolado(pasta, test_file, timeout_s=1.5)
        if ok_mut:
            registrar_descoberta(memoria, prog_name, rid, desc_mut, orig_code, cand_mut)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "status": "ZERO_LLM_MUT",
                "ms": ms,
                "mut_idx": idx_mut,
                "mut_total": len(mutacoes),
                "mut_desc": desc_mut,
                "regra": rid,
            }

    escrever_seguro(prog_path, orig_code)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"status": "NAO_RESOLVIDO", "ms": ms, "mut_tentadas": len(mutacoes)}


def main():
    if not PROGS_DIR.exists() or not TESTS_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    memoria = carregar_memoria()
    print("=" * 105)
    print(f"⚡ BENCHMARK QUIXBUGS 100% ZERO-LLM (SEM OLLAMA) | Memória MEA: {len(memoria['rule_stats'])} regras ranqueadas")
    print("=" * 105, flush=True)

    cirurgiao = MEABugSurgeonQuix()
    testes = sorted(TESTS_DIR.glob("test_*.py"))

    zero_crash_ok = 0
    zero_mut_ok = 0
    nao_resolvidos = 0
    total = 0

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_zero_learn"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for tf in testes:
            prog_name = tf.stem.replace("test_", "", 1)
            if not (pasta_tmp / "python_programs" / f"{prog_name}.py").exists():
                continue

            total += 1
            res = resolver_caso_zero_llm(cirurgiao, memoria, pasta_tmp, prog_name, f"python_testcases/{tf.name}")
            st = res["status"]

            if st == "ZERO_LLM_CRASH":
                zero_crash_ok += 1
                print(f"[{total:02d}/40] [{prog_name:<25}] ⚡ CRASH AST OK  | {res['ms']:8.2f} ms | 0 tokens", flush=True)
            elif st == "ZERO_LLM_MUT":
                zero_mut_ok += 1
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] 🧬 MUTAÇÃO OK    | {res['ms']:8.2f} ms | "
                    f"Mut {res['mut_idx']}/{res['mut_total']} ({res['mut_desc']}) | 📚 +{res['regra']}",
                    flush=True
                )
            else:
                nao_resolvidos += 1
                print(
                    f"[{total:02d}/40] [{prog_name:<25}] ❌ NÃO RESOLVIDO | {res['ms']:8.2f} ms | "
                    f"Testadas: {res['mut_tentadas']} mutações (Rollback OK)",
                    flush=True
                )

    total_resolvidos = zero_crash_ok + zero_mut_ok
    print("\n" + "=" * 105)
    print("📊 PLACAR FINAL QUIXBUGS — 100% ZERO-LLM (SEM OLLAMA)")
    print("=" * 105)
    print(f"🏆 Taxa de Resolução Zero-LLM:  {total_resolvidos}/{total} ({(total_resolvidos/max(1,total))*100:.1f}%)")
    print(f"   ├── ⚡ Crash/Runtime AST:    {zero_crash_ok}/{total}")
    print(f"   └── 🧬 Mutação AST (SBPR):   {zero_mut_ok}/{total}")
    print(f"❌ Além da mutação mecânica:    {nao_resolvidos}/{total}")
    print(f"📚 Regras aprendidas em `{MEMORY_PATH}`: {len(memoria['rule_stats'])}")
    print("=" * 105)


if __name__ == "__main__":
    main()