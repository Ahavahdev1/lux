# -*- coding: utf-8 -*-
import ast
from pathlib import Path

RAIZ = Path(".").resolve()
EXTERNA = Path(r"C:\Mea_bot_git_Qauntum100%\mea")


def coletar_imports(arq: Path, visitados: set[Path]):
    if arq in visitados or not arq.exists():
        return
    visitados.add(arq)
    tree = ast.parse(arq.read_text(encoding="utf-8-sig", errors="ignore"))
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods = [node.module.split(".")[0]]
        for m in mods:
            cand = RAIZ / f"{m}.py"
            if cand.exists():
                coletar_imports(cand, visitados)


usados = set()
coletar_imports(RAIZ / "Chat_MEA_v9.py", usados)

print("=== ARQUIVOS DA RAIZ NECESSARIOS PARA A V9 ===")
for p in sorted(usados):
    print(f"  - {p.name} ({p.stat().st_size:,} bytes)")

print("\n=== CHECAGEM DA PASTA EXTERNA (Mea_bot_git_Qauntum100%\\mea) ===")
if EXTERNA.exists():
    locais = {p.name for p in (RAIZ / "mea").glob("*.py")}
    externos = {p.name for p in EXTERNA.glob("*.py")}
    so_la = sorted(externos - locais)
    print(f"Pasta externa existe! Arquivos que estao LA e NAO estao aqui ({len(so_la)}):")
    for nome in so_la:
        print(f"  ! {nome}")
else:
    print("Pasta externa nao existe neste caminho (sem dependencia oculta de disco).")