# -*- coding: utf-8 -*-
import ast
import importlib
import inspect
from pathlib import Path

from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


def resumir_modulo(nome_mod: str):
    print(f"\n📦 Módulo: {nome_mod}")
    try:
        mod = importlib.import_module(nome_mod)
        for nome, obj in inspect.getmembers(mod):
            if nome.startswith("_") and nome != "_buscar_codigo_vizinho":
                continue
            if inspect.isclass(obj) and obj.__module__ == mod.__name__:
                metodos = [m for m, _ in inspect.getmembers(obj, inspect.isfunction) if not m.startswith("_")]
                print(f"   🔹 class {nome} -> métodos: {metodos[:12]}")
            elif inspect.isfunction(obj) and obj.__module__ == mod.__name__:
                print(f"   🔸 def {nome}{inspect.signature(obj)}")
    except Exception as e:
        print(f"   ⚠️ Erro ao inspecionar {nome_mod}: {e}")


def main():
    print("=" * 80)
    print("🧰 INSPEÇÃO DO ARSENAL MEA + TESTE DO _buscar_codigo_vizinho")
    print("=" * 80)

    # 1. Ver o código de agente_tradutor.py (tem só 832 bytes) e _buscar_codigo_vizinho
    trad_path = Path("mea/agente_tradutor.py")
    if trad_path.exists():
        print("\n📄 Conteúdo de mea/agente_tradutor.py:")
        print("-" * 50)
        print(trad_path.read_text(encoding="utf-8", errors="ignore"))
        print("-" * 50)

    print("\n📄 Código de _buscar_codigo_vizinho (sandbox_python_doc):")
    print("-" * 50)
    try:
        print(inspect.getsource(_buscar_codigo_vizinho))
    except Exception as e:
        print(f"Erro: {e}")
    print("-" * 50)

    # 2. Listar classes e funções dos módulos principais em mea/
    for m in (
        "sandbox_python_doc",
        "mea.ast_coder",
        "mea.mea_synthesizer",
        "mea.episodic_qrag",
        "mea.qa_sandbox",
    ):
        resumir_modulo(m)

    # 3. Testar na prática se _buscar_codigo_vizinho salva bisect e difflib!
    print("\n" + "=" * 80)
    print("🧪 TESTANDO _buscar_codigo_vizinho EM 'bisect' e 'difflib':")
    ia = HybridEdgeAI()
    carregar_pydoc(ia, Path("meu_cofre_mea/pythonDoc"), max_arquivos=600)

    for mod in ("bisect", "difflib"):
        hits = ia.qrag.recall(f"exemplo de {mod}", top_k=4) or []
        print(f"\n🔎 Módulo '{mod}':")
        for h in hits:
            k = h.get("key", "")
            if f"/{mod}.txt" not in k and f"\\{mod}.txt" not in k:
                continue
            viz = _buscar_codigo_vizinho(ia, k)
            limpo = limpar_snippet_copiavel(viz) if viz else ""
            try:
                arvore = ast.parse(limpo) if limpo else None
                qtd_nos = len(arvore.body) if arvore else 0
            except Exception as e:
                qtd_nos = f"ERRO AST: {e}"
            print(f"   key='{k}' -> vizinho_len={len(viz or '')} | AST nós={qtd_nos}")
            if limpo:
                print(f"   Prévia limpa:\n      " + "\n      ".join(limpo.splitlines()[:5]))


if __name__ == "__main__":
    main()