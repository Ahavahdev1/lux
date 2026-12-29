# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA REPAIR ENGINE v4 — FACHADA OFICIAL (CHAT MEA v6 + AUDITORIA + DESTILADOR)
==============================================================================
"""
import ast
import contextlib
import difflib
import io
import math
import re
import sys
import time
from pathlib import Path

from mea import (
    BIN_SWAPS,
    DISPATCH_V4,
    DestiladorAST,
    DreamTrainer,
    EpisodicQRAG,
    QuantumFractalMemory1M,
    OllamaTeacher,
    QuantumBrain,
    gerar_mutacoes_estruturais_v4,
)
from mea.distiller import OllamaTeacher

try:
    import run_quixbugs_scientific_audit as rq
except Exception:
    rq = None


class SBPRTimeout(Exception):
    pass


def analisar_codigo_ast(codigo: str, titulo: str = "codigo") -> str:
    linhas = codigo.splitlines()
    try:
        tree = ast.parse(codigo)
    except SyntaxError as e:
        return (
            f"=== RAIO-X AST: `{titulo}` ===\n"
            f"[ERRO DE SINTAXE] Linha {e.lineno}, Col {e.offset}: {e.msg}\n"
            f"  >> {e.text.strip() if e.text else ''}"
        )
    imports, classes, funcoes, asserts, globais, avisos = [], [], [], [], [], []
    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.extend(a.name + (f" as {a.asname}" if a.asname else "") for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(f"from {node.module or ''} import {', '.join(a.name for a in node.names)}")
        elif isinstance(node, ast.ClassDef):
            ms = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes.append(f"class {node.name} (L{node.lineno}) -> metodos: {ms or 'nenhum'}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = [a.arg for a in node.args.args]
            for d in node.args.defaults:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    avisos.append(f"L{node.lineno}: `{node.name}` usa argumento padrao mutavel.")
            loops = sum(1 for n in ast.walk(node) if isinstance(n, (ast.For, ast.While)))
            ifs = sum(1 for n in ast.walk(node) if isinstance(n, ast.If))
            funcoes.append(f"def {node.name}({', '.join(args)}) [L{node.lineno}-L{getattr(node,'end_lineno',node.lineno)}] | loops={loops}, ifs={ifs}")
        elif isinstance(node, ast.Assert):
            asserts.append(f"L{node.lineno}: {ast.unparse(node)}")
        elif isinstance(node, ast.Assign):
            globais.extend(t.id for t in node.targets if isinstance(t, ast.Name))
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            avisos.append(f"L{node.lineno}: `except:` generico sem tipo.")
    rel = [
        f"=== RAIO-X AST: `{titulo}` ({len(linhas)} linhas) ===",
        f"Imports ({len(imports)}): {', '.join(imports) if imports else 'nenhum'}",
        f"Globais ({len(globais)}): {', '.join(globais) if globais else 'nenhuma'}",
    ]
    if classes:
        rel.append("Classes:")
        rel.extend(f"  - {c}" for c in classes)
    if funcoes:
        rel.append(f"Funcoes ({len(funcoes)}):")
        rel.extend(f"  - {f}" for f in funcoes)
    if asserts:
        rel.append(f"Asserts ({len(asserts)}):")
        rel.extend(f"  - {a}" for a in asserts)
    if avisos:
        rel.append("Alertas Estaticos:")
        rel.extend(f"  [!] {a}" for a in avisos)
    return "\n".join(rel)


def _exec_budget(codigo: str, budget_s: float = 1.5) -> tuple[bool, str]:
    deadline = time.perf_counter() + budget_s
    ticks = 0
    def tracer(frame, event, arg):
        nonlocal ticks
        if event in ("line", "call"):
            ticks += 1
            if ticks & 2047 == 0 and time.perf_counter() > deadline:
                raise SBPRTimeout()
        return tracer
    buf = io.StringIO()
    try:
        sys.settrace(tracer)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(compile(codigo, "<mea_repair>", "exec"), {"__name__": "__main__"})
        return True, ""
    except SBPRTimeout:
        return False, "SBPRTimeout"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        sys.settrace(None)


def _avaliar_inline_ou_par(codigo_prog: str, codigo_tests: str | None = None) -> tuple[bool, int, int, str]:
    try:
        if codigo_tests is None:
            tf = ast.parse(codigo_prog)
            defs = [n for n in tf.body if not isinstance(n, ast.Assert)]
            asserts = [n for n in tf.body if isinstance(n, ast.Assert)]
            if not asserts:
                ok, err = _exec_budget(codigo_prog)
                return ok, (1 if ok else 0), 1, err
            base_code = ast.unparse(ast.Module(body=defs, type_ignores=[]))
            tree_t = ast.Module(body=asserts, type_ignores=[])
        else:
            base_code = codigo_prog
            tree_t = ast.parse(codigo_tests)
    except SyntaxError as e:
        return False, 0, 1, f"SyntaxError: {e}"

    asserts_t = [n for n in tree_t.body if isinstance(n, ast.Assert)]
    outros_t = [n for n in tree_t.body if not isinstance(n, ast.Assert)]
    if asserts_t and not outros_t:
        ns = {"__name__": "__main__"}
        buf = io.StringIO()
        t_start = time.perf_counter()
        budget_total = 1.5

        def _exec_com_budget(code_str: str, tag: str, timeout_s: float):
            deadline = min(t_start + budget_total, time.perf_counter() + timeout_s)
            ticks = 0
            def tracer(frame, event, arg):
                nonlocal ticks
                if event in ("line", "call"):
                    ticks += 1
                    if ticks & 2047 == 0 and time.perf_counter() > deadline:
                        raise SBPRTimeout()
                return tracer
            try:
                sys.settrace(tracer)
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    exec(compile(code_str, tag, "exec"), ns)
            finally:
                sys.settrace(None)

        try:
            _exec_com_budget(base_code, "<mea_prog>", 0.8)
        except SBPRTimeout:
            return False, 0, len(asserts_t), "SBPRTimeout"
        except Exception as e:
            return False, 0, len(asserts_t), f"{type(e).__name__}: {e}"
        ok_c, err0 = 0, ""
        for a in asserts_t:
            if (time.perf_counter() - t_start) > budget_total:
                if not err0:
                    err0 = "SBPRTimeout"
                break
            ac = ast.unparse(a)
            try:
                _exec_com_budget(ac, "<mea_assert>", 0.35)
                ok_c += 1
            except SBPRTimeout:
                if not err0:
                    err0 = f"SBPRTimeout ({ac})"
                break
            except Exception as e:
                if not err0:
                    err0 = f"{type(e).__name__} ({ac}): {e}"
        return ok_c == len(asserts_t), ok_c, len(asserts_t), err0

    comb = base_code + "\n\n" + (codigo_tests or "")
    tfns = [n.name for n in tree_t.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_") and not n.args.args]
    if tfns:
        comb += "\n\n" + "\n".join(f"{fn}()" for fn in tfns)
    ok, err = _exec_budget(comb)
    return ok, (1 if ok else 0), 1, err


def _gerar_diff(antes: str, depois: str, na: str, nb: str) -> str:
    return "\n".join(difflib.unified_diff(antes.splitlines(), depois.splitlines(), fromfile=na, tofile=nb, lineterm=""))


def _executar_pipeline_reparo(
    eqrag: EpisodicQRAG,
    orig_code: str,
    avaliar_fn,
    allow_ollama: bool = False,
    cirurgiao=None,
    ln_prio: int | None = None,
) -> tuple[dict, str]:
    t0 = time.perf_counter()
    anneals = 0
    qrag_ref = eqrag.base_qrag if (eqrag is not None and hasattr(eqrag, "base_qrag")) else None
    destilador = DestiladorAST()
    if not destilador.padroes:
        DreamTrainer(qrag=qrag_ref).treinar_rapido()
        destilador = DestiladorAST()

    ok0, p0, tot0, err0 = avaliar_fn(orig_code)
    if ok0:
        return {
            "ok": True, "tipo": "JA_PASSA", "orig_code": orig_code, "fixed_code": orig_code,
            "desc": "Todos os testes ja passam", "anneals": 0, "ms": round((time.perf_counter() - t0) * 1000, 2),
            "fit": f"{p0}/{tot0}",
        }, ""

    # 1. Reuso O(1) via regras destiladas anteriormente
    for cand, rid, desc in destilador.gerar_candidatos(orig_code, ignorar_asserts=True, erro_txt=err0, qrag=qrag_ref):
        anneals += 1
        ok, _, tot, _ = avaliar_fn(cand)
        if ok:
            if eqrag is not None:
                eqrag.record_outcome(orig_code, err0, {}, rid, True)
            return {
                "ok": True, "tipo": "DISTILLED", "orig_code": orig_code, "fixed_code": cand,
                "desc": desc, "anneals": anneals, "ms": round((time.perf_counter() - t0) * 1000, 2),
                "fit": f"{tot}/{tot}",
            }, _gerar_diff(orig_code, cand, "original.py", "fixed.py")

    # 2. Mutações estruturais v4 (inclui as 40/40 do QuixBugs + prioridades do EpisodicQRAG)
    _, regras_ep, _ = eqrag.recall(orig_code, err0) if eqrag is not None else ({}, set(), 0.0)
    cands = gerar_mutacoes_estruturais_v4(orig_code, cirurgiao=cirurgiao, ln_prio=ln_prio, ignorar_asserts=True)
    if regras_ep:
        cands.sort(key=lambda x: 0 if x[1] in regras_ep else 1)

    best_p = p0
    for cand, rid, desc in cands:
        anneals += 1
        ok, passed, tot, _ = avaliar_fn(cand)
        if ok:
            if eqrag is not None:
                eqrag.record_outcome(orig_code, err0, {}, rid, True)
            destilador.destilar_e_salvar(orig_code, cand, origem=rid, erro_txt=err0)
            return {
                "ok": True, "tipo": "AST_V4", "orig_code": orig_code, "fixed_code": cand,
                "desc": desc, "anneals": anneals, "ms": round((time.perf_counter() - t0) * 1000, 2),
                "fit": f"{tot}/{tot}",
            }, _gerar_diff(orig_code, cand, "original.py", "fixed.py")
        if passed > best_p:
            best_p = passed

    # 3. Fallback opcional Professor Ollama + Destilacao (desligado por padrao em benchmarks puros)
    if allow_ollama:
        teacher = OllamaTeacher()
        sug = teacher.propor_correcao(orig_code, err0)
        if sug:
            anneals += 1
            ok_o, p_o, tot_o, _ = avaliar_fn(sug)
            if ok_o:
                destilador.destilar_e_salvar(orig_code, sug, origem="OLLAMA_TEACHER")
                if eqrag is not None:
                    eqrag.record_outcome(orig_code, err0, {}, "teacher:ollama", True)
                return {
                    "ok": True, "tipo": "OLLAMA", "orig_code": orig_code, "fixed_code": sug,
                    "desc": "Corrigido via Ollama + Destilado", "anneals": anneals,
                    "ms": round((time.perf_counter() - t0) * 1000, 2), "fit": f"{tot_o}/{tot_o}",
                }, _gerar_diff(orig_code, sug, "original.py", "fixed.py")
            # Near-miss do Ollama: tenta finalizar com 1 passo da MEA
            if p_o >= best_p:
                for cand2, rid2, desc2 in gerar_mutacoes_estruturais_v4(sug, cirurgiao=cirurgiao, limite=40):
                    anneals += 1
                    ok2, _, tot2, _ = avaliar_fn(cand2)
                    if ok2:
                        destilador.destilar_e_salvar(orig_code, cand2, origem="HYBRID_OLLAMA_MEA")
                        return {
                            "ok": True, "tipo": "HYBRID", "orig_code": orig_code, "fixed_code": cand2,
                            "desc": f"Ollama + {desc2}", "anneals": anneals,
                            "ms": round((time.perf_counter() - t0) * 1000, 2), "fit": f"{tot2}/{tot2}",
                        }, _gerar_diff(orig_code, cand2, "original.py", "fixed.py")

    return {
        "ok": False, "tipo": "FALHA", "orig_code": orig_code, "sintoma": err0,
        "fit": f"{best_p}/{tot0}", "anneals": anneals, "ms": round((time.perf_counter() - t0) * 1000, 2),
    }, ""


def reparar_codigo_inline(eqrag: EpisodicQRAG, codigo: str, allow_ollama: bool = True) -> tuple[dict, str]:
    return _executar_pipeline_reparo(
        eqrag, codigo,
        avaliar_fn=lambda c: _avaliar_inline_ou_par(c, None),
        allow_ollama=allow_ollama,
    )


def reparar_arquivos(eqrag: EpisodicQRAG, p_prog: Path, p_test: Path, allow_ollama: bool = True) -> tuple[dict, str]:
    cod_p = Path(p_prog).read_text(encoding="utf-8-sig")
    cod_t = Path(p_test).read_text(encoding="utf-8-sig")
    res, diff = _executar_pipeline_reparo(
        eqrag, cod_p,
        avaliar_fn=lambda c: _avaliar_inline_ou_par(c, cod_t),
        allow_ollama=allow_ollama,
    )
    if res.get("ok") and diff:
        diff = _gerar_diff(cod_p, res["fixed_code"], str(p_prog), f"{Path(p_prog).stem}_fixed.py")
    return res, diff


def resolver_prog_e_teste(
    eqrag: EpisodicQRAG,
    pasta_tmp: Path,
    prog_file: Path,
    test_rel: str,
    allow_ollama: bool = False,
) -> dict:
    """
    Interface oficial para benchmarks (QuixBugs / HumanEvalFix 164 casos).
    """
    pasta_tmp, prog_file = Path(pasta_tmp), Path(prog_file)
    orig_code = prog_file.read_text(encoding="utf-8-sig")
    cirurgiao = rq.MEABugSurgeonQuix() if rq is not None and hasattr(rq, "MEABugSurgeonQuix") else None
    ln_prio = None
    teve_timeout_sub = False

    # Estagio 1A: Crash AST (quando rq disponivel)
    if rq is not None and cirurgiao is not None:
        modif = False
        ultimo_cod = orig_code
        for r in range(1, 4):
            ok_sub, saida, timed_out = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=4.0)
            if ok_sub and modif:
                rq.escrever_seguro(prog_file, orig_code)
                if eqrag is not None:
                    eqrag.record_outcome(orig_code, "RUNTIME_EXC", {}, "crash:runtime_ast", True)
                return {
                    "ok": True, "tipo": "CRASH", "orig_code": orig_code, "fixed_code": ultimo_cod,
                    "desc": "Crash AST Curation", "anneals": 0, "fit": "1/1",
                }
            matches = re.findall(rf"{re.escape(prog_file.stem)}\.py:(\d+):", saida)
            if matches and ln_prio is None:
                ln_prio = int(matches[-1])
            if timed_out:
                teve_timeout_sub = True
                break
            err_m = re.findall(r"^E\s+([A-Za-z0-9_]+(?:Error|Exception):.*)$", saida, flags=re.MULTILINE)
            if not matches or not err_m:
                break
            cod_at = prog_file.read_text(encoding="utf-8-sig")
            nc, diag = cirurgiao._curar_extremo_ast(cod_at, err_m[-1].strip(), int(matches[-1]))
            if not diag:
                eo = cirurgiao._instanciar_excecao(err_m[-1].strip())
                if eo:
                    nc, diag = cirurgiao._curar_runtime_ast(cod_at, eo, int(matches[-1]), {})
            if not diag or nc == cod_at:
                break
            rq.escrever_seguro(prog_file, nc)
            ultimo_cod = nc
            modif = True
        if modif:
            rq.escrever_seguro(prog_file, orig_code)

    bloquear_ram = teve_timeout_sub and ("eval(" in orig_code or "exec(" in orig_code or "compile(" in orig_code)
    av = rq.AvaliadorRapidoRAM(pasta_tmp, prog_file, test_rel) if (rq is not None and not bloquear_ram) else None

    baseline_timeout = [False, 0]
    def avaliar_projeto(cand: str) -> tuple[bool, int, int, str]:
        if av is not None and av.suporta_ram:
            ev = av.avaliar(cand, coletar_sbfl=False, budget_total=1.2)
            if cand == orig_code:
                baseline_timeout[0] = bool(ev.get("had_timeout"))
                baseline_timeout[1] = int(ev.get("passed", 0))
            pode_confirmar_timeout = (
                ev.get("had_timeout")
                and ev["passed"] > baseline_timeout[1]
                and (baseline_timeout[0] or ev["passed"] >= max(1, ev["total"] - 2))
            )
            if ev["ok"] or pode_confirmar_timeout:
                rq.escrever_seguro(prog_file, cand)
                ok_py, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=3.5)
                rq.escrever_seguro(prog_file, orig_code)
                if ok_py:
                    return True, ev["total"], ev["total"], ""
            err_s = str(ev["first_err"][0]) if ev.get("first_err") else ""
            return False, ev["passed"], ev["total"], err_s
        # Fallback pytest direto
        if rq is not None:
            rq.escrever_seguro(prog_file, cand)
            ok_py, out_py, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=3.0)
            rq.escrever_seguro(prog_file, orig_code)
            return ok_py, (1 if ok_py else 0), 1, out_py[-120:] if not ok_py else ""
        return False, 0, 1, "Avaliador indisponivel"

    try:
        res, _ = _executar_pipeline_reparo(
            eqrag, orig_code, avaliar_fn=avaliar_projeto,
            allow_ollama=allow_ollama, cirurgiao=cirurgiao, ln_prio=ln_prio,
        )
        if not res.get("ok") and not bloquear_ram:
            try:
                import run_humanevalfix_v3 as hv3
                res_v3 = hv3.resolver_caso_v3(eqrag, pasta_tmp, prog_file.stem, test_rel)
                if res_v3.get("ok"):
                    DestiladorAST().destilar_e_salvar(orig_code, res_v3["fixed_code"], origem=res_v3.get("tipo", "QUBO_V3"))
                    res_v3["anneals"] = res.get("anneals", 0) + res_v3.get("anneals", 0)
                    return res_v3
            except Exception:
                pass
        return res
    finally:
        if rq is not None:
            rq.escrever_seguro(prog_file, orig_code)
        else:
            prog_file.write_text(orig_code, encoding="utf-8")
