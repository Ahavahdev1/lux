# -*- coding: utf-8 -*-
"""Constrói _mea_qrag_repair_cache_v3 balanceado a partir do v2 (somente leitura no v2)."""

import json
import math
import pickle
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from mea import QuantumFractalMemory1M

V2_DIR = Path("_mea_qrag_repair_cache_v2")
V3_DIR = Path("_mea_qrag_repair_cache_v3")
MAX_POR_REGRA = 18


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not (V2_DIR / "vault_index.pkl").exists():
        print(f"[ERRO] {V2_DIR}/vault_index.pkl não encontrado.")
        return

    with open(V2_DIR / "vault_index.pkl", "rb") as f:
        vault = pickle.load(f)

    keys = vault.get("keys", [])
    contents = vault.get("contents", [])
    print(f"[v2 leitura] Total bruto: {len(keys)} documentos")

    por_regra = defaultdict(list)
    contrast_itens = []

    for k, c in zip(keys, contents):
        if not k or not isinstance(c, str):
            continue
        m = re.search(r"\|\|RULE=([^|]+)\|\|", c)
        if not m:
            continue
        rid = m.group(1)
        if rid.startswith("contrast:"):
            contrast_itens.append((k, c, rid))
        else:
            por_regra[rid].append((k, c))

    # Seleciona até MAX_POR_REGRA exemplares diversos por RULE
    selecionados = []
    contagem_v3 = Counter()
    for rid, itens in sorted(por_regra.items()):
        freq_orig = len(itens)
        peso = round(max(0.25, min(1.0, 1.0 / math.sqrt(freq_orig))), 4)

        vistos_tokens = set()
        escolhidos = []
        for k, c in itens:
            sig = c.split("||RULE=")[0].strip()
            if sig not in vistos_tokens:
                vistos_tokens.add(sig)
                escolhidos.append((k, c, rid, peso))
            if len(escolhidos) >= MAX_POR_REGRA:
                break

        # Completa até o teto caso haja menos assinaturas únicas
        if len(escolhidos) < min(MAX_POR_REGRA, len(itens)):
            usados = {x[0] for x in escolhidos}
            for k, c in itens:
                if k not in usados:
                    escolhidos.append((k, c, rid, peso))
                if len(escolhidos) >= MAX_POR_REGRA:
                    break

        selecionados.extend(escolhidos)
        contagem_v3[rid] = len(escolhidos)

    if V3_DIR.exists():
        shutil.rmtree(V3_DIR)
    V3_DIR.mkdir(parents=True, exist_ok=True)

    qrag_v3 = QuantumFractalMemory1M(memory_file=None, n_qubits=64)

    for k, c, rid, peso in selecionados:
        qrag_v3.remember(
            key=str(k),
            content=c,
            category="repair_rule",
            auto_save=False,
            weight=peso,
        )

    for k, c, rid in contrast_itens:
        qrag_v3.remember(
            key=str(k),
            content=c,
            category="contrast",
            auto_save=False,
            weight=0.5,
        )

    qrag_v3.save_snapshot(str(V3_DIR))

    meta_v3 = {
        "regras": dict(contagem_v3.most_common()),
        "contrast_total": len(contrast_itens),
        "total_repair_rules": len(selecionados),
        "total": len(selecionados) + len(contrast_itens),
        "origem": str(V2_DIR),
        "max_por_regra": MAX_POR_REGRA,
    }
    (V3_DIR / "meta_regras.json").write_text(json.dumps(meta_v3, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[v3 salvo] {V3_DIR.resolve()}")
    print(f"  - repair_rule docs : {len(selecionados)} (de {sum(len(v) for v in por_regra.values())} originais)")
    print(f"  - contrast docs    : {len(contrast_itens)}")
    print(f"  - Top 10 regras v3 : {contagem_v3.most_common(10)}")

    # Validação de recarga + recall
    teste = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    teste.load_snapshot(str(V3_DIR))
    teste.warmup()
    hits = teste.recall(
        "err_assert_other ast_for_loop ast_if_branch ast_cmp_lt ast_subscript",
        top_k=8,
        category_filter="repair_rule",
    )
    print("\n[Teste recall v3 (category_filter='repair_rule')]:")
    for h in hits:
        print(f"  res={h.get('quantum_resonance', 0):5.1f}% | {str(h.get('content', ''))[:110]}")


if __name__ == "__main__":
    main()