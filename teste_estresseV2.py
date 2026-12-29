# Gabarito de Validação
import statistics

def processar_fluxo_financeiro(dados):
    # Regra de negócio: remover outliers extremos (acima de 1000)
    filtrados = [x for x in dados if x < 1000]
    return {
        "media": round(statistics.mean(filtrados), 2),
        "desvio": round(statistics.stdev(filtrados), 2),
        "total_itens": len(filtrados)
    }

# Teste
dados_input = [100, 200, 500, 1500, 300] # 1500 deve ser removido
resultado = processar_fluxo_financeiro(dados_input)
assert resultado == {"media": 275.0, "desvio": 150.0, "total_itens": 3}