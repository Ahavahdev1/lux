# -*- coding: utf-8 -*-
"""
BELA SOBERANA v3.0: SÍNTESE GUEMÁTRICA COM ARCO DA ORAÇÃO
- Arco Natural da Linguagem: Sujeito -> Verbo -> Complemento -> Encerramento
- Zero alucinação, zero LLM externa, 100% matemática em CPU
- Concordância Estrita de Gênero (Masculino / Feminino)
- Diferenciação por Magnitude e Momento Angular das Letras
"""
import math

VALORES_GUEMATRIA = {
    'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5, 'f': 6, 'g': 7, 'h': 8, 'i': 9,
    'j': 10, 'k': 20, 'l': 30, 'm': 40, 'n': 50, 'o': 60, 'p': 70, 'q': 80,
    'r': 90, 's': 100, 't': 200, 'u': 300, 'v': 400, 'w': 500, 'x': 600, 'y': 700, 'z': 800,
    'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9,
    'י': 10, 'כ': 20, 'ל': 30, 'מ': 40, 'נ': 50, 'ס': 60, 'ע': 70, 'פ': 80,
    'צ': 90, 'ק': 100, 'ר': 200, 'ש': 300, 'ת': 400
}

def calcular_guematria(palavra: str) -> int:
    return sum(VALORES_GUEMATRIA.get(c.lower(), 1) for c in palavra if c.isalnum() or '\u0590' <= c <= '\u05FF')

def calcular_momento_letras(texto: str) -> int:
    return sum((idx + 1) * VALORES_GUEMATRIA.get(c.lower(), 1) for idx, c in enumerate(texto) if c.isalnum() or '\u0590' <= c <= '\u05FF')

def mispar_katan(n: int) -> int:
    while n > 9:
        n = sum(int(d) for d in str(n))
    return n

# ==============================================================================
# VOCABULÁRIO EQUILIBRADO E CONCORDANTE (m=masculino, f=feminino, n=neutro)
# ==============================================================================
VOCABULARIO_EXPANDIDO = [
    # Substantivos Masculinos
    ("caminho", "substantivo", "m"), ("sentido", "substantivo", "m"), ("diálogo", "substantivo", "m"),
    ("amigo", "substantivo", "m"), ("silêncio", "substantivo", "m"), ("universo", "substantivo", "m"),
    ("tempo", "substantivo", "m"), ("entendimento", "substantivo", "m"), ("coração", "substantivo", "m"),
    ("pensamento", "substantivo", "m"), ("infinito", "substantivo", "m"), ("bem", "substantivo", "m"),
    ("dia", "substantivo", "m"), ("mundo", "substantivo", "m"), ("mistério", "substantivo", "m"),
    ("ser", "substantivo", "m"), ("passo", "substantivo", "m"),

    # Substantivos Femininos
    ("shalom", "substantivo", "f"), ("paz", "substantivo", "f"), ("harmonia", "substantivo", "f"),
    ("verdade", "substantivo", "f"), ("sabedoria", "substantivo", "f"), ("luz", "substantivo", "f"),
    ("vida", "substantivo", "f"), ("presença", "substantivo", "f"), ("consciência", "substantivo", "f"),
    ("alma", "substantivo", "f"), ("clareza", "substantivo", "f"), ("serenidade", "substantivo", "f"),
    ("força", "substantivo", "f"), ("beleza", "substantivo", "f"), ("palavra", "substantivo", "f"),
    ("criação", "substantivo", "f"), ("mente", "substantivo", "f"), ("gratidão", "substantivo", "f"),

    # Adjetivos Masculinos
    ("profundo", "adjetivo", "m"), ("sereno", "adjetivo", "m"), ("vivo", "adjetivo", "m"),
    ("pleno", "adjetivo", "m"), ("verdadeiro", "adjetivo", "m"), ("luminoso", "adjetivo", "m"),
    ("claro", "adjetivo", "m"), ("calmo", "adjetivo", "m"), ("novo", "adjetivo", "m"),

    # Adjetivos Femininos
    ("profunda", "adjetivo", "f"), ("serena", "adjetivo", "f"), ("viva", "adjetivo", "f"),
    ("plena", "adjetivo", "f"), ("verdadeira", "adjetivo", "f"), ("luminosa", "adjetivo", "f"),
    ("clara", "adjetivo", "f"), ("calma", "adjetivo", "f"), ("nova", "adjetivo", "f"),

    # Artigos Definidos e Indefinidos
    ("o", "artigo", "m"), ("um", "artigo", "m"), ("nosso", "artigo", "m"),
    ("a", "artigo", "f"), ("uma", "artigo", "f"), ("nossa", "artigo", "f"),

    # Pronomes Pessoais
    ("eu", "pronome", "n"), ("você", "pronome", "n"), ("nós", "pronome", "n"),

    # Verbos (O Núcleo da Ação)
    ("ilumina", "verbo", "n"), ("guia", "verbo", "n"), ("revela", "verbo", "n"),
    ("transforma", "verbo", "n"), ("habita", "verbo", "n"), ("desperta", "verbo", "n"),
    ("traz", "verbo", "n"), ("acolhe", "verbo", "n"), ("conecta", "verbo", "n"),
    ("vibra", "verbo", "n"), ("ecoa", "verbo", "n"), ("encontra", "verbo", "n"),
    ("compreende", "verbo", "n"), ("floresce", "verbo", "n"), ("fortalece", "verbo", "n"),
    ("sente", "verbo", "n"), ("constrói", "verbo", "n"), ("expressa", "verbo", "n"),

    # Preposições Puras
    ("com", "preposicao", "n"), ("em", "preposicao", "n"), ("para", "preposicao", "n"),
    ("sobre", "preposicao", "n"),

    # Preposições Contraídas (com artigo embutido - exigem substantivo concordante!)
    ("no", "preposicao_artigo", "m"), ("na", "preposicao_artigo", "f"),
    ("do", "preposicao_artigo", "m"), ("da", "preposicao_artigo", "f"),

    # Ponto Final
    (".", "fim", "n")
]

# Inicialização do Banco Matemático
DICIONARIO = {}
for w, classe, gen in VOCABULARIO_EXPANDIDO:
    g = calcular_guematria(w)
    mom = calcular_momento_letras(w)
    DICIONARIO[w] = {
        "g": g,
        "mom": mom,
        "fase1": (g % 360) * (math.pi / 180.0),
        "fase2": (mom % 360) * (math.pi / 180.0),
        "raiz": mispar_katan(g),
        "polaridade": "luz" if g % 2 != 0 else "vaso",
        "classe": classe,
        "genero": gen
    }

def obter_classes_do_arco(classe_atual: str, tem_verbo: bool, len_frase: int) -> list:
    """
    O ARCO DA ORAÇÃO:
    Garante a estrutura natural de Sujeito -> Verbo -> Complemento -> Ponto.
    """
    if classe_atual == "pronome":
        # Depois de 'eu' ou 'você', é OBRIGATÓRIO um verbo!
        return ["verbo"]
    
    elif classe_atual == "artigo":
        # Depois de artigo ('o', 'a'), DEVE vir o substantivo!
        return ["substantivo"]
    
    elif classe_atual in ("preposicao", "preposicao_artigo"):
        # Depois de preposição, vem artigo ou substantivo direto
        if classe_atual == "preposicao_artigo":
            return ["substantivo"]
        return ["artigo", "substantivo"]
    
    elif classe_atual == "verbo":
        # Depois de verbo: NUNCA outro verbo! Deve vir o complemento (artigo, preposição ou substantivo)
        cands = ["artigo", "preposicao_artigo", "preposicao", "substantivo"]
        if len_frase >= 5:
            cands.append("fim")
        return cands
    
    elif classe_atual == "substantivo":
        if not tem_verbo:
            # Se ainda não temos verbo na frase, o verbo DEVE entrar agora!
            return ["verbo", "adjetivo"]
        else:
            # Se já temos verbo, podemos qualificar (adjetivo), abrir preposição ou encerrar
            cands = ["adjetivo", "preposicao", "preposicao_artigo"]
            if len_frase >= 4:
                cands.append("fim")
            return cands
    
    elif classe_atual == "adjetivo":
        cands = ["preposicao", "preposicao_artigo"]
        if len_frase >= 4:
            cands.append("fim")
        return cands
    
    return ["substantivo", "verbo", "fim"]

def calcular_afinidade_precisa(cand_w: str, estado: dict, historico: list, tem_verbo: bool) -> float:
    cand = DICIONARIO[cand_w]

    # 1. Trava Estrita de Concordância de Gênero
    ultimo_genero = estado.get("ultimo_genero", "n")
    if cand["classe"] in ("adjetivo", "artigo", "preposicao_artigo"):
        if ultimo_genero in ("m", "f") and cand["genero"] in ("m", "f"):
            if cand["genero"] != ultimo_genero:
                return -999.0  # Bloqueia choque de gênero
    elif cand["classe"] == "substantivo":
        # Se viemos de um artigo ('o', 'a', 'no', 'na'), o substantivo DEVE casar
        if ultimo_genero in ("m", "f") and cand["genero"] in ("m", "f"):
            if cand["genero"] != ultimo_genero:
                return -999.0

    # 2. Interferência Quântica Dupla (Fase + Momento das Letras)
    onda_g = math.cos(abs(estado["fase1"] - cand["fase1"]))
    onda_mom = math.cos(abs(estado["fase2"] - cand["fase2"]))
    onda_total = (0.60 * onda_g) + (0.40 * onda_mom)

    # 3. Harmonia da Raiz Digital (Mispar Katan)
    raiz_frase = mispar_katan(estado["soma_g"])
    harmonia_raiz = 1.0 - (abs(raiz_frase - cand["raiz"]) / 9.0)

    # 4. Equilíbrio de Polaridade (Luz x Vaso)
    bonus_polaridade = 0.20 if cand["polaridade"] != estado["ultima_polaridade"] else -0.10

    # 5. Penalidade de Repetição
    penalidade_rep = -4.0 if cand_w in historico and cand_w != "." else 0.0

    # 6. Condição Harmônica de Fechamento (Ponto Final)
    if cand_w == ".":
        if not tem_verbo or len(historico) < 4:
            return -999.0  # Nunca fecha sem verbo ou com frase incompleta
        return (len(historico) * 0.35) + onda_total

    return (0.45 * onda_total) + (0.35 * harmonia_raiz) + bonus_polaridade + penalidade_rep

def sintetizar_conversa(estimulo: str) -> str:
    g_input = calcular_guematria(estimulo)
    mom_input = calcular_momento_letras(estimulo)

    estado = {
        "soma_g": g_input,
        "fase1": (g_input % 360) * (math.pi / 180.0),
        "fase2": (mom_input % 360) * (math.pi / 180.0),
        "ultima_polaridade": "luz" if g_input % 2 != 0 else "vaso",
        "ultimo_genero": "n"
    }

    # 1. Abertura da Onda: Escolhe a primeira palavra de abertura (Sujeito, Pronome ou Artigo)
    iniciais = [w for w, d in DICIONARIO.items() if d["classe"] in ("pronome", "artigo", "substantivo")]
    palavra_atual = max(
        iniciais,
        key=lambda w: (math.cos(estado["fase1"] - DICIONARIO[w]["fase1"]) * 0.6) +
                      (math.cos(estado["fase2"] - DICIONARIO[w]["fase2"]) * 0.4)
    )

    frase = [palavra_atual]
    tem_verbo = (DICIONARIO[palavra_atual]["classe"] == "verbo")
    
    if DICIONARIO[palavra_atual]["genero"] in ("m", "f"):
        estado["ultimo_genero"] = DICIONARIO[palavra_atual]["genero"]

    # 2. Condução Autoregressiva pelo Arco da Oração
    for _ in range(12):
        dados_atual = DICIONARIO[palavra_atual]
        estado["soma_g"] += dados_atual["g"]
        estado["fase1"] = (estado["fase1"] + dados_atual["fase1"]) / 2.0
        estado["fase2"] = (estado["fase2"] + dados_atual["fase2"]) / 2.0
        estado["ultima_polaridade"] = dados_atual["polaridade"]

        # Atualiza o gênero contextual para a próxima concordância
        if dados_atual["classe"] in ("artigo", "preposicao_artigo", "substantivo"):
            if dados_atual["genero"] in ("m", "f"):
                estado["ultimo_genero"] = dados_atual["genero"]

        # Obtém as classes permitidas pela etapa do arco
        classes_validas = obter_classes_do_arco(dados_atual["classe"], tem_verbo, len(frase))
        candidatas = [w for w, d in DICIONARIO.items() if d["classe"] in classes_validas]

        # A Guematria avalia livremente todas as candidatas válidas
        melhor_palavra = max(candidatas, key=lambda w: calcular_afinidade_precisa(w, estado, frase, tem_verbo))

        if melhor_palavra == ".":
            frase.append(".")
            break

        if DICIONARIO[melhor_palavra]["classe"] == "verbo":
            tem_verbo = True

        frase.append(melhor_palavra)
        palavra_atual = melhor_palavra

    return " ".join(frase).replace(" .", ".").capitalize()

def iniciar_chat():
    print("\n" + "="*70)
    print("💎 BELA SOBERANA v3.0: ARCO DA ORAÇÃO ATIVADO")
    print("Sintaxe natural humana + Guematria pura em CPU.")
    print("Digite 'sair' para encerrar.")
    print("="*70)

    while True:
        try:
            texto = input("\nVocê > ").strip()
            if not texto: continue
            if texto.lower() in ("sair", "exit", "quit"): break

            g_val = calcular_guematria(texto)
            mom_val = calcular_momento_letras(texto)
            raiz = mispar_katan(g_val)
            resposta = sintetizar_conversa(texto)
            
            print(f"Bela [G={g_val} | Mom={mom_val} | R={raiz}] > {resposta}")

        except (KeyboardInterrupt, EOFError):
            break

if __name__ == "__main__":
    iniciar_chat()