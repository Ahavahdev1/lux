# -*- coding: utf-8 -*-
"""
SONDAGEM EMPÍRICA AIME 2026 — HARNESS DE AUDITORIA E PROFILING TAXONÔMICO (ZERO-LLM)
Executa sobre o motor existente sem modificar nenhuma linha de código.
Mapeia a distribuição real do benchmark para orientar o desenvolvimento com base em dados.
"""

import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from datasets import load_dataset
from mea_math_engine_zero_llm import normalizar_latex, resolver_zero_llm

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def classificar_familia_matematica(enunciado: str) -> str:
    """Classifica deterministicamente o domínio matemático pelo conteúdo léxico/LaTeX."""
    low = enunciado.lower()

    # Geometria Euclidiana
    if any(k in low for k in ["triangle", "circle", "radius", "area", "angle", "polygon", "quadrilateral", r"\triangle", r"\angle"]):
        return "Geometria Euclidiana"

    # Polinômios, Raízes e Funções Reais
    if any(k in low for k in ["polynomial", "roots", "degree", "coefficients", "f(x)", "minimum value", "maximum value"]):
        return "Álgebra / Polinômios / Funções"

    # Teoria dos Números / Congruências / Diofantina
    if any(k in low for k in ["prime", "divisible", "remainder", "gcd", "lcm", "mod", "integers", "modulo", "digits"]):
        return "Teoria dos Números"

    # Combinatória / Probabilidade / Grafos
    if any(k in low for k in ["probability", "ways", "permutation", "combination", "subset", "arrangement", "grid", "tournament"]):
        return "Combinatória / Probabilidade"

    # Sequências e Séries
    if any(k in low for k in ["sequence", "series", "a_n", "sum_{", "arithmetic progression", "geometric progression"]):
        return "Sequências / Séries"

    return "Álgebra Geral / Outros"


def normalizar_numero(val: Any) -> str:
    s = str(val).strip().replace(",", "").replace(" ", "").replace("$", "")
    if re.fullmatch(r"[-+]?\d+\.0+", s):
        s = s.split(".", 1)[0]
    if re.fullmatch(r"[-+]?\d+", s):
        return str(int(s))
    return s


def main():
    print("=" * 96)
    print("SONDAGEM FORENSE EMPÍRICA: BENCHMARK MathArena / AIME 2026 (N=30)")
    print("Auditoria passiva do motor `mea_math_engine_zero_llm.py` sem alteração de código")
    print("=" * 96)

    t_inicio = time.perf_counter()
    ds = load_dataset("MathArena/aime_2026", split="train")

    resultados = []
    acertos = 0
    familias = Counter()
    status_counter = Counter()

    for i, row in enumerate(ds, 1):
        prob = str(row.get("problem", "")).strip()
        gold = normalizar_numero(row.get("answer", ""))
        idx = row.get("problem_idx", i)

        familia = classificar_familia_matematica(prob)
        familias[familia] += 1

        t0 = time.perf_counter()
        pred, ms, status, _ = resolver_zero_llm(prob)
        pred_norm = normalizar_numero(pred) if pred else None

        passou = (pred_norm is not None) and (pred_norm == gold)
        acertos += int(passou)
        tag = "PASS" if passou else ("FAIL" if pred_norm else "OOD ")

        status_counter[status.split()[0]] += 1

        resumo_enunciado = normalizar_latex(prob)[:75] + "..."
        print(f"[{i:02d}/30] [{tag}] {idx:<14} | Gold: {gold:<4} | Pred: {str(pred_norm):<4} | {ms:5.1f} ms | {familia:<26} | Status: {status}")

        resultados.append({
            "idx": idx,
            "familia": familia,
            "gold": gold,
            "pred": pred_norm,
            "passou": passou,
            "status": status,
            "latencia_ms": ms,
            "preview": resumo_enunciado,
            "enunciado_bruto": prob
        })

    tempo_total_ms = (time.perf_counter() - t_inicio) * 1000

    print("\n" + "=" * 96)
    print(f"RESUMO DA AUDITORIA EMPÍRICA (30 QUESTÕES AVALIADAS EM {tempo_total_ms:.1f} ms):")
    print("=" * 96)
    print(f"• Acertos Imediatos: {acertos}/30 ({(acertos/30)*100:.1f}%)")
    print(f"• Taxa de OOD (Fora de Domínio atual): {status_counter['OOD_SEM_REGRA_IR']}/30")
    print("\nDISTRIBUIÇÃO REAL DAS 30 QUESTÕES DO AIME 2026 POR FAMÍLIA:")
    for fam, count in familias.most_common():
        pct = (count / len(ds)) * 100
        print(f"  - {fam:<30}: {count:02d} questões ({pct:5.1f}%)")

    # Salva relatório para auditoria futura
    relatorio = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(ds),
        "acertos": acertos,
        "distribuicao_familias": dict(familias),
        "distribuicao_status": dict(status_counter),
        "tempo_total_ms": tempo_total_ms,
        "detalhes": resultados
    }
    Path("relatorio_auditoria_aime2026.json").write_text(json.dumps(relatorio, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Relatório forense exportado para: relatorio_auditoria_aime2026.json")


if __name__ == "__main__":
    main()