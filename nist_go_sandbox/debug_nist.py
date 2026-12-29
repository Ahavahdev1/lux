from pathlib import Path

p = Path("nc101a.go")
txt = p.read_text(encoding="utf-8")
old = 'if strings.TrimRight(ws.TestResults.POrF, " ") == strings.TrimRight("FAIL*", " ") {'
new = old + '\n            fmt.Println("DEBUG FAIL ->", ws.AnsiReference, ws.TestResults.ParName, "REC-CT:", ws.RecCt, "REMARK:", ws.TestResults.ReMark, "COMP:", ws.TestComputed, "CORR:", ws.TestCorrect)'
assert old in txt, "Trecho nao encontrado"
p.write_text(txt.replace(old, new, 1), encoding="utf-8")
print("Debug injetado!")
