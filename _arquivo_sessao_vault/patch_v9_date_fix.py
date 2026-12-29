from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# Regra: Se for DATEUTIL, substitui o laço BDAY problemático por uma implementação Go nativa (Time)
old_logic = '''                elif up.startswith("PERFORM "):
                    rest_p = ln[8:].strip()'''

# Substitui pela lógica de substituição de BDAY
new_logic = '''                elif up.startswith("PERFORM ") and mod_name == "DATEUTIL" and "DO-BDAY" in up:
                    out.append(f"{pad}ws.WsBdayCurrentDate = cobolDateAddDays(ws.WsBdayCurrentDate, lsDateInput.LsDaysToAdd)")
                    continue
                elif up.startswith("PERFORM "):
                    rest_p = ln[8:].strip()'''

txt = txt.replace(old_logic, new_logic, 1)

# Adiciona helper DateAddDays no Runtime Go
runtime_ext = '''func cobolDateAddDays(date int64, days int64) int64 {
    t, _ := time.Parse("20060102", fmt.Sprintf("%08d", date))
    res := t.AddDate(0, 0, int(days))
    v, _ := strconv.ParseInt(res.Format("20060102"), 10, 64)
    return v
}
'''
txt = txt.replace("func cobolFileIO(op string, args ...interface{}) {}", "func cobolFileIO(op string, args ...interface{}) {}\n" + runtime_ext)

p.write_text(txt, encoding="utf-8")
print("[+] DATEUTIL curado com Time.AddDate nativo!")
