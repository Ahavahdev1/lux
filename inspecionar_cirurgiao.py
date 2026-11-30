# -*- coding: utf-8 -*-
import inspect
from pathlib import Path


def main():
    print("=" * 80)
    print("📂 SCRIPTS .PY NA RAIZ:")
    for arq in sorted(Path(".").glob("*.py")):
        print("  -", arq.name)

    print("\n" + "=" * 80)
    print("🔬 INSPEÇÃO DE mea/ast_coder.py (MEABugSurgeon & MEACodeArchitect):")
    ast_path = Path("mea/ast_coder.py")
    if ast_path.exists():
        txt = ast_path.read_text(encoding="utf-8", errors="ignore")
        usa_ollama = ("ollama" in txt.lower() or "11434" in txt.lower())
        print(f"   Tamanho: {len(txt)} chars | Menciona Ollama/11434: {usa_ollama}")

    try:
        from mea.ast_coder import MEABugSurgeon, MEACodeArchitect

        print("\n--- Métodos públicos MEABugSurgeon ---")
        for nome, fn in inspect.getmembers(MEABugSurgeon, predicate=inspect.isfunction):
            if not nome.startswith("_"):
                print(f"  def {nome}{inspect.signature(fn)}")

        print("\n--- Métodos públicos MEACodeArchitect ---")
        for nome, fn in inspect.getmembers(MEACodeArchitect, predicate=inspect.isfunction):
            if not nome.startswith("_"):
                print(f"  def {nome}{inspect.signature(fn)}")

        for metodo in ("__init__", "curar_projeto_atomico", "curar_projeto_extremo", "executar_sandbox"):
            if hasattr(MEABugSurgeon, metodo):
                src = inspect.getsource(getattr(MEABugSurgeon, metodo)).splitlines()
                print(f"\n📄 [{metodo}] ({len(src)} linhas):")
                print("\n".join(src[:40]))
                if len(src) > 40:
                    print("   ... (cortado)")
    except Exception as e:
        print(f"⚠️ Erro ao inspecionar ast_coder: {e}")

    print("\n" + "=" * 80)
    print("🔬 INSPEÇÃO RÁPIDA: code_intel & qa_sandbox:")
    try:
        from mea.code_intel import analisar_projeto
        from mea.qa_sandbox import validar_no_kernel_mea
        print(f"  analisar_projeto{inspect.signature(analisar_projeto)}")
        print(f"  validar_no_kernel_mea{inspect.signature(validar_no_kernel_mea)}")
    except Exception as e:
        print(f"⚠️ Erro: {e}")


if __name__ == "__main__":
    main()