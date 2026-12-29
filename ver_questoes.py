import json

d = json.load(open("relatorio_auditoria_aime2026.json", encoding="utf-8"))
for it in d["detalhes"]:
    if it["idx"] in (1, 2, 4):
        print(f"=== QUESTÃO {it['idx']} (Gold: {it['gold']}) ===")
        print(it["enunciado_bruto"])
        print("-" * 80)