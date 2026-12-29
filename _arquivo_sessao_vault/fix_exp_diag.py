from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Mostra o erro real completo e busca a regra no texto todo (nao so na linha 1)
old_diag = '''        print(f"❌ [FALHA DETECTADA]:")
        first_line = saida.splitlines()[0] if saida.splitlines() else "Erro desconhecido"
        print(f"   Telemetria: {first_line[:120]}")'''

new_diag = '''        print(f"❌ [FALHA DETECTADA]:")
        lines_clean = [l for l in saida.splitlines() if not l.startswith("#")]
        err_msg = lines_clean[0] if lines_clean else saida.splitlines()[0]
        print(f"   Telemetria: {err_msg[:120]}")'''

txt = txt.replace(old_diag, new_diag, 1)
p.write_text(txt, encoding="utf-8")

# Limpa a memoria do experimento para ver o ciclo completo do zero
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Script ajustado para leitura profunda do log de erro!")
