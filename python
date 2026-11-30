# -*- coding: utf-8 -*-
"""
TRIAGEM DE MAO BEIJADA: MEA (SBFL Ochiai + Tipos + Erro Concreto) -> LLM 1.5B -> DESTILACAO -> ZERO-LLM
"""

import ast
from collections import Counter
import contextlib
import copy
import io
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from mea import QuantumFractalMemory1M
from mea.ast_coder import MEABugSurgeon
from mea.repair_rules_v4 import gerar_mutacoes_estruturais_v4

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


class _SBPRTimeout(BaseException):
    pass


class _ColetorPytest:
    def __init__(self):
        self.items = []

    def pytest_collection_modifyitems(self, items):
        self.items = list(items)


class AvaliadorSBFLRAM:
    def __init__(self, pasta: Path, prog_path: Path, test_file: str):
        self.pasta = pasta
        self.prog_path = prog_path
        self.target_file = os.path.normcase(os.path.realpath(str(prog_path)))
        self.test_file = test_file
        self.suporta_ram = False
        self.casos = []
        self.target_mod = None
        self.test_mods = set()
        self._preparar()

    def _preparar(self):
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        import importlib
        import pytest
        cwd_ant = os.getcwd()
        p_str = str(self.pasta.resolve())
        if p_str not in sys.path:
            sys.path.insert(0, p_str)
        col = _ColetorPytest()
        try:
            os.chdir(p_str)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", self.test_file], plugins=[col])
        except Exception:
            return
        finally:
            os.chdir(cwd_ant)
        if not col.items:
            return
        for mod in list(sys.modules.values()):
            mf = getattr(mod, "__file__", None)
            if mf and os.path.normcase(os.path.realpath(mf)) == self.target_file:
                self.target_mod = mod
                break
        if self.target_mod is None:
            try:
                self.target_mod = importlib.import_module(f"python_programs.{self.prog_path.stem}")
            except Exception:
                return
        for item in col.items:
            params = copy.deepcopy(item.callspec.params) if hasattr(item, "callspec") else {}
            self.casos.append((item.name, item.obj, params))
            self.test_mods.add(item.module)
        self.suporta_ram = len(self.casos) > 0

    def avaliar(self, codigo: str, coletar_sbfl: bool = True, budget_total: float = 2.0) -> dict:
        if not self.suporta_ram:
            return {"ok": False, "passed": 0, "total": 0, "sbfl": {}, "first_err": "", "var_types": {}, "params_err": {}}
        try:
            exec(compile(codigo, self.target_file, "exec"), self.target_mod.__dict__)
            for tm in self.test_mods:
                for k, v in list(self.target_mod.__dict__.items()):
                    if not k.startswith("__") and k in tm.__dict__:
                        tm.__dict__[k] = v
        except Exception as e:
            return {"ok": False, "passed": 0, "total": len(self.casos), "sbfl": {}, "first_err": str(e), "var_types": {}, "params_err": {}}

        t0 = time.perf_counter()
        passed = skipped = total_fail = 0
        pass_ln, fail_ln = {}, {}
        first_err = ""
        params_err = {}
        var_types: dict[str, str] = {}

        for _, fn, params in self.casos:
            if time.perf_counter() - t0 > budget_total:
                break
            deadline = min(t0 + budget_total, time.perf_counter() + 0.8)
            ticks = 0
            linhas_exec = set() if coletar_sbfl else None
            snap_tipos = {}

            def tracer_target(frame, event, arg):
                nonlocal ticks
                if event == "line":
                    ticks += 1
                    if ticks & 4095 == 0 and time.perf_counter() > deadline:
                        raise _SBPRTimeout()
                    if linhas_exec is not None:
                        linhas_exec.add(frame.f_lineno)
                elif coletar_sbfl and event in ("return", "exception"):
                    for vk, vv in frame.f_locals.items():
                        if not vk.startswith("__"):
                            snap_tipos[vk] = type(vv).__name__
                return tracer_target

            def tracer(frame, event, arg):
                nonlocal ticks
                if event == "call":
                    ticks += 1
                    if ticks & 1023 == 0 and time.perf_counter() > deadline:
                        raise _SBPRTimeout()
                    if frame.f_code.co_filename == self.target_file:
                        return tracer_target
                return None

            ok_caso = foi_skip = False
            try:
                sys.settrace(tracer)
                fn(**copy.deepcopy(params))
                ok_caso = True
            except _SBPRTimeout:
                if not first_err:
                    first_err = "TIMEOUT (loop infinito)"
                    params_err = params
            except BaseException as exc:
                if type(exc).__name__ == "Skipped":
                    foi_skip = True
                else:
                    if not first_err:
                        first_err = f"{type(exc).__name__}: {exc}".splitlines()[0]
                        params_err = params
            finally:
                sys.settrace(None)

            if foi_skip:
                skipped += 1
            elif ok_caso:
                passed += 1
                var_types.update(snap_tipos)
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        pass_ln[ln] = pass_ln.get(ln, 0) + 1
            else:
                total_fail += 1
                var_types.update(snap_tipos)
                if linhas_exec is not None:
                    for ln in linhas_exec:
                        fail_ln[ln] = fail_ln.get(ln, 0) + 1

        sbfl = {}
        if coletar_sbfl and total_fail > 0:
            for ln in set(fail_ln) | set(pass_ln):
                ef, ep = fail_ln.get(ln, 0), pass_ln.get(ln, 0)
                denom = math.sqrt(total_fail * (ef + ep))
                sbfl[ln] = round((ef / denom) if denom > 0 else 0.0, 2)

        efetivos = max(0, len(self.casos) - skipped)
        return {
            "ok": passed == efetivos and efetivos > 0,
            "passed": passed,
            "total": efetivos,
            "sbfl": sbfl,
            "first_err": first_err,
            "var_types": var_types,
            "params_err": params_err,
        }


def rodar_pytest(pasta: Path, test_rel: str, timeout_s: float = 5.0) -> tuple[bool, str]:
    env_limpo = os.environ.copy()
    env_limpo["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env_limpo["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", test_rel],
            cwd=str(pasta), env=env_limpo, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout_s,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"


def chamar_ollama_cirurgico(modelo: str, dossie_mea: str, tentativa: int) -> str | None:
    fence = "`" * 3
    body = json.dumps({
        "model": modelo,
        "prompt": dossie_mea,
        "stream": False,
        "keep_alive": "10m",
        "options": {
            "temperature": 0.0 if tentativa == 1 else 0.25,
            "num_ctx": 2048,
            "num_predict": 420,
        },
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40.0) as resp:
            txt = json.loads(resp.read().decode("utf-8")).get("response", "")
            blocos = re.findall(rf"{fence}(?:python)?\s*([\s\S]*?){fence}", txt)
            return blocos[-1].strip() if blocos else txt.strip()
    except Exception as e:
        print(f"   [AVISO Ollama]: {e}")
        return None


def montar_dossie_mao_beijada(prog: str, orig_code: str, diag_ram: dict, erro_ant: str = "", cod_ant: str = "") -> str:
    sbfl = diag_ram.get("sbfl", {})
    top_lns = sorted(sbfl.items(), key=lambda x: x[1], reverse=True)[:2]
    suspeitas = {ln: sc for ln, sc in top_lns if sc > 0}

    linhas_marcadas = []
    for i, ln_txt in enumerate(orig_code.splitlines(), 1):
        tag = f"  # <--- [SUSPEITA SBFL score={suspeitas[i]}]" if i in suspeitas else ""
        linhas_marcadas.append(f"{i:02d}: {ln_txt}{tag}")
    codigo_anotado = "\n".join(linhas_marcadas)

    tipos_txt = ", ".join(f"{k}: {v}" for k, v in list(diag_ram.get("var_types", {}).items())[:8]) or "nao coletado"
    caso_txt = str(diag_ram.get("params_err", {}))[:180]
    fence = "`" * 3

    extra_ant = ""
    if erro_ant and cod_ant:
        extra_ant = f"\nPrevious attempt failed ({erro_ant[:250]}):\n{fence}python\n{cod_ant}\n{fence}\nFix the exact bug on the marked line(s)!"

    return (
        f"You are fixing a 1-line or 2-line bug in Python function `{prog}`.\n"
        f"A static/dynamic analyzer already pinpointed the most suspicious line(s) with `[SUSPEITA SBFL]`.\n\n"
        f"Annotated code (keep exact function name and signature, remove line numbers and comments):\n"
        f"{fence}python\n{codigo_anotado}\n{fence}\n\n"
        f"Runtime variable types: {tipos_txt}\n"
        f"Failing test input: {caso_txt}\n"
        f"Exact test failure: {diag_ram.get('first_err', '')}\n"
        f"Tests currently passing: {diag_ram.get('passed', 0)}/{diag_ram.get('total', 0)}\n"
        f"{extra_ant}\n"
        f"Return ONLY the complete fixed Python code for `{prog}` inside a single {fence}python ... {fence} block."
    )


def tentar_resgate_nearmiss_v4(cand_llm: str, av: AvaliadorSBFLRAM, cirurgiao: MEABugSurgeon) -> tuple[bool, str, str]:
    muts = gerar_mutacoes_estruturais_v4(cand_llm, cirurgiao=cirurgiao, limite=80)
    for tupla in muts:
        cands_txt = [x for x in tupla if isinstance(x, str) and ("def " in x or "\n" in x)]
        for cm in sorted(cands_txt, key=len, reverse=True):
            try:
                compile(cm, "<nm>", "exec")
            except SyntaxError:
                continue
            if av.avaliar(cm, coletar_sbfl=False, budget_total=1.0)["ok"]:
                desc = " | ".join(str(x) for x in tupla if x is not cm)
                return True, cm, desc
    return False, cand_llm, ""


# --- Destilador AST (mesmo do Professor-Aluno v2) ---
def _eh_range(n):
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "range"


def inferir_tipos_funcao(func_node: ast.FunctionDef) -> dict[str, str]:
    tipos = {arg.arg: "ANY" for arg in func_node.args.args}
    for sub in ast.walk(func_node):
        if isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            vn = sub.targets[0].id
            if tipos.get(vn, "ANY") == "ANY":
                if isinstance(sub.value, (ast.List, ast.ListComp)):
                    tipos[vn] = "SEQ"
                elif isinstance(sub.value, ast.Constant) and isinstance(sub.value.value, (int, float)) and not isinstance(sub.value.value, bool):
                    tipos[vn] = "NUM"
        elif isinstance(sub, ast.For) and _eh_range(sub.iter) and isinstance(sub.target, ast.Name):
            tipos[sub.target.id] = "NUM"
    return tipos


def destilar_templates_de_par(entry: str, buggy_code: str, fixed_code: str) -> list[dict]:
    try:
        ta, tb = ast.parse(buggy_code), ast.parse(fixed_code)
    except SyntaxError:
        return []
    fa = next((n for n in ta.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    fb = next((n for n in tb.body if isinstance(n, ast.FunctionDef) and n.name == entry), None)
    if not fa or not fb:
        return []

    templates = []
    for ra, rb in zip([n for n in ast.walk(fa) if _eh_range(n)], [n for n in ast.walk(fb) if _eh_range(n)]):
        if len(ra.args) == len(rb.args):
            ae, be = ast.unparse(ra.args[-1]), ast.unparse(rb.args[-1])
            if be in (f"{ae} + 1", f"({ae}) + 1"):
                templates.append({"kind": "range_end_off", "delta": 1})
            elif be in (f"{ae} - 1", f"({ae}) - 1"):
                templates.append({"kind": "range_end_off", "delta": -1})

    for ca, cb in zip([n for n in ast.walk(fa) if isinstance(n, ast.Compare) and len(n.ops) == 1],
                      [n for n in ast.walk(fb) if isinstance(n, ast.Compare) and len(n.ops) == 1]):
        if type(ca.ops[0]) is not type(cb.ops[0]):
            templates.append({"kind": "cmp_swap", "from": type(ca.ops[0]).__name__, "to": type(cb.ops[0]).__name__})

    for sa, sb in zip([n for n in ast.walk(fa) if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 2],
                      [n for n in ast.walk(fb) if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and len(n.slice.elts) == 2]):
        if ast.dump(sa.slice.elts[0]) == ast.dump(sb.slice.elts[1]) and ast.dump(sa.slice.elts[1]) == ast.dump(sb.slice.elts[0]):
            templates.append({"kind": "tuple_idx_swap"})

    for ba, bb in zip([n for n in ast.walk(fa) if isinstance(n, ast.BinOp)], [n for n in ast.walk(fb) if isinstance(n, ast.BinOp)]):
        if type(ba.op) is not type(bb.op):
            templates.append({"kind": "binop_swap", "from": type(ba.op).__name__, "to": type(bb.op).__name__})

    unicos, vistos = [], set()
    for t in templates:
        k = json.dumps(t, sort_keys=True)
        if k not in vistos:
            vistos.add(k)
            unicos.append(t)
    return unicos


def aplicar_template_zero_llm(codigo: str, tpl: dict) -> list[str]:
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return []
    cands = []
    kind = tpl.get("kind")

    def _emit(t_mut):
        ast.fix_missing_locations(t_mut)
        c = ast.unparse(t_mut)
        if c.strip() != codigo.strip():
            cands.append(c)

    if kind == "range_end_off":
        op_cls = ast.Add if tpl["delta"] > 0 else ast.Sub
        for idx, n in enumerate(ast.walk(tree)):
            if _eh_range(n) and n.args:
                t2 = copy.deepcopy(tree)
                al = list(ast.walk(t2))[idx]
                al.args[-1] = ast.BinOp(left=al.args[-1], op=op_cls(), right=ast.Constant(value=abs(tpl["delta"])))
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
    return cands


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not QUIX_DIR.exists():
        print("❌ Pasta _bench_quixbugs não encontrada.")
        return

    cirurgiao = MEABugSurgeon()
    catalogo: dict[str, dict] = {}
    casos_curados_llm = []

    print("=" * 98)
    print(f"🤝 FASE 1: MEA ENTREGA DE MÃO BEIJADA (SBFL + ERRO + TIPOS) PARA O {MODELO_OLLAMA}")
    print("=" * 98, flush=True)

    with tempfile.TemporaryDirectory() as tmp:
        pasta_tmp = Path(tmp) / "quix_mao"
        shutil.copytree(QUIX_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"))

        for idx, prog in enumerate(FALTANTES, 1):
            for mk in list(sys.modules):
                if "quix_" in mk or mk.startswith(("python_programs", "python_testcases", "test_")) or mk in ("node", "conftest", "load_testdata"):
                    sys.modules.pop(mk, None)

            prog_path = pasta_tmp / "python_programs" / f"{prog}.py"
            test_rel = f"python_testcases/test_{prog}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            av = AvaliadorSBFLRAM(pasta_tmp, prog_path, test_rel)
            diag_ram = av.avaliar(orig_code, coletar_sbfl=True)
            top_sbfl = sorted(diag_ram.get("sbfl", {}).items(), key=lambda x: x[1], reverse=True)[:2]

            t0 = time.perf_counter()
            passou = False
            fixed_prof = ""
            erro_ant, cod_ant = "", ""
            detalhe_extra = ""

            for rnd in range(1, 3):
                dossie = montar_dossie_mao_beijada(prog, orig_code, diag_ram, erro_ant, cod_ant)
                cand = chamar_ollama_cirurgico(MODELO_OLLAMA, dossie, rnd)
                if not cand:
                    erro_ant = "Resposta vazia/timeout"
                    continue

                cand_curado, _, sint_ok, msg_sint = cirurgiao.curar_codigo_iterativo(cand, max_iter=4, syntax_only=True)
                if not sint_ok:
                    erro_ant, cod_ant = f"SyntaxError: {msg_sint}", cand
                    continue

                ev_c = av.avaliar(cand_curado, coletar_sbfl=False, budget_total=1.5)
                if ev_c["ok"]:
                    prog_path.write_text(cand_curado, encoding="utf-8")
                    if rodar_pytest(pasta_tmp, test_rel)[0]:
                        passou = True
                        fixed_prof = cand_curado
                        break

                # Se LLM chegou perto (near-miss), MEA tenta fechar o último passo via repair_rules_v4!
                if ev_c["passed"] > diag_ram["passed"]:
                    ok_nm, cod_nm, desc_nm = tentar_resgate_nearmiss_v4(cand_curado, av, cirurgiao)
                    if ok_nm:
                        prog_path.write_text(cod_nm, encoding="utf-8")
                        if rodar_pytest(pasta_tmp, test_rel)[0]:
                            passou = True
                            fixed_prof = cod_nm
                            detalhe_extra = f" + Resgate Near-Miss MEA ({desc_nm})"
                            break

                erro_ant = f"Passou {ev_c['passed']}/{ev_c['total']} ({ev_c['first_err']})"
                cod_ant = cand_curado

            prog_path.write_text(orig_code, encoding="utf-8")
            ms = round((time.perf_counter() - t0) * 1000, 1)

            if passou:
                tpls = destilar_templates_de_par(prog, orig_code, fixed_prof)
                for tpl in tpls:
                    tid = f"qxtpl_{abs(hash(json.dumps(tpl, sort_keys=True))) % 10**8:08d}"
                    catalogo[tid] = tpl
                casos_curados_llm.append(prog)
                kinds_txt = ", ".join(t["kind"] for t in tpls) if tpls else "reescrita multi-linha"
                print(f"[{idx}/5] [{prog:<22}] ✅ OK ({ms:7.1f} ms | SBFL={top_sbfl}){detalhe_extra} -> +{len(tpls)} tpls [{kinds_txt}]", flush=True)
            else:
                print(f"[{idx}/5] [{prog:<22}] ❌ FALHA ({ms:7.1f} ms | SBFL={top_sbfl}) -> {erro_ant[:85]}", flush=True)

        CATALOGO_QUIX.write_text(json.dumps(catalogo, indent=2, ensure_ascii=False), encoding="utf-8")

        # ======================================================================
        # FASE 2: DESLIGA A LLM -> RE-TESTA ZERO-LLM NAS MESMAS TAREFAS
        # ======================================================================
        print("\n" + "=" * 98)
        print(f"⚡ FASE 2: LLM DESLIGADA! RE-TESTANDO ZERO-LLM NAS MESMAS TAREFAS ({len(catalogo)} template(s))")
        print("=" * 98, flush=True)

        revalidados = 0
        for prog in FALTANTES:
            prog_path = pasta_tmp / "python_programs" / f"{prog}.py"
            test_rel = f"python_testcases/test_{prog}.py"
            orig_code = prog_path.read_text(encoding="utf-8-sig")

            t0_z = time.perf_counter()
            ok_z = False
            regra_z = ""
            for tid, tpl in catalogo.items():
                for cand in aplicar_template_zero_llm(orig_code, tpl):
                    prog_path.write_text(cand, encoding="utf-8")
                    if rodar_pytest(pasta_tmp, test_rel, timeout_s=4.0)[0]:
                        ok_z = True
                        regra_z = f"{tid} ({tpl['kind']})"
                        break
                if ok_z:
                    break
            prog_path.write_text(orig_code, encoding="utf-8")
            ms_z = round((time.perf_counter() - t0_z) * 1000, 1)
            if ok_z:
                revalidados += 1
                print(f"   ✅ [{prog:<22}] ZERO-LLM em {ms_z:6.1f} ms via {regra_z}", flush=True)
            else:
                print(f"   ❌ [{prog:<22}] Sem template abstrato aplicável ({ms_z:6.1f} ms)", flush=True)

    # ==========================================================================
    # FASE 3: GENERALIZAÇÃO EM FUNÇÃO INÉDITA (100% ZERO-LLM)
    # ==========================================================================
    print("\n" + "=" * 98)
    print("🧪 FASE 3: GENERALIZAÇÃO ZERO-LLM EM FUNÇÃO INÉDITA (somar_inclusivo)")
    print("=" * 98)
    cod_in = "def somar_inclusivo(n):\n    total = 0\n    for i in range(0, n):\n        total += i\n    return total\n"
    orac_in = "assert somar_inclusivo(5) == 15 and somar_inclusivo(1) == 1"
    gen_ok = False
    t0_g = time.perf_counter()
    for tid, tpl in catalogo.items():
        for cand in aplicar_template_zero_llm(cod_in, tpl):
            try:
                exec(cand + "\n" + orac_in, {})
                gen_ok = True
                print(f"   ✅ Generalizou em {round((time.perf_counter() - t0_g)*1000, 2)} ms via {tid} ({tpl['kind']})!")
                print(cand.strip())
                break
            except Exception:
                continue
        if gen_ok:
            break
    if not gen_ok:
        print("   ⚠️ Nenhum template aprendido se aplicou a `somar_inclusivo`.")

    print("\n" + "=" * 98)
    print(f"🏆 PLACAR: Base 35/40 | Mão Beijada 1.5B: {len(casos_curados_llm)}/5 | Re-teste Zero-LLM: {revalidados}/5 (Total Zero-LLM: {35 + revalidados}/40)")
    print("=" * 98)


if __name__ == "__main__":
    main()