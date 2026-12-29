# -*- coding: utf-8 -*-
"""Audita os diffs salvos em _baseline_patches/ contra correct_python_programs/."""

import ast
import difflib
import re
import sys
from pathlib import Path

PATCHES_DIR = Path("_baseline_patches")
BUGGY_DIR = Path("_bench_quixbugs/python_programs")
CORRECT_DIR = Path("_bench_quixbugs/correct_python_programs")
REPORT_FILE = Path("audit_patches_report.txt")


def aplicar_unified_diff(orig_lines: list[str], diff_text: str) -> str:
    lines = diff_text.splitlines()
    if not lines:
        return "\n".join(orig_lines)

    out = []
    orig_idx = 0
    i = 0
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

    while i < len(lines):
        line = lines[i]
        if line.startswith(("--- ", "+++ ")):
            i += 1
            continue
        m = hunk_re.match(line)
        if not m:
            i += 1
            continue

        start1 = int(m.group(1))
        alvo_idx = max(0, start1 - 1) if start1 > 0 else 0
        while orig_idx < alvo_idx and orig_idx < len(orig_lines):
            out.append(orig_lines[orig_idx])
            orig_idx += 1

        i += 1
        while i < len(lines) and not lines[i].startswith("@@ "):
            hl = lines[i]
            if hl.startswith(" "):
                if orig_idx < len(orig_lines):
                    out.append(orig_lines[orig_idx])
                    orig_idx += 1
                else:
                    out.append(hl[1:])
            elif hl.startswith("-"):
                orig_idx += 1
            elif hl.startswith("+"):
                out.append(hl[1:])
            elif hl.startswith("\\"):
                pass
            i += 1

    while orig_idx < len(orig_lines):
        out.append(orig_lines[orig_idx])
        orig_idx += 1

    return "\n".join(out)


def ast_normalizada(codigo: str) -> str | None:
    try:
        tree = ast.parse(codigo)
    except SyntaxError:
        return None

    def limpar_docs(body: list[ast.stmt]) -> list[ast.stmt]:
        novo = []
        for idx, st in enumerate(body):
            if idx == 0 and isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue
            # Em QuixBugs o bloco de especificação costuma ficar no final do módulo como docstring
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue
            novo.append(st)
        return novo

    tree.body = limpar_docs(tree.body)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            node.body = limpar_docs(node.body)

    return ast.dump(tree, include_attributes=False)


def diff_curto(a_txt: str, b_txt: str, label_a: str, label_b: str) -> list[str]:
    return list(
        difflib.unified_diff(
            a_txt.splitlines(),
            b_txt.splitlines(),
            fromfile=label_a,
            tofile=label_b,
            lineterm="",
            n=1,
        )
    )


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not PATCHES_DIR.exists():
        print(f"Pasta não encontrada: {PATCHES_DIR}")
        return

    diffs = sorted(PATCHES_DIR.glob("*.diff"))
    if not diffs:
        print(f"Nenhum .diff encontrado em {PATCHES_DIR}")
        return

    tem_gabarito = CORRECT_DIR.exists()
    exatos = []
    divergentes = []
    sem_gabarito = []

    linhas_rel = []
    def log(msg=""):
        print(msg)
        linhas_rel.append(msg)

    log("=" * 100)
    log(f"AUDITORIA DE CORRETUDE SEMÂNTICA ({len(diffs)} patches em {PATCHES_DIR})")
    log(f"Gabarito disponível: {'SIM (' + str(CORRECT_DIR) + ')' if tem_gabarito else 'NÃO'}")
    log("=" * 100)

    for dp in diffs:
        prog = dp.stem
        buggy_path = BUGGY_DIR / f"{prog}.py"
        if not buggy_path.exists():
            continue

        buggy_txt = buggy_path.read_text(encoding="utf-8-sig")
        diff_txt = dp.read_text(encoding="utf-8-sig")
        patch_txt = aplicar_unified_diff(buggy_txt.splitlines(), diff_txt)

        if not tem_gabarito or not (CORRECT_DIR / f"{prog}.py").exists():
            sem_gabarito.append((prog, diff_txt))
            continue

        correct_txt = (CORRECT_DIR / f"{prog}.py").read_text(encoding="utf-8-sig")
        ast_p = ast_normalizada(patch_txt)
        ast_c = ast_normalizada(correct_txt)

        if ast_p is not None and ast_p == ast_c:
            exatos.append(prog)
            log(f"✅ [EXATO     ] {prog}")
        else:
            divergentes.append((prog, buggy_txt, patch_txt, correct_txt))
            log(f"⚠️ [DIVERGENTE] {prog}")

    log("\n" + "=" * 100)
    log("RESUMO FINAL")
    log("=" * 100)
    if tem_gabarito:
        tot = len(exatos) + len(divergentes)
        log(f"✅ Patches Exatos (AST idêntica ao gabarito) : {len(exatos)}/{tot}")
        log(f"⚠️ Patches Divergentes (inspecionar abaixo)  : {len(divergentes)}/{tot}")
    else:
        log(f"ℹ️ Sem pasta correct_python_programs; listando {len(sem_gabarito)} diffs.")

    if divergentes:
        log("\n" + "=" * 100)
        log("DETALHE DOS PATCHES DIVERGENTES (PATCH GERADO vs. GABARITO)")
        log("=" * 100)
        for prog, buggy_txt, patch_txt, correct_txt in divergentes:
            log(f"\n--- {prog} ---")
            log("[PATCH GERADO]:")
            for l in diff_curto(buggy_txt, patch_txt, f"buggy/{prog}.py", f"patch/{prog}.py"):
                log("  " + l)
            log("[GABARITO OFICIAL]:")
            for l in diff_curto(buggy_txt, correct_txt, f"buggy/{prog}.py", f"correct/{prog}.py"):
                log("  " + l)

    if sem_gabarito:
        for prog, dtxt in sem_gabarito:
            log(f"\n--- {prog} ---")
            log(dtxt.strip())

    REPORT_FILE.write_text("\n".join(linhas_rel) + "\n", encoding="utf-8")
    print(f"\nRelatório salvo em: {REPORT_FILE.resolve()}")


if __name__ == "__main__":
    main()