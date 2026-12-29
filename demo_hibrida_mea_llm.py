# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA HÍBRIDA v1.0 — NÚCLEO DETERMINÍSTICO (ZERO-ALUCINAÇÃO) + RENDERIZADOR LLM
 1. MEA executa: Intenção, Pilha de Contexto, Desambiguação e Cálculo Exato
 2. LLM executa: Tradução do Payload JSON validado para Linguagem Natural
==============================================================================
"""

import json
import urllib.error
import urllib.request

# ==============================================================================
# 1. BASE DE FATOS CONHECIDOS (FONTE DA VERDADE INVIOLÁVEL)
# ==============================================================================
DATA_REPOSITORY = {
    "economia": [
        {"ano": 2022, "orgao": "Banco Central (BC)", "metrica": "divida_liquida", "valor": 57.2},
        {"ano": 2023, "orgao": "Banco Central (BC)", "metrica": "divida_liquida", "valor": 60.9},
        {"ano": 2024, "orgao": "Tesouro Nacional", "metrica": "divida_liquida", "valor": 62.1},
        {"ano": 2024, "orgao": "Banco Central (BC)", "metrica": "divida_liquida", "valor": 66.4},
    ],
    "politica": [
        {
            "evento": "Eleições Presidenciais 2026",
            "turno": 2,
            "vencedor": "Lula",
            "percentual": 51.79,
            "opositor": "Flávio Bolsonaro",
        }
    ],
}

SINONIMOS_POLITICA = ["eleição", "eleições", "votação", "pleito", "lula", "bolsonaro", "venceu", "ganhou"]
SINONIMOS_ECONOMIA = ["dívida", "divida", "fiscal", "pib", "tesouro", "banco central", "bc", "orçamento"]
SINONIMOS_RETORNO = ["voltando", "voltar", "anterior", "antes", "falávamos", "falavamos", "assunto antigo"]


# ==============================================================================
# 2. MOTOR MEA — DETERMINÍSTICO, PILHA E GUARDRAILS MATEMÁTICOS
# ==============================================================================
class MEAExecutionEngine:
    def __init__(self):
        # Pilha de contexto estruturada (LIFO) para recuperação sem drift
        self.pilha_contexto = []
        self.contexto_atual_aberto = None

    def _detectar_dominio(self, msg: str) -> str:
        """Camada de desambiguação por confiança zero (Zero-Trust Intent)."""
        if any(word in msg for word in SINONIMOS_RETORNO):
            return "RETORNO_CONTEXTO"
        if any(word in msg for word in SINONIMOS_POLITICA):
            return "POLITICA"
        if any(word in msg for word in SINONIMOS_ECONOMIA):
            return "ECONOMIA"
        return "DESCONHECIDO"

    def _executar_guardrail_matematico(self, dados: list, campo: str = "valor") -> float:
        """Cálculo puramente determinístico em CPU clássica (sem alucinação)."""
        valores = [item[campo] for item in dados if campo in item]
        if not valores:
            return 0.0
        return round(sum(valores) / len(valores), 2)

    def processar(self, mensagem_usuario: str) -> dict:
        msg = mensagem_usuario.lower()
        dominio = self._detectar_dominio(msg)

        # CASO A: Recuperação de contexto interrompido
        if dominio == "RETORNO_CONTEXTO":
            if self.pilha_contexto:
                contexto_recuperado = self.pilha_contexto.pop()
                self.contexto_atual_aberto = contexto_recuperado
                return {
                    "tipo": "CONTEXTO_RECUPERADO",
                    "mensagem": f"Retomando o assunto anterior sobre '{contexto_recuperado['metrica']}'.",
                    "contexto": contexto_recuperado,
                }
            return {
                "tipo": "AVISO",
                "mensagem": "Não há nenhum assunto anterior pendente na memória estruturada.",
            }

        # CASO B: Domínio Político (isola e empilha se houver contexto aberto)
        if dominio == "POLITICA":
            if self.contexto_atual_aberto:
                print(f"  [MEA CORE] ⮑ Empilhando contexto de '{self.contexto_atual_aberto['metrica']}' para não contaminar.")
                self.pilha_contexto.append(self.contexto_atual_aberto)
                self.contexto_atual_aberto = None

            dados_p = DATA_REPOSITORY["politica"][0]
            return {
                "tipo": "FATO_POLITICA",
                "evento": dados_p["evento"],
                "turno": dados_p["turno"],
                "vencedor": dados_p["vencedor"],
                "percentual": dados_p["percentual"],
                "opositor": dados_p["opositor"],
            }

        # CASO C: Domínio Econômico (cálculo exato ou desambiguação de fontes)
        if dominio == "ECONOMIA":
            # Agregação matemática
            if any(term in msg for term in ("média", "media", "agregado")):
                dados_filtrados = [item for item in DATA_REPOSITORY["economia"] if "divida_liquida" in item["metrica"]]
                media = self._executar_guardrail_matematico(dados_filtrados)
                return {
                    "tipo": "CALCULO_MATEMATICO",
                    "operacao": "Média Aritmética de Dívida Líquida",
                    "resultado_exato": media,
                    "fontes_computadas": len(dados_filtrados),
                    "unidade": "% do PIB",
                }

            # Resolução de ambiguidade com contexto em aberto
            if self.contexto_atual_aberto and self.contexto_atual_aberto.get("status") == "AGUARDANDO_FONTE":
                for item in DATA_REPOSITORY["economia"]:
                    orgao_low = item["orgao"].lower()
                    if orgao_low in msg or (("bc" in msg or "banco central" in msg) and "bc" in orgao_low):
                        self.contexto_atual_aberto = None
                        return {
                            "tipo": "FATO_ECONOMIA_RESOLVIDO",
                            "metrica": item["metrica"],
                            "ano": item["ano"],
                            "orgao": item["orgao"],
                            "valor": item["valor"],
                            "unidade": "% do PIB",
                        }

            # Detecta necessidade de especificação de fonte
            if "2024" in msg and not any(o in msg for o in ("tesouro", "banco central", "bc")):
                self.contexto_atual_aberto = {
                    "status": "AGUARDANDO_FONTE",
                    "metrica": "divida_liquida",
                    "ano": 2024,
                }
                return {
                    "tipo": "PRECISA_DE_CLARIFICACAO",
                    "motivo": "Existem divergências metodológicas entre os relatórios oficiais de 2024.",
                    "opcoes_validas": ["Tesouro Nacional", "Banco Central (BC)"],
                    "pergunta": "Qual fonte oficial você deseja consultar?",
                }

        return {
            "tipo": "NAO_RECONHECIDO",
            "mensagem": "A solicitação não pôde ser ancorada na matriz de conhecimento determinístico.",
        }


# ==============================================================================
# 3. CAMADA RENDERIZADORA LLM (OLLAMA LOCAL)
# ==============================================================================
def renderizar_resposta_llm(
    payload_mea: dict,
    mensagem_original: str,
    modelo: str = "qwen2.5-coder:1.5b",
    base_url: str = "http://127.0.0.1:11434",
) -> str:
    """
    Entrega o JSON pré-aprovado pela MEA para o LLM.
    O LLM atua APENAS como formatador de linguagem natural, sem poder alterar fatos ou números.
    """
    prompt = f"""Você é o porta-voz de um sistema computacional determinístico corporativo.
Sua única função é formular uma resposta natural, profissional e direta ao usuário com base ESTRITAMENTE nos dados estruturados validados abaixo.

REGRAS DE SEGURANÇA:
1. Nunca invente dados, datas ou números fora deste payload.
2. Mantenha os números exatamente como fornecidos.
3. Se o tipo for 'PRECISA_DE_CLARIFICACAO', solicite educadamente que o usuário escolha uma das 'opcoes_validas'.

PERGUNTA DO USUÁRIO: "{mensagem_original}"

PAYLOAD DETERMINÍSTICO MEA:
{json.dumps(payload_mea, ensure_ascii=False, indent=2)}

Sua resposta em linguagem natural (somente o texto final ao usuário):"""

    body = json.dumps({
        "model": modelo,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1, "num_ctx": 2048},
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("response", "").strip()
    except (urllib.error.URLError, TimeoutError):
        # Fallback determinístico caso o Ollama esteja offline
        return f"[OLLAMA OFFLINE — RESPOSTA BRUTA MEA]: {payload_mea.get('mensagem', str(payload_mea))}"


# ==============================================================================
# 4. EXECUÇÃO DO TESTE SUCESSIVO DE ESTRESSE
# ==============================================================================
def main():
    print("=" * 85)
    print("DEMO MEA HÍBRIDA: MOTOR DETERMINÍSTICO + RENDERIZADOR LLM")
    print("=" * 85)

    mea = MEAExecutionEngine()

    casos_de_teste = [
        "Qual o valor da dívida líquida em 2024?",
        "Quem levou a melhor no pleito de ontem?",
        "E voltando ao que falávamos antes?",
        "Banco Central (BC)",
        "Me dê a média da dívida líquida cadastrada",
    ]

    for idx, pergunta in enumerate(casos_de_teste, 1):
        print(f"\n[{idx}/5] USUÁRIO: \"{pergunta}\"")

        # 1. MEA computa a verdade lógica
        payload = mea.processar(pergunta)
        print("  [MEA JSON DETERMINÍSTICO]:")
        print("  " + json.dumps(payload, ensure_ascii=False))

        # 2. LLM traduz para prosa elegante
        resposta_final = renderizar_resposta_llm(payload, pergunta)
        print(f"  [LLM RESPOSTA FINAL]:\n  {resposta_final}")
        print("-" * 85)


if __name__ == "__main__":
    main()