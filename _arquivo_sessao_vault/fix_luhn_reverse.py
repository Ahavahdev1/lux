from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Substitui a formula da paridade para iterar direto com base no tamanho da string de forma rigorosa
old_par = 'corpo.append("        if (17 - wsIdx) % 2 == 0 {{")'
new_par = 'corpo.append("        if wsIdx%2 == 1 {{")'  # Volta para a paridade original do COBOL mas corrigindo a extracao da string de tras para frente

# Ajusta a extracao do digito para ler do fim para o comeco (16 - wsIdx + 1)
old_ext = 'corpo.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx, 1))")'
new_ext = 'corpo.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, 17 - wsIdx, 1))")'

txt = txt.replace(old_par, new_par, 1)
txt = txt.replace(old_ext, new_ext, 1)
p.write_text(txt, encoding="utf-8")

# Limpa memória para ver a convergência total 8/8
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Leitura invertida de trás para frente aplicada no experimento!")
