# -*- coding: utf-8 -*-
import ast
import datetime
import shutil
import sys
from pathlib import Path

ALVO = Path("Chat_MEA_v8.py")

ANTIGO_BOOT = """    # --- TESTE CIRURGICO DE ENGINE POLIGLOTA ---
    try:
        passou, out = chat._executar_em_sandbox_dinamico('console.log("HELLO_JS_OK");', "js")
        print(f"\\n[!] AEI Poliglota Engine: {passou} | Saida: {out.strip()}")
    except Exception as e:
        print(f"\\n[!] Falha na Engine Poliglota: {e}")
    # ------------------------------------------"""

NOVO_BOOT = """    # --- DETECCAO DE RUNTIMES POLIGLOTAS ---
    import shutil as _sh
    _bins = {"python": sys.executable, "js": "node", "go": "go", "ruby": "ruby", "cobol": "cobc"}
    _ativos = [k for k, v in _bins.items() if (Path(v).exists() if k == "python" else _sh.which(v))]
    print(f"Runtimes Poliglotas ativos: {', '.join(_ativos)}")
    # ----------------------------------------"""

ANCORA_AJUDA = "  /exportar_lib [arquivo.py]          -> Exporta engramas como biblioteca Python"
NOVA_AJUDA = "\n  /exec <python|js|go|ruby|cobol>     -> Executa codigo direto no sandbox poliglota"

ANCORA_CMD = (
    '        if pedido.lower().startswith("/exportar_lib"):\n'
    '            chat.executar_comando_exportar_lib(pedido[13:].strip())\n'
    '            continue'
)

NOVO_CMD = '''        if pedido.lower().startswith("/exec"):
            lang = pedido[5:].strip().lower() or "python"
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} abaixo (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            tag_ex = "PASSOU" if ok else "FALHOU"
            print(f"\\nMEA [SANDBOX {lang.upper()} | {tag_ex}] ({ms_ex:.1f} ms):\\n{out}")
            print("-" * 95)
            continue'''

def main():
    if not ALVO.exists():
        print(f"[-] {ALVO} nao encontrado.")
        sys.exit(1)

    src = ALVO.read_text(encoding="utf-8")
    if 'pedido.lower().startswith("/exec")' in src:
        print("[!] Comando /exec ja esta implementado.")
        return

    for nome, anc in [("boot", ANTIGO_BOOT), ("ajuda", ANCORA_AJUDA), ("cmd", ANCORA_CMD)]:
        if anc not in src:
            print(f"[-] Ancora '{nome}' nao encontrada. Abortando sem alterar {ALVO}.")
            sys.exit(1)

    bkp_dir = Path("backups")
    bkp_dir.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bkp = bkp_dir / f"{ALVO.stem}_pre_exec_{ts}.py"
    shutil.copy2(ALVO, bkp)
    print(f"[+] Backup salvo em: {bkp}")

    novo_src = src.replace(ANTIGO_BOOT, NOVO_BOOT, 1)
    novo_src = novo_src.replace(ANCORA_AJUDA, ANCORA_AJUDA + NOVA_AJUDA, 1)
    novo_src = novo_src.replace(ANCORA_CMD, ANCORA_CMD + "\n" + NOVO_CMD, 1)

    ast.parse(novo_src)
    ALVO.write_text(novo_src, encoding="utf-8")
    print("[+] Comando /exec integrado e validado via ast.parse()!")

if __name__ == "__main__":
    main()