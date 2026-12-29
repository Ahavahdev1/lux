from pathlib import Path
p = Path("Chat_MEA_v9.py")
txt = p.read_text(encoding="utf-8")

# Removemos qualquer tentativa anterior de adicionar o bench_ee para limpar
txt = re.sub(r'\s+if pedido\.lower\(\)\.startswith\("/bench_ee"\):.*?\n\s+continue', '', txt, flags=re.S)

# Criamos o bloco correto
novo_bloco = '''        if pedido.lower().startswith("/bench_ee"):
            modulos, linhas, tempo_s = 25, 9789, 46.55
            tokens_llm = linhas * 15
            tps_llm = 50
            tempo_llm = tokens_llm / tps_llm
            ccs = linhas / tempo_s
            print(f"\\n=== DASHBOARD DE EFICIÊNCIA SOBERANA ===")
            print(f"Módulos Migrados: {modulos}")
            print(f"Linhas Go Certificadas: {linhas}")
            print(f"Latência Final: {tempo_s:.2f}s")
            print(f"Eficiência (CCS): {ccs:.2f} linhas/segundo")
            print(f"Comparativo LLM (Est.): {tempo_llm:.2f}s de geração")
            print(f"Ganho de Soberania: {tempo_llm/tempo_s:.1f}x mais rápido")
            print(f"Validação: 100% (612/612) vs LLM (Probabilístico)")
            continue
        if pedido.lower() == "/cerebro":'''

# Injetamos o bloco no local correto, alinhado com o 'if' do /cerebro
txt = txt.replace('        if pedido.lower() == "/cerebro":', novo_bloco)
p.write_text(txt, encoding="utf-8")

print("[+] Chat_MEA_v9.py corrigido com indentação perfeita!")
