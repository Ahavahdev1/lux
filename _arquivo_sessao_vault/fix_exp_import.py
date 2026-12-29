from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Adiciona a regra de higienizacao de imports Go no catalogo
old_cat = '    "R_SUBTRACT_GIVING": {'
new_cat = '''    "R_GUARD_UNUSED_IMPORTS": {
        "descricao": "Guarda de imports não utilizados em Go via var _ = pkg.Sym",
        "padrao_erro": r'imported and not used',
    },
    "R_SUBTRACT_GIVING": {'''
txt = txt.replace(old_cat, new_cat, 1)

# Se R_GUARD_UNUSED_IMPORTS estiver ativa, adiciona as guardas no runtime
old_rt = '''func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }'''
new_rt = '''var (
    _ = fmt.Sprint
    _ = strconv.Atoi
    _ = strings.TrimSpace
)
func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }'''

# Ajusta o gerador para aplicar as guardas se a regra for aprendida
old_gen_rt = '''        # Interpreta as instruções do COBOL sob a ótica das regras ativas'''
new_gen_rt = '''        if "R_GUARD_UNUSED_IMPORTS" in self.regras_ativas:
            runtime_use = runtime.replace("func cobolMod", """var (
    _ = fmt.Sprint
    _ = strconv.Atoi
    _ = strings.TrimSpace
)
func cobolMod""")
        else:
            runtime_use = runtime

        # Interpreta as instruções do COBOL sob a ótica das regras ativas'''
txt = txt.replace(old_gen_rt, new_gen_rt, 1)
txt = txt.replace("return runtime + \"\\n\" + \"\\n\".join(corpo) + \"\\n\"", "return runtime_use + \"\\n\" + \"\\n\".join(corpo) + \"\\n\"")

p.write_text(txt, encoding="utf-8")

# Limpa a memoria para rodar o ciclo completo do zero
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Regra R_GUARD_UNUSED_IMPORTS adicionada ao catalogo!")
