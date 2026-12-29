from pathlib import Path

p = Path("rodar_experimento_cegis.py")
txt = p.read_text(encoding="utf-8")

# Executa explicitamente os dois arquivos do pacote Go: o gerado + o oráculo de teste
old_proc = 'proc = subprocess.run(["go", "run", "."], cwd=str(lab_dir), capture_output=True, text=True, timeout=10)'
new_proc = 'proc = subprocess.run(["go", "run", "luhnchk0_gen.go", "oracle_test.go"], cwd=str(lab_dir), capture_output=True, text=True, timeout=10)'
txt = txt.replace(old_proc, new_proc, 1)

p.write_text(txt, encoding="utf-8")

# Limpa a memória para rodar a demonstração limpa do ciclo completo
regras_f = Path("_experimento_aprendizado/regras_aprendidas.json")
if regras_f.exists():
    regras_f.unlink()

print("[+] Comando go run ajustado para compilar gerado + oraculo!")
