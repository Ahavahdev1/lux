# -*- coding: utf-8 -*-
import importlib
import inspect
import json
import urllib.request
from pathlib import Path


def inspecionar_mod(nome_mod: str):
    print(f"\n📦 [{nome_mod}]")
    try:
        mod = importlib.import_module(nome_mod)
        print(f"   Arquivo: {getattr(mod, '__file__', 'desconhecido')}")
        for nome, obj in inspect.getmembers(mod):
            if nome.startswith("_"):
                continue
            if inspect.isclass(obj) and obj.__module__ == mod.__name__:
                metodos = [m for m, _ in inspect.getmembers(obj, inspect.isfunction) if not m.startswith("_")]
                print(f"   🔹 class {nome} -> métodos: {metodos}")
                try:
                    print(f"      __init__{inspect.signature(obj.__init__)}")
                except Exception:
                    pass
            elif inspect.isfunction(obj) and obj.__module__ == mod.__name__:
                print(f"   🔸 def {nome}{inspect.signature(obj)}")
    except Exception as e:
        print(f"   ⚠️ Não carregou: {e}")


def checar_ollama():
    print("\n" + "=" * 85)
    print("🤖 VERIFICANDO OLLAMA LOCAL (http://127.0.0.1:11434):")
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
            modelos = [m.get("name") for m in dados.get("models", [])]
            print(f"   ✅ Ollama ATIVO! Modelos instalados ({len(modelos)}): {modelos}")
    except Exception as e:
        print(f"   ⚠️ Ollama offline ou não acessível ({type(e).__name__}: {e})")


def mostrar_previa(arq_nome: str, linhas: int = 45):
    p = Path(arq_nome)
    if not p.exists():
        return
    print(f"\n📄 Prévia de '{arq_nome}' (primeiras {linhas} linhas):")
    print("-" * 60)
    txt = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    print("\n".join(txt[:linhas]))
    print("-" * 60)


def main():
    print("=" * 85)
    print("🔬 INSPEÇÃO COMBINATÓRIA, QUBO & NEURO-SIMBÓLICA DA MEA")
    print("=" * 85)

    for m in (
        "mea.repair_rules_v4",
        "mea.evolution",
        "mea.mea_annealer_engine",
        "mea.distiller",
    ):
        inspecionar_mod(m)

    checar_ollama()

    for runner in (
        "run_quixbugs_40_final.py",
        "test_benchmark_qubo_real_64_100.py",
        "test_benchmark_real_ollama.py",
    ):
        mostrar_previa(runner, linhas=40)


if __name__ == "__main__":
    main()