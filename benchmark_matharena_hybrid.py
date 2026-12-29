# -*- coding: utf-8 -*-
import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.request import Request, urlopen

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def carregar_dotenv(caminho: Path = Path(".env")) -> None:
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


def extrair_bloco_python(texto: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", texto, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return texto.strip()


def consultar_llm(prompt_mat: str, api_key: str, base_url: Optional[str] = None, modelo: str = "gpt-4o-mini") -> Tuple[str, float]:
    t0 = time.perf_counter()
    sys_prompt = (
        "Voce e o compilador matematico MEA.\n"
        "Gere EXCLUSIVAMENTE um script Python autocontido e rapido para resolver o problema.\n"
        "Regras:\n"
        "1. Evite forca bruta pesada que demore mais que 3 segundos. Use logica de congruencia/conhecimento algebrico.\n"
        "2. O script deve imprimir EXCLUSIVAMENTE o numero inteiro final (ex: print(ans)) sem palavras adicionais.\n"
        "3. Retorne apenas o codigo dentro do bloco ```python ... ```."
    )
    mensagens = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": f"Problema:\n{prompt_mat}"},
    ]

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url)
        resp = client.chat.completions.create(model=modelo, messages=mensagens, temperature=0.0, timeout=25)
        conteudo = resp.choices[0].message.content or ""
        return extrair_bloco_python(conteudo), (time.perf_counter() - t0) * 1000
    except Exception as ex:
        # Fallback HTTP
        ep = (base_url.rstrip("/") + "/chat/completions") if base_url else "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = json.dumps({"model": modelo, "messages": mensagens, "temperature": 0.0}).encode("utf-8")
        req = Request(ep, data=payload, headers=headers, method="POST")
        with urlopen(req, timeout=30) as r:
            res_json = json.loads(r.read().decode("utf-8"))
        conteudo = res_json["choices"][0]["message"]["content"]
        return extrair_bloco_python(conteudo), (time.perf_counter() - t0) * 1000


def carregar_dataset(dataset_id: str, limit: Optional[int] = None) -> List[Dict[str, str]]:
    from datasets import load_dataset
    ds = load_dataset(dataset_id, split="train")
    itens = []
    for row in ds:
        idx = row.get("problem_idx", len(itens) + 1)
        prob = str(row.get("problem", "")).strip()
        ans = str(row.get("answer", "")).strip()
        if prob and ans:
            itens.append({"id": f"{dataset_id.split('/')[-1]}#{idx}", "problem": prob, "answer": ans})
        if limit and len(itens) >= limit:
            break
    return itens


def rodar_sandbox_seguro(codigo: str, timeout_s: float = 6.0) -> Tuple[bool, str]:
    """Executa script Python com timeout rigido de processo."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(codigo)
        tmp_name = f.name
    try:
        cp = subprocess.run([sys.executable, tmp_name], capture_output=True, text=True, timeout=timeout_s, encoding="utf-8", errors="replace")
        return cp.returncode == 0, (cp.stdout + cp.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "[TIMEOUT]: Execucao excedeu o limite de tempo (loop pesado)."
    finally:
        try:
            os.remove(tmp_name)
        except Exception:
            pass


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
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="MathArena/aime_2026")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--model", default="gpt-4o-mini")
    parser.add_argument("--gateway-url", default=None)
    args = parser.parse_args()

    carregar_dotenv()
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("[ERRO]: OPENAI_API_KEY ausente!", flush=True)
        return

    print("=" * 96, flush=True)
    print(f"BENCHMARK HIBRIDO MEA (COM WATCHDOG ANTI-TRAVAMENTO 6s) | MODELO={args.model.upper()}", flush=True)
    print("=" * 96, flush=True)

    problemas = carregar_dataset(args.dataset, limit=args.limit)
    acertos = 0

    for i, item in enumerate(problemas, 1):
        gold = normalizar_numero(item["answer"]) or ""
        print(f"\n[{i:02d}/{len(problemas):02d}] {item['id']} | Gabarito Gold: {gold}", flush=True)

        try:
            codigo_py, ms_llm = consultar_llm(item["problem"], api_key, args.gateway_url, args.model)
            print(f"    -> Traducao LLM: {ms_llm:.0f} ms | Codigo gerado: {len(codigo_py.splitlines())} linhas", flush=True)
        except Exception as ex:
            print(f"    [FAIL LLM]: {ex}", flush=True)
            continue

        t_sb = time.perf_counter()
        ok, saida = rodar_sandbox_seguro(codigo_py, timeout_s=6.0)
        ms_sb = (time.perf_counter() - t_sb) * 1000

        pred = None
        if ok and saida:
            linhas = [l.strip() for l in saida.splitlines() if l.strip()]
            nums = re.findall(r"[-+]?\d+(?:\.0+)?", linhas[-1])
            if nums:
                pred = normalizar_numero(nums[-1])

        passou = (pred is not None) and (pred == gold)
        acertos += int(passou)
        tag = "PASS" if passou else "FAIL"

        print(f"    -> Sandbox MEA: {ms_sb:.1f} ms | Status: {'OK' if ok else 'TIMEOUT/ERRO'}", flush=True)
        print(f"    -> Stdout: {saida.splitlines()[-1] if saida else 'vazio'}", flush=True)
        print(f"    -> [{tag}] Pred={pred} vs Gold={gold}", flush=True)

    acc = (acertos / len(problemas) * 100) if problemas else 0.0
    print("\n" + "=" * 96, flush=True)
    print(f"PLACAR FINAL: {acertos}/{len(problemas)} ({acc:.1f}%) ACERTOS", flush=True)
    print("=" * 96, flush=True)


if __name__ == "__main__":
    main()