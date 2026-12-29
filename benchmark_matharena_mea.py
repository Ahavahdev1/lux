# -*- coding: utf-8 -*-
"""
Benchmark Hibrido MathArena:
LLM / MEA Gateway (Traducao LaTeX -> Algoritmo) + Sandbox Dinamico MEA v10 (Execucao Exata).
Le automaticamente a chave da API do arquivo .env.
"""

import argparse
import importlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

# Ajusta encoding no terminal Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def carregar_dotenv(caminho: Path = Path(".env")) -> None:
    """Le arquivo .env local sem necessidade de bibliotecas externas."""
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8", errors="replace").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        k = k.strip()
        v = v.strip().strip("'\"")
        if k and k not in os.environ:
            os.environ[k] = v


def _http_post_json(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int = 60) -> Dict[str, Any]:
    dados = json.dumps(payload).encode("utf-8")
    req = Request(url, data=dados, headers=headers, method="POST")
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extrair_bloco_python(texto: str) -> str:
    """Extrai bloco ```python ... ``` ou limpa markdown."""
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", texto, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return texto.strip()


def consultar_llm(
    prompt_mat: str,
    api_key: str,
    base_url: Optional[str] = None,
    modelo: str = "gpt-4o-mini",
) -> Tuple[str, float]:
    """Consulta OpenAI SDK ou usa fallback HTTP nativo contra endpoint OpenAI-compatible."""
    t0 = time.perf_counter()

    sys_prompt = (
        "Voce e o compilador e modelador matematico do ecossistema MEA (Modular Evolution Agent).\n"
        "Dado o problema de olimpiada matematica (LaTeX / AIME), modele computacionalmente e gere "
        "EXCLUSIVAMENTE um script Python executavel, autocontido e deterministico.\n"
        "Regras estritas:\n"
        "1. Resolva por busca finita inteligente, aritmetica inteira exata, congruencia ou teoria dos numeros.\n"
        "2. O script deve executar rapidamente (< 8 segundos).\n"
        "3. O script deve imprimir EXCLUSIVAMENTE o numero inteiro final (ex: print(ans)) sem nenhum texto ou label adicional.\n"
        "4. Retorne apenas o codigo dentro do bloco ```python ... ```."
    )

    mensagens = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": f"Problema:\n{prompt_mat}"},
    ]

    # 1) Tenta biblioteca openai oficial
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url)
        resp = client.chat.completions.create(
            model=modelo,
            messages=mensagens,
            temperature=0.0,
        )
        conteudo = resp.choices[0].message.content or ""
        ms = (time.perf_counter() - t0) * 1000
        return extrair_bloco_python(conteudo), ms
    except ImportError:
        pass
    except Exception as ex:
        print(f"    [AVISO SDK OpenAI: {ex}] -> Usando cliente HTTP nativo...")

    # 2) Fallback: HTTP puro (compativeis com OpenAI e MEA Gateway)
    ep = (base_url.rstrip("/") + "/chat/completions") if base_url else "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "MEA-MathArena-Harness/1.0",
    }
    payload = {
        "model": modelo,
        "messages": mensagens,
        "temperature": 0.0,
    }
    res_json = _http_post_json(ep, headers, payload, timeout=60)
    conteudo = res_json["choices"][0]["message"]["content"]
    ms = (time.perf_counter() - t0) * 1000
    return extrair_bloco_python(conteudo), ms


def carregar_dataset_matharena(dataset_id: str, limit: Optional[int] = None) -> List[Dict[str, str]]:
    """Carrega dataset do MathArena no HuggingFace."""
    itens: List[Dict[str, str]] = []
    try:
        from datasets import load_dataset
        ds_obj = load_dataset(dataset_id)
        ds = next(iter(ds_obj.values())) if hasattr(ds_obj, "values") else ds_obj
        for row in ds:
            idx = row.get("problem_idx", len(itens) + 1)
            prob = str(row.get("problem", "")).strip()
            ans = str(row.get("answer", "")).strip()
            if not prob or not ans:
                continue
            itens.append({
                "id": f"{dataset_id.split('/')[-1]}#{idx}",
                "categoria": dataset_id,
                "problem": prob,
                "answer": ans,
            })
            if limit and len(itens) >= limit:
                break
        return itens
    except Exception:
        pass

    # Fallback HTTP Datasets Server
    ds_q = quote(dataset_id, safe="")
    req = Request(f"https://datasets-server.huggingface.co/splits?dataset={ds_q}", headers={"User-Agent": "MEA/1.0"})
    with urlopen(req, timeout=20) as r:
        splits = json.loads(r.read().decode("utf-8")).get("splits", [])
    config, split = splits[0]["config"], splits[0]["split"]

    url = f"https://datasets-server.huggingface.co/rows?dataset={ds_q}&config={quote(config)}&split={quote(split)}&offset=0&length={limit or 30}"
    req2 = Request(url, headers={"User-Agent": "MEA/1.0"})
    with urlopen(req2, timeout=20) as r2:
        rows = json.loads(r2.read().decode("utf-8")).get("rows", [])

    for wrap in rows:
        row = wrap.get("row", {})
        idx = row.get("problem_idx", len(itens) + 1)
        prob = str(row.get("problem", "")).strip()
        ans = str(row.get("answer", "")).strip()
        if prob and ans:
            itens.append({
                "id": f"{dataset_id.split('/')[-1]}#{idx}",
                "categoria": dataset_id,
                "problem": prob,
                "answer": ans,
            })
    return itens


def inicializar_sandbox_mea(modulo_nome: str, tmp_dir: Path) -> Any:
    """Inicializa o motor MEA v10 com sandbox isolado."""
    from mea import QuantumFractalMemory1M
    from mea_polyglot_v10 import PolyglotVaultV10
    from mea_repair_engine import EpisodicQRAG
    from sandbox_qrag_borda import HybridEdgeAI

    mod = importlib.import_module(modulo_nome)
    cls_mea = getattr(mod, "AssistenteMEASoberanoV10")

    ia = HybridEdgeAI()
    pv = PolyglotVaultV10(ia=ia)
    pv.carregar_cofres(forcar_reindex=False)

    base_qrag = None
    for cdir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        if (cdir / "meta_regras.json").exists():
            base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            base_qrag.load_snapshot(str(cdir))
            base_qrag.warmup()
            break

    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=tmp_dir / "bench_ep.json")
    engine = cls_mea(ia, eqrag, pv, webdoc_dir=tmp_dir / "webdoc")
    engine.auto_web = False
    return engine


def normalizar_numero(val: Optional[str]) -> Optional[str]:
    if not val:
        return None
    s = str(val).strip().replace(",", "").replace(" ", "").replace("$", "")
    if re.fullmatch(r"[-+]?\d+\.0+", s):
        s = s.split(".", 1)[0]
    if re.fullmatch(r"[-+]?\d+", s):
        return str(int(s))
    return s


def main():
    parser = argparse.ArgumentParser(description="Benchmark Hibrido: LLM/Gateway + Sandbox MEA v10.")
    parser.add_argument("--modulo", default="Chat_MEA_v10", help="Modulo da MEA (padrao: Chat_MEA_v10).")
    parser.add_argument("--dataset", default="MathArena/aime_2026", help="Dataset HuggingFace.")
    parser.add_argument("--limit", type=int, default=10, help="Quantidade de questoes para testar.")
    parser.add_argument("--model", default="gpt-4o-mini", help="Modelo LLM (ex: gpt-4o-mini, gpt-4o, o3-mini).")
    parser.add_argument("--gateway-url", default=None, help="Base URL customizada (ex: seu endpoint no Render).")
    parser.add_argument("--out", default="benchmark_matharena_hybrid_report.json", help="Arquivo de saida.")
    args = parser.parse_args()

    # Carrega .env
    carregar_dotenv()
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("[ERRO]: Variavel OPENAI_API_KEY nao encontrada no ambiente nem no arquivo .env!")
        sys.exit(1)

    print("=" * 96)
    print(f"BENCHMARK HIBRIDO MEA: MODELO={args.model.upper()} + SANDBOX LOCAL MEA v10")
    print(f"Dataset: {args.dataset} (N={args.limit}) | Gateway URL: {args.gateway_url or 'api.openai.com'}")
    print("=" * 96)

    problemas = carregar_dataset_matharena(args.dataset, limit=args.limit)
    print(f"[DATA] {len(problemas)} problemas carregados.")

    with tempfile.TemporaryDirectory(prefix="mea_hibrido_") as tmp:
        engine = inicializar_sandbox_mea(args.modulo, Path(tmp))
        print("[INIT] Sandbox MEA v10 inicializado e isolado.")

        resultados = []
        acertos = 0

        for i, item in enumerate(problemas, 1):
            gold = normalizar_numero(item["answer"]) or ""
            print(f"\n[{i:02d}/{len(problemas):02d}] {item['id']} | Gabarito Gold: {gold}")

            # 1. Front-end: Gera o script matematico
            try:
                codigo_py, ms_llm = consultar_llm(
                    item["problem"],
                    api_key=api_key,
                    base_url=args.gateway_url,
                    modelo=args.model,
                )
                print(f"    -> Traducao LLM: {ms_llm:.0f} ms | Codigo gerado: {len(codigo_py.splitlines())} linhas")
            except Exception as ex:
                print(f"    [FAIL LLM]: {ex}")
                resultados.append({"id": item["id"], "status": "FAIL_LLM", "erro": str(ex)})
                continue

            # 2. Back-end: Execucao no Sandbox Dinamico da MEA
            t_sb = time.perf_counter()
            ok, saida = engine._executar_em_sandbox_dinamico(codigo_py, "python")

            # 3. Auto-Reparo AST se falhar na primeira execucao
            if not ok and hasattr(engine, "_aprender_com_erro"):
                curado = engine._aprender_com_erro(saida, codigo_py)
                if curado:
                    print("    -> [AUTO-REPARO AST ATIVADO]: Tentando versao corrigida...")
                    ok, saida = engine._executar_em_sandbox_dinamico(curado, "python")
                    if ok:
                        codigo_py = curado

            ms_sb = (time.perf_counter() - t_sb) * 1000
            saida_limpa = saida.strip()

            # 4. Extracao do numero impresso pelo script
            pred = None
            if ok and saida_limpa:
                linhas = [l.strip() for l in saida_limpa.splitlines() if l.strip()]
                nums = re.findall(r"[-+]?\d+(?:\.0+)?", linhas[-1])
                if nums:
                    pred = normalizar_numero(nums[-1])

            passou = (pred is not None) and (pred == gold)
            acertos += int(passou)
            status_tag = "PASS" if passou else "FAIL"

            print(f"    -> Sandbox MEA: {ms_sb:.1f} ms | Execucao: {'OK' if ok else 'ERRO'}")
            print(f"    -> Saida Stdout: {saida_limpa[:80]}")
            print(f"    -> [{status_tag}] Pred={pred} vs Gold={gold}")

            resultados.append({
                "id": item["id"],
                "gold": gold,
                "pred": pred,
                "passou": passou,
                "ms_llm": ms_llm,
                "ms_sandbox": ms_sb,
                "codigo": codigo_py,
                "saida_sandbox": saida_limpa,
            })

        acc = (acertos / len(problemas) * 100) if problemas else 0.0
        print("\n" + "=" * 96)
        print(f"RESULTADO FINAL HIBRIDO: {acertos}/{len(problemas)} ({acc:.1f}%) ACERTOS")
        print("=" * 96)

        rep = {
            "dataset": args.dataset,
            "total": len(problemas),
            "acertos": acertos,
            "accuracy": acc,
            "modelo": args.model,
            "resultados": resultados,
        }
        Path(args.out).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[OK] Relatorio salvo em: {Path(args.out).resolve()}")


if __name__ == "__main__":
    main()