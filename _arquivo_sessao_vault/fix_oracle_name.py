from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")
txt = txt.replace("oracle_test.go", "oracle_main.go")
p.write_text(txt, encoding="utf-8")

# Limpa memória para rodar a demonstração limpa do zero
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Oráculo renomeado para oracle_main.go!")
