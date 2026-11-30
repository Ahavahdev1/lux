# -*- coding: utf-8 -*-
import ast
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


class AssistenteMEASoberano:
    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)

    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()

        # 1. Avaliação pelo Córtex MEA (Matemática + Identidade + Conceitos)
        resp_ia = self.ia.responder(prompt)
        score = resp_ia.get("score_qrag", 0.0)
        sintese = resp_ia.get("sintese", "")

        # Palavras indicativas de intenção de código
        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "funcao", "função"
        ))

        # 2. SE FOR MATEMÁTICA OU CONCEITO CONHECIDO (Identidade / Doc)
        if not quer_codigo:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            
            # Se a MEA tem certeza (Score >= 45% ou Matemática 100%)
            if score >= 45.0:
                return {
                    "tipo": "conceito",
                    "texto": sintese,
                    "score": score,
                    "ms": ms,
                }
            else:
                # 🛡️ BLINDAGEM OOD: Zero Alucinação ativada
                return {
                    "tipo": "ood",
                    "texto": "🛡️ [BLINDAGEM OOD]: Pergunta fora do domínio de conhecimento do cofre. Abstenção segura ativada (Zero Alucinação).",
                    "score": score,
                    "ms": ms,
                }

        # 3. SE FOR PEDIDO DE CÓDIGO: Busca por Ressonância Fractal na base PythonDoc
        hits = self.ia.qrag.recall(prompt, top_k=20)
        snippets_validos = []
        evidencia_usada = ""
        best_score = score

        for h in hits:
            res_val = h.get("quantum_resonance", 0)
            if res_val < 45.0:
                continue

            c_txt = h.get("content", "")
            candidato = ""

            if _REGEX_CODE_LINE.search(c_txt):
                candidato = limpar_snippet_copiavel(c_txt)
            else:
                viz = _buscar_codigo_vizinho(self.ia, h.get("key", ""))
                if viz and _REGEX_CODE_LINE.search(viz):
                    candidato = limpar_snippet_copiavel(viz)

            if candidato:
                try:
                    ast.parse(candidato)
                    snippets_validos.append(candidato)
                    evidencia_usada = h.get("key", "")
                    best_score = max(best_score, res_val)
                    break
                except SyntaxError:
                    continue

        ms = round((time.perf_counter() - t0) * 1000, 2)

        if snippets_validos:
            codigo_final = self._empacotar_script(prompt, snippets_validos[0], evidencia_usada)
            return {
                "tipo": "codigo",
                "codigo": codigo_final,
                "origem": evidencia_usada,
                "score": best_score,
                "ms": ms,
            }

        return {
            "tipo": "ood",
            "texto": "🛡️ Não encontrei snippet oficial de código com ressonância e sintaxe válida para essa solicitação.",
            "score": score,
            "ms": ms,
        }

    def _empacotar_script(self, prompt: str, trecho_oficial: str, origem: str) -> str:
        return "\n".join([
            "# -*- coding: utf-8 -*-",
            "# ==============================================================================",
            "# SCRIPT SINTETIZADO PELA MEA (ZERO-LLM | RESSONÂNCIA FRACTAL + AST)",
            f"# Solicitação: {prompt}",
            f"# Fonte Oficial: {origem}",
            "# ==============================================================================",
            "",
            trecho_oficial,
            "",
            "if __name__ == '__main__':",
            "    print('[*] Script validado pelo AST da MEA executado com sucesso!')",
        ])


def main():
    print("=" * 90)
    print("🤖 CHAT MEA SOBERANO — MENTE FRACTAL & CÓDIGO AST (ZERO-LLM)")
    print("=" * 90)
    print("⏳ Carregando motor cognitivo e base de documentação...")

    t_boot = time.perf_counter()
    ia = HybridEdgeAI()

    # 1. Ensina a identidade soberana no boot (Teoria da Mente)
    ia.ensinar("você é mea, guardiã quântica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligência de borda fractal determinística orientada a ast")

    # 2. Carrega a documentação Python
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"📦 Cofre Indexado: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")
    else:
        print("⚠️  Pasta 'pythonDoc' não encontrada. Operando em modo de memória volátil.")

    chat = AssistenteMEASoberano(ia)
    print(f"✅ MEA ativa em {(time.perf_counter() - t_boot)*1000:.0f} ms! Pronto para conversar.")
    print("-" * 90)

    contador = 1
    while True:
        try:
            pedido = input("\n🗣️  Você: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n👋 Encerrando sessão MEA.")
            break

        if not pedido:
            continue
        if pedido.lower() in ("sair", "exit", "quit"):
            print("👋 Sessão encerrada.")
            break

        res = chat.processar_pedido(pedido)

        if res["tipo"] == "codigo":
            print(f"\n🤖 MEA: Encontrei na documentação e validei via AST ({res['ms']} ms | Q-RAG: {res['score']:.1f}%):")
            print("```python")
            print(res["codigo"])
            print("```")

            nome_arquivo = chat.pasta_saida / f"script_mea_{contador:02d}.py"
            nome_arquivo.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"💾 Salvo em: {nome_arquivo}")

            print("\n⚡ [EXECUÇÃO DE TESTE]:")
            try:
                exec(res["codigo"], {})
            except Exception as e:
                print(f"⚠️  Execução local: {e}")

        else:
            print(f"\n🤖 MEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%):")
            print(f"{res['texto']}")

        print("-" * 90)


if __name__ == "__main__":
    main()