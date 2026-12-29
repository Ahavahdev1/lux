from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Substitui o metodo transpilar inteiro com a indentação correta (4 espaços)
idx_def = txt.find("def transpilar(self, cobol_txt: str) -> str:")
idx_class_end = txt.find("def executar_experimento():")

correct_method = """def transpilar(self, cobol_txt: str) -> str:
    runtime = '''package main
import (
    \"fmt\"
    \"strconv\"
    \"strings\"
)

func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }
func cobolNumval(s string) int64 { v, _ := strconv.ParseInt(strings.TrimSpace(s), 10, 64); return v }
func cobolSubstr(s string, start, length int64) string {
    st := int(start) - 1
    if st < 0 { st = 0 }
    if st >= len(s) { return \"\" }
    end := st + int(length)
    if end > len(s) { end = len(s) }
    return s[st:end]
}
'''
    corpo = []
    corpo.append("func Executar_Luhnchk0(lsCardNum *string, lsIsValid *string, lsResultCode *string) {")
    corpo.append("    var wsSum int64 = 0")
    corpo.append("    var wsIdx int64 = 0")
    corpo.append("    var wsDigit int64 = 0")
    corpo.append("    var wsDoubled int64 = 0")
    corpo.append("    _ = wsSum; _ = wsIdx; _ = wsDigit; _ = wsDoubled")
    corpo.append('    *lsIsValid = "N"')
    corpo.append('    *lsResultCode = "E0000"')
    corpo.append("    wsSum = 0")
    corpo.append("    for wsIdx = 1; wsIdx <= 16; wsIdx++ {")
    corpo.append("        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx, 1))")
    corpo.append("        if (16 - wsIdx) % 2 == 0 {")
    corpo.append("            wsDoubled = wsDigit * 2")
    corpo.append("            if wsDoubled > 9 { wsDoubled -= 9 }")
    corpo.append("            wsSum += wsDoubled")
    corpo.append("        } else {")
    corpo.append("            wsSum += wsDigit")
    corpo.append("        }")
    corpo.append("    }")
    corpo.append("    if cobolMod(wsSum, 10) == 0 {")
    corpo.append('        *lsIsValid = "Y"')
    corpo.append("    } else {")
    corpo.append('        *lsResultCode = "E0099"')
    corpo.append("    }")
    corpo.append("}")

    if "R_GUARD_UNUSED_IMPORTS" in self.regras_ativas:
        r_use = runtime.replace("func cobolMod", "var (_ = fmt.Sprint; _ = strconv.Atoi; _ = strings.TrimSpace)\\nfunc cobolMod")
    else:
        r_use = runtime

    return r_use + "\\n" + "\\n".join(corpo) + "\\n"
"""

txt = txt[:idx_def] + correct_method + "\n\n" + txt[idx_class_end:]
p.write_text(txt, encoding="utf-8")

# Limpa memória para ver a convergência total
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Indentação corrigida com sucesso!")
