# -*- coding: utf-8 -*-
"""
==============================================================================
AUDITOR DO COFRE EPISÓDICO — RAIO-X DA APRENDIZAGEM AUTÔNOMA DA MEA
==============================================================================
"""
import json
from pathlib import Path

def auditar():
    indice_path = Path("scripts_gerados/solucoes_episodicas/indice_episodico.json")
    if not indice_path.exists():
        print("❌ Nenhum cofre episódico encontrado ainda.")
        return

    dados = json.loads(indice_path.read_text(encoding="utf-8"))
    total = len(dados)

    print("=" * 90)
    print(f"🧠 RAIO-X DO COFRE EPISÓDICO DA MEA — TOTAL DE APRENDIZADOS: {total}")
    print("=" * 90)

    # Filtra o que veio da curiosidade autônoma vs o usuário
    curiosidade_itens = [v for v in dados.values() if v.get("autor") == "curiosidade_mea"]
    usuario_itens = [v for v in dados.values() if v.get("autor") == "usuario"]

    print(f"💡 Soluções sintetizadas por Curiosidade Ociosa : {len(curiosidade_itens)}")
    print(f"👤 Soluções solicitadas por Humanos (Você)    : {len(usuario_itens)}")
    print("-" * 90)

    print("🔍 Amostra das últimas 10 sinapses criadas autonomamente:")
    for chave, meta in list(dados.items())[-10:]:
        print(f"   • [{chave}] Módulos: {meta['modulos']}")
        print(f"     Prompt : \"{meta['prompt']}\"")
        print(f"     Criado : {meta['criado_em']} | Reusos: {meta['reusos']}")
        print(f"     Arquivo: {meta['arquivo']}")
        print("   " + "-" * 75)

    print("=" * 90)

if __name__ == "__main__":
    auditar()