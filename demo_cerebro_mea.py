# -*- coding: utf-8 -*-
import argparse, json, math, time, urllib.request
from pathlib import Path
import numpy as np
from mea.code_intel import load_vault_config, listar_arquivos_filtrados, analisar_projeto
from mea.qrag_1m import QuantumFractalMemory1M, _simhash_fractal_single_numba

BASE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8002"

PERGUNTAS = [
    ("REGRA CONTRATUAL", "A rescisao do contrato Beta exige aviso previo exato de quantos dias?"),
    ("SINONIMOS + STEM", "Pessoas de fora podem entrar na area das caldeiras ou estagiarios ganham auxilio-refeicao?"),
    ("BENEFICIOS + PRAZO", "Qual o teto de preco unitario do fornecedor Alpha e frete para lotes acima de quantas unidades?"),
    ("ROTAS REST", "Quais rotas REST existem para autenticacao e alternancia de cofre no mea_vault_app.py?"),
    ("INGESTAO DOCS", "Como funcionam extrair_texto_docx e extrair_texto_pdf no mea_vault_app.py?"),
    ("ENGINE FRACTAL", "Como _state_to_complex e _raw_amplitude calculam a amplitude complexa na FractalQuantumCompressor?"),
    ("ESCALA & SNAPSHOT", "Como funcionam deactivate_prefix, save_snapshot e load_snapshot em mea/qrag_1m.py?"),
    ("MULTI-HOP 3 ARQS", "Como funciona a rota POST /api/ask, qual o valor minimo de cov_doc na quantum_resonance e o que acontece no auditar_claims_detalhado se uma sentenca falhar?"),
    ("CONVERSACIONAL", "o que acontece no auditar_claims_detalhado"),
    ("OOD FORA DO COFRE", "Qual funcao em billing_stripe.py processa a rota /api/v2/checkout e qual a taxa em % cobrada?"),
]


def post_json(rota: str, payload: dict):
    req = urllib.request.Request(
        URL + rota,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def montar_cerebro_local():
    cfg = load_vault_config(BASE)
    arqs, _, _ = listar_arquivos_filtrados(BASE, cfg)
    res = analisar_projeto(BASE, arqs, cfg, lambda p, r: [(f"{r} :: doc", p.read_text(encoding="utf-8", errors="ignore")[:1800], "doc")])
    mem = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    mem.warmup()
    for k, c, cat in res["chunks"]:
        mem.remember(k, c, cat)
    return mem


def dissecar_cerebro(mem: QuantumFractalMemory1M, query: str):
    toks = sorted(mem._extrair_tokens(query))
    ents = sorted(mem._extrair_entidades_consulta(query))
    n = max(1, mem._n_docs)
    pesos = []
    for tk in toks:
        arr = mem._inverted_index.get(tk)
        df = max(1, len(arr)) if arr is not None else 1
        idf = math.log(1.0 + (n - df + 0.5) / (df + 0.5)) + 0.5
        pesos.append((tk, len(arr) if arr is not None else 0, round(idf, 2)))

    if toks:
        qh = np.array([mem._token_hash64(tk) for tk in toks], dtype=np.uint64)
        st, ph = _simhash_fractal_single_numba(qh, 30)
        sim_hex = f"0x{int(st):016x}"
        fase = round(float(ph), 4)
    else:
        sim_hex, fase = "0x0", 0.0

    print(f"  [CEREBRO] Tokens ({len(toks)}): {[(t, f'df={df}', f'idf={w}') for t, df, w in pesos]}")
    print(f"  [CEREBRO] Entidades: {ents or 'nenhuma'} | SimHash64={sim_hex} | FaseFractal={fase} rad")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--delay", type=float, default=3.2, help="Pausa em segundos entre perguntas")
    args = ap.parse_args()

    print("=" * 95)
    print("OBSERVATORIO DO CEREBRO MEA (ZERO-LLM) -> TERMINAL + POLIEDRO 3D AO VIVO")
    print("=" * 95)
    print("Carregando espelho matematico local para telemetria interna...")
    mem = montar_cerebro_local()
    sv = post_json("/api/set_vault", {"path": str(BASE), "create_if_missing": False})
    print(f"Servidor 8002 sincronizado ({sv.get('stats')}). Olhe para a aba /vault!\n")
    time.sleep(1.0)

    for idx, (cat, q) in enumerate(PERGUNTAS, 1):
        print(f"[{idx:02d}/{len(PERGUNTAS)}] ({cat}) Q: {q}")
        dissecar_cerebro(mem, q)
        r = post_json("/api/ask", {"query": q, "use_ollama": False})
        ans = (r.get("answer") or "").replace("\n", " ")[:220]
        print(f"  [FRONT<-] {r.get('status')} | Score={r.get('score')}% | Recall={r.get('recall_ms')}ms")
        print(f"  [FONTE  ] {r.get('source')}")
        print(f"  [SAIDA  ] {ans}...")
        print("-" * 95)
        if idx < len(PERGUNTAS):
            time.sleep(args.delay)

    print("Bateria concluida! Confira os feixes, o chat e o HUD Glass no navegador.")


if __name__ == "__main__":
    main()
