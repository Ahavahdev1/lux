# -*- coding: utf-8 -*-
"""Auditor somente-leitura para testar o benchmark original sem modificar nada."""

import difflib
import importlib.util
import json
import pickle
import re
import sys
from collections import Counter
from pathlib import Path


class TeeStream:
    def __init__(self, stream_console, arquivo_log):
        self.console = stream_console
        self.arquivo = arquivo_log

    def write(self, texto):
        self.console.write(texto)
        self.arquivo.write(texto)

    def flush(self):
        self.console.flush()
        self.arquivo.flush()


def carregar_modulo(script_path: Path):
    spec = importlib.util.spec_from_file_location("bench_original", str(script_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _extrair_textos_vault(obj, limite=50000):
    textos = []
    pilha = [obj]
    visitados = set()
    while pilha and len(textos) < limite:
        atual = pilha.pop()
        oid = id(atual)
        if oid in visitados:
            continue
        visitados.add(oid)

        if isinstance(atual, str):
            textos.append(atual)
        elif isinstance(atual, dict):
            for k, v in atual.items():
                if isinstance(k, str) and ("||" in k or len(k) > 12):
                    textos.append(k)
                pilha.append(v)
        elif isinstance(atual, (list, tuple, set)):
            pilha.extend(atual)
        elif hasattr(atual, "__dict__"):
            pilha.append(vars(atual))
    return textos


def inspecionar_qrag():
    print("=" * 100)
    print("1. AUDITORIA DO CACHE Q-RAG")
    print("=" * 100)
    for cache_dir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        meta = cache_dir / "meta_regras.json"
        if not meta.exists():
            print(f"[-] {cache_dir}: não encontrado")
            continue

        arquivos = [f.name for f in cache_dir.iterdir()]
        print(f"[+] Cache ativo encontrado: {cache_dir} | arquivos={arquivos}")

        try:
            dados = json.loads(meta.read_text(encoding="utf-8", errors="replace"))
            print(f"    meta_regras.json -> chaves/itens: {list(dados.keys()) if isinstance(dados, dict) else len(dados)}")
            if isinstance(dados, dict):
                for k, v in dados.items():
                    resumo = json.dumps(v, ensure_ascii=False)[:220]
                    print(f"      * {k}: {resumo}")
        except Exception as e:
            print(f"    Erro ao ler {meta}: {e}")

        vault_path = cache_dir / "vault_index.pkl"
        if vault_path.exists():
            try:
                with open(vault_path, "rb") as f:
                    vault_obj = pickle.load(f)
                textos = _extrair_textos_vault(vault_obj)
                print(f"    vault_index.pkl -> tipo={type(vault_obj).__name__} | strings extraídas={len(textos)}")

                regras = Counter()
                quix_hits = Counter()
                progs_dir = Path("_bench_quixbugs/python_programs")
                nomes_quix = {p.stem.lower() for p in progs_dir.glob("*.py") if len(p.stem) > 4} if progs_dir.exists() else set()

                com_rule = []
                for txt in textos:
                    encontradas = re.findall(r"\|\|RULE=([^|]+)\|\|", txt)
                    if encontradas:
                        com_rule.append(txt)
                        for rid in encontradas:
                            regras[rid] += 1
                    txt_low = txt.lower()
                    for nome in nomes_quix:
                        if re.search(rf"\b{re.escape(nome)}\b", txt_low):
                            quix_hits[nome] += 1

                print(f"    Entradas com ||RULE=...||: {len(com_rule)}")
                print(f"    Top 15 RULEs no vault: {regras.most_common(15)}")
                if quix_hits:
                    print(f"    [ALERTA] Nomes exatos do QuixBugs no vault: {quix_hits.most_common(15)}")
                else:
                    print("    [OK] Nenhum nome de arquivo do QuixBugs encontrado nas strings do vault.")

                print("    Amostra de 5 entradas do vault:")
                amostras = com_rule[:5] if com_rule else textos[:5]
                for a in amostras:
                    print(f"      - {a[:180]}")
            except Exception as e:
                print(f"    Erro ao inspecionar {vault_path}: {e}")
        break


def main():
    if len(sys.argv) < 2:
        print("Uso: python auditar_baseline.py <seu_script_benchmark.py>")
        return

    script_path = Path(sys.argv[1])
    if not script_path.exists():
        print(f"Arquivo não encontrado: {script_path}")
        return

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    log_path = Path("audit_log.txt")
    with open(log_path, "w", encoding="utf-8", errors="replace") as log_f:
        orig_stdout, orig_stderr = sys.stdout, sys.stderr
        sys.stdout = TeeStream(orig_stdout, log_f)
        sys.stderr = TeeStream(orig_stderr, log_f)
        try:
            bench = carregar_modulo(script_path)
            inspecionar_qrag()

            out_diffs = Path("_baseline_patches")
            out_diffs.mkdir(exist_ok=True)
            orig_sub = bench.rodar_pytest_subprocesso
            quix_progs = Path("_bench_quixbugs/python_programs")

            def hook_subprocesso(pasta, test_file, timeout_s=4.0):
                ok, saida, to = orig_sub(pasta, test_file, timeout_s=timeout_s)
                if ok:
                    prog = Path(test_file).stem.replace("test_", "", 1)
                    mut_file = Path(pasta) / "python_programs" / f"{prog}.py"
                    orig_file = quix_progs / f"{prog}.py"
                    if mut_file.exists() and orig_file.exists():
                        a = orig_file.read_text(encoding="utf-8-sig").splitlines()
                        b = mut_file.read_text(encoding="utf-8-sig").splitlines()
                        diff = "\n".join(
                            difflib.unified_diff(a, b, fromfile=f"buggy/{prog}.py", tofile=f"patch/{prog}.py", lineterm="")
                        )
                        (out_diffs / f"{prog}.diff").write_text(diff + "\n", encoding="utf-8")
                return ok, saida, to

            bench.rodar_pytest_subprocesso = hook_subprocesso

            print("\n" + "=" * 100)
            print("2. EXECUÇÃO REAL ORIGINAL (COM Q-RAG)")
            print("=" * 100, flush=True)
            bench.main()
            diffs_gerados = sorted(p.name for p in out_diffs.glob("*.diff"))
            print(f"\n[+] Diffs capturados ({len(diffs_gerados)}): {out_diffs.resolve()}", flush=True)

            print("\n" + "=" * 100)
            print("3. ABLAÇÃO EM MEMÓRIA (SEM Q-RAG — MESMO CÓDIGO)")
            print("=" * 100, flush=True)
            bench.QRAG_CACHE_V2 = Path("__desativado_v2__")
            bench.QRAG_CACHE_V1 = Path("__desativado_v1__")
            bench.main()
        finally:
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr

    print(f"\nRelatório completo salvo em UTF-8: {log_path.resolve()}")


if __name__ == "__main__":
    main()