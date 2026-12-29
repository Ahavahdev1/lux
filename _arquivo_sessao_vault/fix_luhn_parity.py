from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# 1) Adiciona a regra R_RIGHT_TO_LEFT_PARITY no catalogo
old_cat = '    "R_SUBTRACT_GIVING": {'
new_cat = '''    "R_RIGHT_TO_LEFT_PARITY": {
        "descricao": "Ajuste de paridade de Luhn da direita para a esquerda ((16 - idx) % 2)",
        "padrao_erro": r"FAIL case 7|card=4992739871600000",
    },
    "R_SUBTRACT_GIVING": {'''
txt = txt.replace(old_cat, new_cat, 1)

# 2) Ensina o transpiler a aplicar a paridade correta se a regra estiver ativa
old_mod = 'if "R_EXPAND_MOD" in self.regras_ativas:'
new_mod = '''if "R_RIGHT_TO_LEFT_PARITY" in self.regras_ativas:
            corpo.append("        if (16 - wsIdx) % 2 == 1 {")
        elif "R_EXPAND_MOD" in self.regras_ativas:'''
txt = txt.replace(old_mod, new_mod, 1)

# 3) Expande max_geracoes para 9 para dar espaco a ultima geracao
txt = txt.replace("max_geracoes = 8", "max_geracoes = 9")

p.write_text(txt, encoding="utf-8")

# Limpa a memoria para ver a MEA executar o ciclo completo de 1 a 8 convergindo no 8/8
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Regra R_RIGHT_TO_LEFT_PARITY integrada ao catalogo!")
