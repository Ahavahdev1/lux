from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Aumenta o teto de geracoes para permitir a convergencia final
txt = txt.replace("max_geracoes = 6", "max_geracoes = 8")
p.write_text(txt, encoding="utf-8")

# Limpa a memoria para assistir ao ciclo completo de 1 a 7 de ponta a ponta
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Teto expandido para 8 gerações!")
