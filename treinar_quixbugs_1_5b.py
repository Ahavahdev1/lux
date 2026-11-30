# -*- coding: utf-8 -*-
"""
CICLO PROFESSOR-ALUNO QUIXBUGS (qwen2.5-coder:1.5b -> DESTILACAO AST -> RE-TESTE ZERO-LLM)
"""

import ast
from collections import Counter
import copy
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from mea import QuantumFractalMemory1M
from mea.ast_coder import MEABugSurgeon

QUIX_DIR = Path("_bench_quixbugs")
FALTANTES = [
    "pascal",
    "possible_change",
    "shortest_path_lengths",
    "shortest_paths",
    "shunting_yard",
]
MODELO_OLLAMA = "qwen2.5-coder:1.5b"
CATALOGO_QUIX = Path("quix_distilled_templates.json")

SAFE_BUILTINS = {
    "len", "sum", "abs", "min", "max", "set", "sorted", "list", "dict", "tuple",
    "str", "int", "float", "bool", "range", "enumerate", "zip", "all", "any",
    "round", "reversed", "ord", "chr", "map", "filter", "isinstance", "True", "False", "None",
}


def rodar_pytest(pasta: Path, test_rel: str, timeout_s: float = 6.0) -> tuple[bool, str]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env_limpo["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_rel],
            cwd=str(pasta),
            env=env_limpo,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT: Execution exceeded limit."


def verificar_modelo_15b(base_url: str = "http://127.0.0.1:11434") -> str | None:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3.0) as r:
            modelos = [m["name"] for m in json.loads(r.read().decode("utf-8")).get("models", [])]
        if MODELO_OLLAMA in modelos:
            return MODELO_OLLAMA
        for m in modelos:
            if "1.5b" in m or "coder" in m:
                return m
        return modelos[0] if modelos else None
    except Exception:
        return None


def consultar_professora_15b(modelo: str, entry: str, codigo_orig: str, test_code: str, erro: str, tentativa: int, cod_ant: str | None = None) -> str | None:
    fence = "`" * 3
    bloco_ant = f"\nPrevious rejected attempt:\n{fence}python\n{cod_ant}\n{fence}\n" if (tentativa > 1 and cod_ant) else ""
    prompt = (
        f"Fix the bug in Python function `{entry}`.\n"
        f"Keep the exact function name `{entry}`, signature, and imports. Do NOT add assert statements.\n\n"
        f"Buggy code:\n{fence}python\n{codigo_orig}\n{fence}\n"
        f"\nTest suite context:\n{fence}python\n{test_code[:1400]}\n{fence}\n"
        f"{bloco_ant}\n"
        f"Pytest failure (Attempt {tentativa}):\n{fence}text\n{erro[-1100:]}\n{fence}\n\n"
        f"Return ONLY the complete corrected Python code inside a single {fence}python ... {fence} block."
    )
    body = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {"temperature": 0.0 if tentativa == 1 else 0.25, "num_ctx": 2048, "num_predict": 1024},
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90.0) as resp:
            txt = json.loads(resp.read().decode("utf-8")).get("response", "")
            blocos = re.findall(rf"{fence}(?:python)?\s*([\s\S]*?){fence}", txt)
            return blocos[-1].strip() if blocos else txt.strip()
    except Exception as e:
        print(f"   [AVISO] Falha Ollama: {e}")
        return None


def inferir_tipos_funcao(func_node: ast.FunctionDef) -> dict[str, str]:
    tipos: dict[str, str] = {}
    for arg in func_node.args.args:
        tipos[arg.arg] = "ANY"
    for sub in ast.walk(func_node):
        if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            vn = sub.targets[0].id
            if vn not in tipos or tipos[vn] == "ANY":
                if isinstance(sub.value, (ast.List, ast.ListComp)):
                    tipos[vn] = "SEQ"
                elif isinstance(sub.value, ast.Constant):
                    if isinstance(sub.value.value, str):
                        tipos[vn] = "STR"
                    elif isinstance(sub.value.value, (int, float)) and not isinstance(sub.value.value, bool):
                        tipos[vn] = "NUM"
        elif isinstance(sub, ast.For) and isinstance(sub.iter, ast.Call) and isinstance(sub.iter.func, ast.Name) and sub.iter.func.id == "range":
            if isinstance(sub.target, ast.Name) and tipos.get(sub.target.id, "ANY") == "ANY":
                tipos[sub.target.id] = "NUM"
    return tipos


def extrair_tokens_ast(codigo: str, erro_txt: str = "") -> str:
    toks = ["quix_repair"]
    if "AssertionError" in erro_txt:
        toks.append("err_assert")
    elif "Error" in erro_txt:
        toks.append("err_runtime")
    try:
        tree = ast.parse(codigo)
        for n in ast.walk(tree):
            if isinstance(n, ast.While): toks.append("ast_while_loop")
            elif isinstance(n, ast.For): toks.append("ast_for_loop")
            elif isinstance(n, ast.If): toks.append("ast_if_branch")
            elif isinstance(n, ast.Compare): toks.append("ast_cmp")
            elif isinstance(n, ast.BinOp): toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
            elif isinstance(n, ast.Subscript): toks.append("ast_subscript")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range": toks.append("ast_range")
    except Exception:
        pass
    vistos = []
    for t in toks:
        if t not in vistos:
            vistos.append(t)
    return " ".join(vistos[:14])


def _eh_range(n) -> bool:
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range"


def _abstrair_subarvore(node_sub: ast.AST, tipos_vars: dict[str, str], vars_conhecidas: set[str]) -> tuple[str, list[tuple[str, str]]] | None:
    cp = copy.deepcopy(node_sub)
    mapa_slots: dict[str, str] = {}
    contadores = {"SEQ": 0, "STR": 0, "NUM": 0, "ANY": 0}
    slots_usados: list[tuple[str, str]] = []

    class Slotifier(ast.NodeTransformer):
        def visit_Name(self, n):
            if n.id in SAFE_BUILTINS:
                return n
            if n.id in vars_conhecidas:
                if n.id not in mapa_slots:
                    tp = tipos_vars.get(n.id, "ANY")
                    idx = contadores[tp]
                    contadores[tp] += 1
                    slot = f"_SLOT_{tp}_{idx}"
                    mapa_slots[n.id] = slot
                    slots_usados.append((slot, tp))
                n.id = mapa_slots[n.id]
            return n

    cp = Slotifier().visit(cp)
    ast.fix_missing_locations(cp)
    if not slots_usados:
        return None
    try:
        src = ast.unparse(cp)
        ast.parse(src)
        return src, slots_usados
    except Exception:
        return None


def destilar_templates_de_par(entry: str, buggy_code: str, fixed_code: str) -> list[dict]:
    try:
        ta = ast.parse(buggy_code)
        tb = ast.parse(fixed_code)
    except SyntaxError:
        return []

    fa = next((n for n in ta.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    fb = next((n for n in tb.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    if fa is None or fb is None:
        return []

    tipos = inferir_tipos_funcao(fa)
    vars_conhecidas = set(tipos.keys())
    templates: list[dict] = []

    # 1. Lições em range(...) (ex: pascal range(0, r) -> range(0, r + 1))
    ranges_a = [n for n in ast.walk(fa) if _eh_range(n)]
    ranges_b = [n for n in ast.walk(fb) if _eh_range(n)]
    for ra, rb in zip(ranges_a, ranges_b):
        if len(ra.args) == 1 and len(rb.args) == 2 and ast.dump(ra.args[0]) == ast.dump(rb.args[1]):
            if isinstance(rb.args[0], ast.Constant) and rb.args[0].value == 1:
                templates.append({"kind": "range_start_one"})
        if len(ra.args) == len(rb.args):
            a_end = ast.unparse(ra.args[-1])
            b_end = ast.unparse(rb.args[-1])
            if b_end == f"{a_end} + 1" or b_end == f"({a_end}) + 1":
                templates.append({"kind": "range_end_off", "delta": 1})
            elif b_end == f"{a_end} - 1" or b_end == f"({a_end}) - 1":
                templates.append({"kind": "range_end_off", "delta": -1})
            elif b_end == f"{a_end} // 2" or b_end == f"({a_end}) // 2":
                templates.append({"kind": "range_div2"})

    # 2. Troca de comparadores (ex: < vs <=, == vs !=)
    cmps_a = [n for n in ast.walk(fa) if isinstance(n, ast.Compare) and len(n.ops) == 1]
    cmps_b = [n for n in ast.walk(fb) if isinstance(n, ast.Compare) and len(n.ops) == 1]
    for ca, cb in zip(cmps_a, cmps_b):
        if type(ca.ops[0]) is not type(cb.ops[0]):
            templates.append({"kind": "cmp_swap", "from": type(ca.ops[0]).__name__, "to": type(cb.ops[0]).__name__})

    # 3. Troca de ordem em Subscript Tuple (ex: dist[i, k] vs dist[k, i])
    subs_tup_a = [n for n in ast.walk(fa) if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 2]
    subs_tup_b = [n for n in ast.walk(fb) if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 2]
    for sa, sb in zip(subs_tup_a, subs_tup_b):
        if ast.dump(sa.slice.elts[0]) == ast.dump(sb.slice.elts[1]) and ast.dump(sa.slice.elts[1]) == ast.dump(sb.slice.elts[0]):
            templates.append({"kind": "tuple_idx_swap"})

    # 4. Troca de operadores binários
    bins_a = [n for n in ast.walk(fa) if isinstance(n, ast.BinOp)]
    bins_b = [n for n in ast.walk(fb) if isinstance(n, ast.BinOp)]
    for ba, bb in zip(bins_a, bins_b):
        if type(ba.op) is not type(bb.op):
            templates.append({"kind": "binop_swap", "from": type(ba.op).__name__, "to": type(bb.op).__name__})

    # 5. Troca de constantes
    consts_a = Counter(n.value for n in ast.walk(fa) if isinstance(n, ast.Constant) and type(n.value) in (int, str, bool))
    consts_b = Counter(n.value for n in ast.walk(fb) if isinstance(n, ast.Constant) and type(n.value) in (int, str, bool))
    removidas = list((consts_a - consts_b).elements())
    adicionadas = list((consts_b - consts_a).elements())
    if len(removidas) == 1 and len(adicionadas) == 1 and type(removidas[0]) is type(adicionadas[0]):
        templates.append({"kind": "const_swap", "from": removidas[0], "to": adicionadas[0]})

    # 6. Return modificado abstraído por slots
    rets_a = [n for n in ast.walk(fa) if isinstance(n, ast.Return) and n.value is not None]
    rets_b = [n for n in ast.walk(fb) if isinstance(n, ast.Return) and n.value is not None]
    if rets_b and (not rets_a or ast.unparse(rets_b[-1]) != ast.unparse(rets_a[-1])):
        abst = _abstrair_subarvore(rets_b[-1], tipos, vars_conhecidas)
        if abst:
            tpl_src, slots = abst
            templates.append({"kind": "replace_last_return", "tpl_src": tpl_src, "slots": slots})

    unicos, vistos = [], set()
    for t in templates:
        k = json.dumps(t, sort_keys=True)
        if k not in vistos:
            vistos.add(k)
            unicos.append(t)
    return unicos


def aplicar_template_zero_llm(codigo: str, entry: str, tpl: dict) -> list[str]:
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return []

    func = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    if func is None:
        return []

    tipos = inferir_tipos_funcao(func)
    candidatos: list[str] = []
    kind = tpl.get("kind")

    def _emit(t_mut):
        ast.fix_missing_locations(t_mut)
        try:
            c = ast.unparse(t_mut)
            compile(c, "<tpl>", "exec")
            if c.strip() != codigo.strip():
                candidatos.append(c)
        except Exception:
            pass

    if kind == "range_start_one":
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and len(n.args) == 1:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args = [ast.Constant(value=1), al.args[0]]
                _emit(t2)

    elif kind == "range_end_off":
        delta = tpl["delta"]
        op_cls = ast.Add if delta > 0 else ast.Sub
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and n.args:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args[-1] = ast.BinOp(left=al.args[-1], op=op_cls(), right=ast.Constant(value=abs(delta)))
                _emit(t2)

    elif kind == "range_div2":
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and n.args:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args[-1] = ast.BinOp(left=al.args[-1], op=ast.FloorDiv(), right=ast.Constant(value=2))
                _emit(t2)

    elif kind == "cmp_swap":
        to_cls = getattr(ast, tpl["to"], None)
        if to_cls:
            for idx, n in enumerate(ast.walk(tree)):
                if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]).__name__ == tpl["from"]:
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].ops = [to_cls()]
                    _emit(t2)

    elif kind == "tuple_idx_swap":
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 2:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.slice.elts = [al.slice.elts[1], al.slice.elts[0]]
                _emit(t2)

    elif kind == "binop_swap":
        to_cls = getattr(ast, tpl["to"], None)
        if to_cls:
            for idx, n in enumerate(ast.walk(tree)):
                if isinstance(n, ast.BinOp) and type(n.op).__name__ == tpl["from"]:
                    t2 = copy.deepcopy(tree)
                    list(ast.walk(t2))[idx].op = to_cls()
                    _emit(t2)

    elif kind == "const_swap":
        for idx, n in enumerate(ast.walk(tree)):
            if isinstance(n, ast.Constant) and type(n.value) is type(tpl["from"]) and n.value == tpl["from"]:
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].value = tpl["to"]
                _emit(t2)

    elif kind == "replace_last_return":
        slots = tpl.get("slots", [])
        opcoes = []
        for _, tp in slots:
            comp = [v for v, vtp in tipos.items() if vtp == tp] or list(tipos.keys())
            if not comp:
                return []
            opcoes.append(comp[:3])
        for comb in list(itertools.product(*opcoes))[:10]:
            src_inst = tpl["tpl_src"]
            for (slot_name, _), var_real in zip(slots, comb):
                src_inst = re.sub(rf"\b{re.escape(slot_name)}\b", var_real, src_inst)
            try:
                stmt_novo = ast.parse(src_inst).body[0]
            except Exception:
                continue
            t2 = copy.deepcopy(tree)
            f2 = next(n for n in t2.body if isinstance(n, ast.FunctionDef) and n.name == entry)
            if isinstance(stmt_novo, ast.Return) and f2.body and isinstance(f2.body[-1], ast.Return):
                f2.body[-1] = stmt_novo
                _emit(t2)

    return candidatos


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not QUIX_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    modelo = verificar_modelo_15b()
    if not modelo:
        print("❌ Ollama offline ou sem modelo disponível.")
        return

    cirurgiao = MEABugSurgeon()
    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    qrag.warmup()
    catalogo: dict[str, dict] = {}
    itens_qrag = []
    casos_curados_llm = []

    print("=" * 98)
    print(f"🎓 FASE 1: PROFESSORA ({modelo}) ENSINA OS 5 CASOS DO QUIXBUGS QUE FALHARAM NO ZERO-LLM")
    print("=" * 98, flush=True)

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_teach"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, prog in enumerate(FALTANTES, 1):
            prog_path = pasta_tmp / "python_programs" / f"{prog}.py"
            test_rel = f"python_testcases/test_{prog}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")
            test_code = (pasta_tmp / test_rel).read_text(encoding="utf-8-sig")

            _, erro_atual = rodar_pytest(pasta_tmp, test_rel)
            t0 = time.perf_counter()
            passou = False
            fixed_prof = ""
            cod_ant = None

            for rnd in range(1, 3):
                cand = consultar_professora_15b(modelo, prog, orig_code, test_code, erro_atual, rnd, cod_ant)
                if not cand:
                    break
                cand_curado, _, sint_ok, msg_sint = cirurgiao.curar_codigo_iterativo(cand, max_iter=4, syntax_only=True)
                if not sint_ok:
                    cod_ant = cand
                    erro_atual = f"SyntaxError: {msg_sint}"
                    continue
                prog_path.write_text(cand_curado, encoding="utf-8")
                ok, saida_pos = rodar_pytest(pasta_tmp, test_rel)
                if ok:
                    passou = True
                    fixed_prof = cand_curado
                    break
                cod_ant = cand_curado
                erro_atual = saida_pos

            prog_path.write_text(orig_code, encoding="utf-8")
            ms = round((time.perf_counter() - t0) * 1000, 1)

            if passou:
                tpls = destilar_templates_de_par(prog, orig_code, fixed_prof)
                toks = extrair_tokens_ast(orig_code, erro_atual)
                kinds_txt = ", ".join(t["kind"] for t in tpls) if tpls else "nenhum (reescrita estrutural complexa)"
                for tpl in tpls:
                    tid = f"qxtpl_{abs(hash(json.dumps(tpl, sort_keys=True))) % 10**8:08d}"
                    catalogo[tid] = tpl
                    itens_qrag.append((f"quix_{prog}_{tid}", f"{toks} ||TPL={tid}||", "quix_distill"))
                casos_curados_llm.append(prog)
                print(f"[{idx}/5] [{prog:<22}] ✅ LLM 1.5B OK ({ms:7.1f} ms) -> +{len(tpls)} template(s) [{kinds_txt}]", flush=True)
            else:
                print(f"[{idx}/5] [{prog:<22}] ❌ LLM 1.5B FALHOU ({ms:7.1f} ms)", flush=True)

        if itens_qrag:
            qrag.remember_batch(itens_qrag, auto_save=False)
        CATALOGO_QUIX.write_text(json.dumps(catalogo, indent=2, ensure_ascii=False), encoding="utf-8")

        # ======================================================================
        # FASE 2: DESLIGA A LLM -> TESTA APRENDIZADO ZERO-LLM NAS MESMAS TAREFAS
        # ======================================================================
        print("\n" + "=" * 98)
        print(f"⚡ FASE 2: LLM DESLIGADA! RE-TESTANDO OS CASOS APRENDIDOS 100% ZERO-LLM ({len(catalogo)} template(s))")
        print("=" * 98, flush=True)

        revalidados_zero_llm = 0
        for prog in FALTANTES:
            prog_path = pasta_tmp / "python_programs" / f"{prog}.py"
            test_rel = f"python_testcases/test_{prog}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            t0_z = time.perf_counter()
            toks_q = extrair_tokens_ast(orig_code)
            hits = qrag.recall(toks_q, top_k=16)
            tids_ord = []
            for h in hits:
                m = re.search(r"\|\|TPL=([^|]+)\|\|", str(h.get("content", "")))
                if m and m.group(1) in catalogo and m.group(1) not in tids_ord:
                    tids_ord.append(m.group(1))
            for tid in catalogo:
                if tid not in tids_ord:
                    tids_ord.append(tid)

            ok_zero = False
            regra_venc = ""
            for tid in tids_ord:
                tpl = catalogo[tid]
                for cand in aplicar_template_zero_llm(orig_code, prog, tpl):
                    prog_path.write_text(cand, encoding="utf-8")
                    if rodar_pytest(pasta_tmp, test_rel, timeout_s=4.0)[0]:
                        ok_zero = True
                        regra_venc = f"{tid} ({tpl['kind']})"
                        break
                if ok_zero:
                    break

            prog_path.write_text(orig_code, encoding="utf-8")
            ms_z = round((time.perf_counter() - t0_z) * 1000, 1)
            if ok_zero:
                revalidados_zero_llm += 1
                print(f"   ✅ [{prog:<22}] RESOLVIDO ZERO-LLM em {ms_z:6.1f} ms via {regra_venc}", flush=True)
            else:
                print(f"   ❌ [{prog:<22}] Não resolveu só com templates destilados ({ms_z:6.1f} ms)", flush=True)

    # ==========================================================================
    # FASE 3: PROVA CEGA DE GENERALIZAÇÃO EM FUNÇÃO INÉDITA (100% ZERO-LLM)
    # ==========================================================================
    print("\n" + "=" * 98)
    print("🧪 FASE 3: GENERALIZAÇÃO ZERO-LLM EM FUNÇÃO INÉDITA (QUE A LLM NUNCA VIU)")
    print("=" * 98)
    codigo_inedito = (
        "def somar_inclusivo(n):\n"
        "    total = 0\n"
        "    for i in range(0, n):\n"
        "        total += i\n"
        "    return total\n"
    )
    oraculo_inedito = "assert somar_inclusivo(5) == 15 and somar_inclusivo(1) == 1"
    t0_gen = time.perf_counter()
    gen_ok = False
    gen_regra = ""
    for tid, tpl in catalogo.items():
        for cand in aplicar_template_zero_llm(codigo_inedito, "somar_inclusivo", tpl):
            try:
                exec(cand + "\n" + oraculo_inedito, {})
                gen_ok = True
                gen_regra = f"{tid} ({tpl['kind']})"
                print(f"   ✅ Generalizou em {round((time.perf_counter() - t0_gen)*1000, 2)} ms via {gen_regra}!")
                print(cand.strip())
                break
            except Exception:
                continue
        if gen_ok:
            break
    if not gen_ok:
        print("   ⚠️ Nenhum template aprendido se aplicou à função inédita (depende de qual padrão o 1.5B ensinou na Fase 1).")

    print("\n" + "=" * 98)
    print(f"🏆 RESUMO FINAL: Base Zero-LLM 35/40 | LLM 1.5B resolveu {len(casos_curados_llm)}/5 | Re-teste Zero-LLM pós-aprendizado: {revalidados_zero_llm}/5 (Placar Zero-LLM: {35 + revalidados_zero_llm}/40)")
    print("=" * 98)


if __name__ == "__main__":
    main()