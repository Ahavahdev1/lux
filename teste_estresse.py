# -*- coding: utf-8 -*-
import os
import tempfile
import time
from mea import QuantumFractalMemory

def testar_consulta(memoria, titulo, pergunta, esperado):
    t_inicio = time.perf_counter()
    evidencias = memoria.recall(pergunta, top_k=1)
    latencia_ms = (time.perf_counter() - t_inicio) * 1000

    print(f"\n[{titulo}]")
    print(f"  Pergunta : \"{pergunta}\"")
    print(f"  Esperado : {esperado}")

    if not evidencias:
        print(f"  Resultado: NENHUM RETORNO (0.0%) | Latência: {latencia_ms:.4f} ms")
        return latencia_ms

    match = evidencias[0]
    score = match["quantum_resonance"]
    status = "APROVADO (>= 65%)" if score >= 65.0 else "ABSTENÇÃO (< 65%)"

    print(f"  Status   : {status}")
    print(f"  Score    : {score}% | Doc encontrado: [{match['key']}] | Latência: {latencia_ms:.4f} ms")
    print(f"  Texto    : \"{match['content']}\"")
    return latencia_ms

with tempfile.TemporaryDirectory() as tmpdir:
    vault_path = os.path.join(tmpdir, "vault_teste.json")
    memoria = QuantumFractalMemory(memory_file=vault_path, n_qubits=64)

    # 1. Indexa os mesmos 5 documentos originais
    memoria.remember("pol_vale_refeicao", "O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.", "rh")
    memoria.remember("pol_home_office", "O regime de home office exige no mínimo 6 meses de empresa e aprovação prévia do gestor direto.", "rh")
    memoria.remember("contrato_fornecedor_A", "O fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.", "suprimentos")
    memoria.remember("clausula_rescisao_beta", "A rescisão do contrato Beta exige aviso prévio exato de 30 dias, sob pena de multa equivalente a 1 fatura mensal.", "juridico")
    memoria.remember("norma_fabrica_01", "O acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo (capacete, óculos e bota com biqueira de aço). Visitantes são proibidos.", "seguranca")

    print("=" * 85)
    print("TESTE 1: SINÔNIMOS E PARÁFRASES (Verifica se entende sentido sem repetir palavras)")
    print("=" * 85)

    testes_sinonimos = [
        ("Sinônimo RH", "Quem faz estágio ganha vale-alimentação?", "pol_vale_refeicao"),
        ("Sinônimo Segurança", "Pessoas de fora podem visitar a área das caldeiras?", "norma_fabrica_01"),
        ("Sinônimo Home Office", "Posso trabalhar de casa no meu primeiro mês de contrato?", "pol_home_office"),
        ("Sinônimo Jurídico", "Quanto tempo antes preciso avisar para cancelar o acordo Beta?", "clausula_rescisao_beta"),
    ]
    for titulo, pergunta, esperado in testes_sinonimos:
        testar_consulta(memoria, titulo, pergunta, esperado)

    print("\n" + "=" * 85)
    print("TESTE 2: ARMADILHAS (Palavras da base misturadas sem resposta real)")
    print("=" * 85)

    testes_armadilha = [
        ("Armadilha 1", "Qual a cor do capacete exigida no home office?", "ABSTENÇÃO"),
        ("Armadilha 2", "O fornecedor Beta entrega insumos de TI para estagiários?", "ABSTENÇÃO"),
        ("Armadilha 3", "Qual o valor da multa se o colaborador CLT atrasar?", "ABSTENÇÃO"),
    ]
    for titulo, pergunta, esperado in testes_armadilha:
        testar_consulta(memoria, titulo, pergunta, esperado)

    print("\n" + "=" * 85)
    print("TESTE 3: ESCALA (Adicionando +200 documentos para testar a latência)")
    print("=" * 85)

    t_idx = time.perf_counter()
    for i in range(200):
        memoria.remember(
            f"doc_extra_{i}",
            f"Documento operacional número {i} referente ao procedimento interno do departamento {i % 10} sobre auditoria e conformidade de processos.",
            "geral"
        )
    print(f"Indexação de +200 documentos levou: {(time.perf_counter() - t_idx) * 1000:.2f} ms")

    lat_escala = testar_consulta(
        memoria,
        "Busca com 205 docs",
        "Qual o teto de preço para o fornecedor Alpha de insumos de TI?",
        "contrato_fornecedor_A"
    )
    print(f"\n-> Compare a latência acima ({lat_escala:.4f} ms) com a anterior (~0.76 ms).")
    print("=" * 85)