# -*- coding: utf-8 -*-
"""
Cria C:\MEA_v10 de forma 100% autonoma (somente leitura na pasta atual).
Copia apenas os arquivos ativos da ultima versao e remove dependencia externa.
"""
import ast
import re
import shutil
import subprocess
import sys
from pathlib import Path

ORIGEM = Path(".").resolve()
EXTERNA_MEA = Path(r"C:\Mea_bot_git_Qauntum100%\mea")
DESTINO = Path(r"C:\MEA_v10")


def eh_lixo_ou_backup(nome: str) -> bool:
    low = nome.lower()
    return (
        ".bak" in low
        or "bkp" in low
        or "copia" in low
        or low == "__pycache__"
    )


def coletar_imports_raiz(arq: Path, visitados: set[Path]):
    if arq in visitados or not arq.exists():
        return
    visitados.add(arq)
    tree = ast.parse(arq.read_text(encoding="utf-8-sig", errors="ignore"))
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods = [node.module.split(".")[0]]
        for m in mods:
            cand = ORIGEM / f"{m}.py"
            if cand.exists():
                coletar_imports_raiz(cand, visitados)


def coletar_imports_internos_mea(arq: Path, pasta_mea: Path, visitados: set[str]):
    if arq.name in visitados or not arq.exists():
        return
    visitados.add(arq.name)
    tree = ast.parse(arq.read_text(encoding="utf-8-sig", errors="ignore"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            base = node.module.split(".")[0]
            cand = pasta_mea / f"{base}.py"
            if cand.exists() and not eh_lixo_ou_backup(cand.name):
                coletar_imports_internos_mea(cand, pasta_mea, visitados)


def main():
    if DESTINO.exists():
        print(f"[!] A pasta {DESTINO} ja existe. Renomeie/remova antes para nao sobrescrever.")
        return

    DESTINO.mkdir(parents=True)
    (DESTINO / "mea").mkdir()

    # 1. Descobre e copia apenas os .py da raiz necessarios para a v9
    arqs_raiz: set[Path] = set()
    coletar_imports_raiz(ORIGEM / "Chat_MEA_v9.py", arqs_raiz)

    # Inclui tambem o script de benchmark empirico como base de regressao da v10
    bench = ORIGEM / "teste_empirico_idiomas.py"
    if bench.exists():
        arqs_raiz.add(bench)

    print(f"[1/5] Copiando {len(arqs_raiz)} arquivos ativos da raiz...")
    textos_ativos = []
    for p in sorted(arqs_raiz):
        shutil.copy2(p, DESTINO / p.name)
        textos_ativos.append(p.read_text(encoding="utf-8-sig", errors="ignore"))
        print(f"  + {p.name}")

    # 2. Copia nucleo mea/ limpo (sem .bak / bkp)
    print("\n[2/5] Copiando nucleo mea/ limpo...")
    mea_orig = ORIGEM / "mea"
    copiados_mea = set()
    for p in sorted(mea_orig.glob("*.py")):
        if eh_lixo_ou_backup(p.name):
            continue
        shutil.copy2(p, DESTINO / "mea" / p.name)
        copiados_mea.add(p.name)
        textos_ativos.append(p.read_text(encoding="utf-8-sig", errors="ignore"))
        print(f"  + mea/{p.name}")

    # 3. Se algum modulo registrado no __init__.py for realmente referenciado e so existir na pasta externa, traz APENAS ele
    print("\n[3/5] Verificando dependencias lazy usadas que estavam na pasta externa...")
    init_txt = (mea_orig / "__init__.py").read_text(encoding="utf-8-sig", errors="ignore")
    pares_lazy = re.findall(r'"([^"]+)"\s*:\s*"\.([^"]+)"', init_txt)
    blob_codigo = "\n".join(textos_ativos)
    trazidos_externos: set[str] = set()

    if EXTERNA_MEA.exists():
        for simbolo, mod in pares_lazy:
            arq_mod = f"{mod}.py"
            if arq_mod in copiados_mea:
                continue
            # Verifica se o simbolo ou submodulo e realmente citado nos arquivos copiados
            if re.search(rf"\b({re.escape(simbolo)}|{re.escape(mod)})\b", blob_codigo):
                cand = EXTERNA_MEA / arq_mod
                if cand.exists() and not eh_lixo_ou_backup(cand.name):
                    extras: set[str] = set()
                    coletar_imports_internos_mea(cand, EXTERNA_MEA, extras)
                    for ex in sorted(extras):
                        if ex not in copiados_mea and ex not in trazidos_externos:
                            shutil.copy2(EXTERNA_MEA / ex, DESTINO / "mea" / ex)
                            trazidos_externos.add(ex)
                            print(f"  + [resgatado] mea/{ex}")

    if not trazidos_externos:
        print("  (Nenhum modulo extra da pasta externa foi necessario.)")

    # 4. Limpa mea/__init__.py para remover dependencia de C:\Mea_bot_git_Qauntum100%
    init_dest = DESTINO / "mea" / "__init__.py"
    novo_init = re.sub(
        r'^\s*r"C:\\Mea_bot_git_Qauntum100%\\mea",\s*\r?\n',
        "",
        init_dest.read_text(encoding="utf-8-sig"),
        flags=re.MULTILINE,
    )
    init_dest.write_text(novo_init, encoding="utf-8")
    print("\n[4/5] mea/__init__.py blindado (sem referencia a pastas externas).")

    # 5. Copia cofres, caches e JSONs de memoria de forma isolada
    print("\n[5/5] Copiando cofres e memorias (isolados para a v10)...")
    for pasta_rel in (
        "meu_cofre_mea",
        "_mea_qrag_repair_cache_v2",
        "bankPoC/cobol-banking-system",
        "scripts_gerados/solucoes_episodicas",
    ):
        src_d = ORIGEM / pasta_rel
        if src_d.exists():
            shutil.copytree(src_d, DESTINO / pasta_rel, dirs_exist_ok=True)
            print(f"  + {pasta_rel}/")

    # Copia JSONs referenciados diretamente nos arquivos ativos (ex: _mea_qrag_episodic_v3.json)
    jsons_citados = set(re.findall(r'["\']([A-Za-z0-9_./\\-]+\.json)["\']', blob_codigo))
    jsons_citados.add("_mea_qrag_episodic_v3.json")
    for j_rel in sorted(jsons_citados):
        src_j = ORIGEM / j_rel
        if src_j.exists() and src_j.is_file():
            dst_j = DESTINO / j_rel
            dst_j.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_j, dst_j)
            print(f"  + {j_rel}")

    # Smoke-test dentro da pasta nova para provar independencia total
    print("\n=== TESTE DE INDEPENDENCIA EM C:\\MEA_v10 ===")
    proc = subprocess.run(
        [sys.executable, "-c", "import Chat_MEA_v9; print('BOOT_V10_BASE_OK')"],
        cwd=str(DESTINO),
        capture_output=True,
        text=True,
    )
    print("STDOUT:", proc.stdout.strip())
    if proc.stderr.strip():
        print("STDERR:", proc.stderr.strip())
    print(f"\nPronto! Pasta limpa criada em: {DESTINO}")


if __name__ == "__main__":
    main()