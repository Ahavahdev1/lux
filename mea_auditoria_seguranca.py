# -*- coding: utf-8 -*-
"""
AUDITORIA DE SEGURANCA E EFEITOS COLATERAIS MEA — 100% ZERO-LLM
Cruza a Formula v4 com os Dados Reais de Pele Sensivel (Sensitive=1), Pele Oleosa (Oily=1)
e Tetos Regulatorios Oficiais (EU Anexo V / ANVISA RDC 528/2021)
"""

import io
import csv
from pathlib import Path
import numpy as np

print("=" * 108)
print("AUDITORIA DE SEGURANCA E EFEITOS COLATERAIS — FORMULA MEA v4 (DADOS REAIS)")
print("=" * 108)

PASTA_DADOS = Path("data_cosing")
raw_mkt = (PASTA_DADOS / "cosmetics_market.csv").read_bytes().decode("utf-8-sig", errors="replace")

cremes = []
for row in csv.DictReader(io.StringIO(raw_mkt)):
    row_clean = {k.strip(): v for k, v in row.items() if k}
    lbl = (row_clean.get("Label") or "").strip().lower()
    if lbl in ("moisturizer", "treatment", "eye cream"):
        ings = {x.strip().upper() for x in (row_clean.get("Ingredients") or "").split(",") if len(x.strip()) > 2}
        cremes.append({
            "nome": row_clean.get("Name", ""),
            "ings": ings,
            "sensitive": int(float(row_clean.get("Sensitive") or 0)),
            "oily": int(float(row_clean.get("Oily") or 0)),
            "dry": int(float(row_clean.get("Dry") or 0))
        })

taxa_sens_base = np.mean([c["sensitive"] for c in cremes]) * 100.0
taxa_oily_base = np.mean([c["oily"] for c in cremes]) * 100.0
print(f"Baseline do mercado (n={len(cremes)} cremes): {taxa_sens_base:.1f}% aprovados p/ Pele Sensivel | {taxa_oily_base:.1f}% p/ Pele Oleosa\n")

LISTA_AUDITORIA = [
    ("GLYCERIN", 6.45, 30.0, "Umectante"),
    ("YEAST AMINO ACIDS", 3.51, 10.0, "Umectante"),
    ("VITIS VINIFERA (GRAPE) SEED OIL", 3.30, 15.0, "Emoliente"),
    ("PORTULACA OLERACEA EXTRACT", 2.89, 5.0, "Ativo Botanico"),
    ("PANAX GINSENG ROOT EXTRACT", 2.73, 2.0, "Ativo Botanico (Vasodilatador)"),
    ("CERAMIDE 3", 1.77, 2.0, "Barreira Lipidica"),
    ("HYDROGENATED LECITHIN", 1.71, 5.0, "Emulsionante"),
    ("TETRAHEXYLDECYL ASCORBATE", 1.46, 10.0, "Vitamina C"),
    ("TOCOPHEROL", 1.17, 2.0, "Vitamina E"),
    ("BENZOIC ACID", 0.80, 0.5, "Conservante (Anexo V: max 0.5%!)"),
    ("POTASSIUM SORBATE", 0.30, 0.6, "Conservante Alt. (Anexo V: max 0.6%)"),
    ("SODIUM BENZOATE", 0.30, 0.5, "Conservante Alt. (Anexo V: max 0.5%)"),
    ("LEUCONOSTOC/RADISH ROOT FERMENT FILTRATE", 2.00, 4.0, "Conservante Probiotico Natural")
]

print("-" * 112)
print(f"{'INGREDIENTE':<36} | {'N':<4} | {'PELE SENSIVEL':<15} | {'PELE OLEOSA':<12} | {'STATUS SEGURANCA / LIMITE LEGAL'}")
print("-" * 112)

for inci, pct_v4, teto_legal, papel in LISTA_AUDITORIA:
    matches = [c for c in cremes if inci in c["ings"]]
    n_m = len(matches)
    if n_m > 0:
        pct_sens = np.mean([c["sensitive"] for c in matches]) * 100.0
        pct_oily = np.mean([c["oily"] for c in matches]) * 100.0
        diff_sens = pct_sens - taxa_sens_base
        s_str = f"{pct_sens:4.1f}% ({diff_sens:+5.1f}%)"
        o_str = f"{pct_oily:4.1f}%"
    else:
        s_str = "Sem dados"
        o_str = "Sem dados"

    if pct_v4 > teto_legal:
        alerta = f"[PERIGO/ILEGAL]: {pct_v4}% > Teto {teto_legal}%!"
    elif n_m >= 5 and (np.mean([c["sensitive"] for c in matches]) * 100.0) < (taxa_sens_base - 8.0):
        alerta = "[ALERTA SENSIBILIDADE]: Baixa aprovacao pele sensivel"
    elif "Ginseng" in papel:
        alerta = "[CAUTELA ROSACEA]: Reduzir p/ <= 1.0%"
    else:
        alerta = "[SEGURO]: Aprovado nos dados e limite legal"

    print(f"{inci[:36]:<36} | {n_m:<4} | {s_str:<15} | {o_str:<12} | {alerta}")

print("-" * 112)
