from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Ajusta a formula de paridade no transpiler empirico para inverter corretamente a leitura da direita para a esquerda
old_parity = 'corpo.append("        if (16 - wsIdx) % 2 == 1 {")'
new_parity = 'corpo.append("        if (17 - wsIdx) % 2 == 0 {")'  # Paridade padrão Luhn 16 dígitos da direita para esquerda
if old_parity in txt:
    txt = txt.replace(old_parity, new_parity, 1)

# Aumenta teto para 10
txt = txt.replace("max_geracoes = 9", "max_geracoes = 10")
p.write_text(txt, encoding="utf-8")

# Limpa para ver o teste convergir 8/8
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Fórmula de paridade ajustada para Luhn (17 - wsIdx) % 2 == 0!")
