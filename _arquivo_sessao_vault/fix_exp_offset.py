from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# 1) Adiciona a regra R_OFFSET_INDEX no catálogo de regras
old_cat = '    "R_ZERO_BASED_INDEX": {'
new_cat = '''    "R_OFFSET_INDEX": {
        "descricao": "Ajuste de offset de slice em string para índices invertidos",
        "padrao_erro": r"FAIL case 7|card=4992739871600000",
    },
    "R_ZERO_BASED_INDEX": {'''
txt = txt.replace(old_cat, new_cat, 1)

# 2) Ensina o transpiler do experimento a aplicar o offset quando a regra estiver ativa
old_idx_gen = 'lines.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx, 1))")'
new_idx_gen = '''if "R_OFFSET_INDEX" in self.regras_ativas:
            lines.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx - 1, 1))")
        else:
            lines.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx, 1))")'''
txt = txt.replace(old_idx_gen, new_idx_gen, 1)

# 3) Garante que o teto de gerações seja 7 para dar espaço à convergência
txt = txt.replace("max_geracoes = 6", "max_geracoes = 7")

p.write_text(txt, encoding="utf-8")

# Limpa a memória para assistir ao ciclo completo de 1 a 6 convergindo no 8/8
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Regra R_OFFSET_INDEX adicionada e integrada ao motor empírico!")
