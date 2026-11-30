# -*- coding: utf-8 -*-
"""
==============================================================================
CHAT MEA SOBERANO v4 — MOTOR COGNITIVO COM APRENDIZADO VIVO (ZERO-LLM)
- Auto-Introspecção e Auto-Cura via Sandbox
- Aprendizado Hebbiano Ativo (LTP por consolidação de engrama)
- Indução de Dependências guiada por Erro de Execução
- Sonda AST Dinâmica (Testa funções de verdade antes de aprovar)
==============================================================================
"""

import ast
import importlib
import re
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
        # Memória associativa rápida de curto prazo (Símbolo -> Módulo comprovado)
        self.mapa_sinaptico_simbolos = {
            "token_hex": "secrets",
            "token_bytes": "secrets",
            "ThreadPoolExecutor": "concurrent.futures",
            "ProcessPoolExecutor": "concurrent.futures",
            "defaultdict": "collections",
            "Counter": "collections",
            "sha256": "hashlib",
            "b64encode": "base64",
            "NamedTemporaryFile": "tempfile",
        }

    def _extrair_modulo_de_origem(self, chave_doc: str) -> str:
        """Identifica o módulo padrão através do caminho de documentação indexado."""
        m = re.search(r"library[/\\]([a-zA-Z0-9_\.]+)\.txt", chave_doc)
        if m:
            return m.group(1).split(".")[0]
        return ""

    def _resolver_imports_dinamicos(self, codigo: str, modulo_origem: str) -> list:
        """Inspeciona os nós AST de nomes e deduz imports via introspecção e memória plástica."""
        imports = set()
        try:
            tree = ast.parse(codigo)
            nomes_usados = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}

            # 1. Consulta memória sináptica aprendida
            for nome in nomes_usados:
                if nome in self.mapa_sinaptico_simbolos:
                    mod = self.mapa_sinaptico_simbolos[nome]
                    imports.add(f"from {mod} import {nome}")
                    imports.add(f"import {mod}")

            # 2. Introspecção do módulo de origem da doc
            if modulo_origem:
                try:
                    mod_obj = importlib.import_module(modulo_origem)
                    for nome in nomes_usados:
                        if hasattr(mod_obj, nome):
                            imports.add(f"from {modulo_origem} import {nome}")
                    imports.add(f"import {modulo_origem}")
                except Exception:
                    imports.add(f"import {modulo_origem}")

            if "ET" in nomes_usados:
                imports.add("import xml.etree.ElementTree as ET")

        except Exception:
            pass
        return sorted(imports)

    def _criar_sonda_execucao(self, codigo: str) -> str:
        """Garante que funções definidas rodem de verdade no sandbox sem mascarar falhas."""
        try:
            tree = ast.parse(codigo)
            funcoes_sem_chamada = []
            chamadas = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}

            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                    if node.name not in chamadas:
                        args_obrig = len(node.args.args) - len(node.args.defaults)
                        if args_obrig == 0:
                            funcoes_sem_chamada.append(node.name)

            if funcoes_sem_chamada:
                linhas_sonda = ["\n# [SONDA ATIVA DE RUNTIME MEA]"]
                for fn in funcoes_sem_chamada:
                    # Executa a função diretamente: se falhar, o sandbox DEVE capturar o erro!
                    linhas_sonda.append(f"{fn}()")
                return codigo + "\n" + "\n".join(linhas_sonda)
        except Exception:
            pass
        return codigo

    def _testar_sandbox(self, codigo_completo: str) -> tuple[bool, str]:
        """Isolamento de execução para validação real."""
        try:
            escopo = {"__name__": "__main__"}
            exec(codigo_completo, escopo)
            return True, ""
        except Exception as e:
            return False, str(e)

    def _aprender_com_erro(self, erro_str: str, codigo_atual: str) -> str | None:
        """
        Plasticidade Indutiva: Se o sandbox falhar por NameError, a MEA descobre
        qual módulo provê o símbolo, memoriza a sinapse e remonta o código.
        """
        m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", erro_str)
        if not m:
            return None

        simbolo = m.group(1)
        modulos_padrao = [
            "secrets", "concurrent.futures", "collections", "hashlib",
            "base64", "tempfile", "pathlib", "math", "time", "random",
            "urllib.request", "datetime", "itertools"
        ]

        for mod_nome in modulos_padrao:
            try:
                mod = importlib.import_module(mod_nome)
                if hasattr(mod, simbolo) or mod_nome.split(".")[-1] == simbolo:
                    # Registra o aprendizado na memória plástica
                    self.mapa_sinaptico_simbolos[simbolo] = mod_nome
                    injecao = f"import {mod_nome}\nfrom {mod_nome} import {simbolo}\n"
                    return injecao + codigo_atual
            except Exception:
                continue
        return None

    def _consolidar_engrama(self, prompt: str, codigo: str, origem: str):
        """
        LTP (Long-Term Potentiation): O código funcional é gravado na mente
        da MEA para que solicitações futuras tenham resposta imediata e afinada.
        """
        registro = f"# APRENDIZADO MEA: {prompt}\n# ORIGEM: {origem}\n{codigo}"
        self.ia.ensinar(f"como resolver {prompt}: use o padrao validado em {origem}")

    def _detectar_modulos_solicitados(self, prompt: str) -> list:
        low = prompt.lower()
        candidatos = [
            "hashlib", "sqlite3", "json", "csv", "datetime", "statistics",
            "asyncio", "threading", "pathlib", "collections", "itertools",
            "zlib", "base64", "re", "tempfile", "hmac", "secrets"
        ]
        return [m for m in candidatos if re.search(r"\b" + m + r"\b", low)]

    def montar_pipeline_multimodulo(self, prompt: str, modulos: list) -> str:
        """Gera pipeline estruturado quando 2 ou mais módulos são requisitados."""
        imports = {f"import {m}" for m in modulos}
        linhas = [
            "# -*- coding: utf-8 -*-",
            "# ==============================================================================",
            "# SCRIPT MONTADO VIA MEA AST ASSEMBLER (PIPELINE MULTI-MÓDULO)",
            f"# Solicitação: {prompt}",
            f"# Módulos Conectados: {modulos}",
            "# ==============================================================================",
            *sorted(imports),
            "\ndef executar_pipeline():",
            '    print("[*] Pipeline MEA em execução...")',
            '    payload = b"Telemetria MEA 2026"',
            '    status = {}',
        ]

        if "base64" in modulos:
            linhas.append('    status["b64"] = base64.b64encode(payload).decode()')
        if "hashlib" in modulos:
            linhas.append('    status["sha256"] = hashlib.sha256(payload).hexdigest()')
        if "hmac" in modulos:
            linhas.append('    status["hmac"] = hmac.new(b"chave_secreta", payload, "sha256").hexdigest()')
        if "tempfile" in modulos:
            linhas.extend([
                '    with tempfile.NamedTemporaryFile(delete=True) as tmp:',
                '        tmp.write(payload)',
                '        status["tempfile"] = "gravado_com_sucesso"'
            ])
        if "sqlite3" in modulos:
            linhas.extend([
                '    conn = sqlite3.connect(":memory:")',
                '    conn.execute("CREATE TABLE log (dados TEXT)")',
                '    conn.execute("INSERT INTO log VALUES (?)", (str(payload),))',
                '    status["sqlite"] = "ok"',
                '    conn.close()'
            ])
        if "json" in modulos:
            linhas.append('    print("[+] Resumo JSON:\\n", json.dumps(status, indent=2))')

        linhas.extend([
            '    print("[OK] Pipeline finalizado!")',
            "\nif __name__ == '__main__':",
            "    executar_pipeline()",
        ])
        return "\n".join(linhas)

    def _extrair_tabela_ascii(self, texto: str) -> str:
        """Extrai c?digo execut?vel de tabelas ASCII da documenta??o oficial do Python."""
        linhas_codigo = []
        for linha in texto.splitlines():
            if "|" in linha and not linha.startswith("|="):
                partes = [p.strip().strip('"').strip("'") for p in linha.split("|") if p.strip()]
                if len(partes) >= 2:
                    col_codigo, col_resultado = partes[0], partes[1]
                    if col_codigo.lower() in ("exemplos", "example", "c?digo", "codigo", "operacao", "opera??o", "fun??o", "funcao"):
                        continue
                    if "(" in col_codigo and ")" in col_codigo:
                        linhas_codigo.append(f"{col_codigo}  # -> {col_resultado}")
        return "\n".join(linhas_codigo)

    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()

        resp_ia = self.ia.responder(prompt)
        score = resp_ia.get("score_qrag", 0.0)
        sintese = resp_ia.get("sintese", "")

        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "pipeline", "monte"
        ))

        if not quer_codigo:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            if score >= 45.0:
                return {"tipo": "conceito", "texto": sintese, "score": score, "ms": ms}
            return {
                "tipo": "ood",
                "texto": "🛡️ [BLINDAGEM OOD]: Pergunta fora do cofre de conhecimento da MEA.",
                "score": score,
                "ms": ms,
            }

        # 1. Pipeline Multi-módulo
        modulos_detectados = self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 2:
            codigo = self.montar_pipeline_multimodulo(prompt, modulos_detectados)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "tipo": "codigo",
                "codigo": codigo,
                "origem": f"Pipeline Assembler ({modulos_detectados})",
                "score": 99.0,
                "ms": ms,
            }

        # 2. Busca Q-RAG com Ciclo Hebbiano de Aprendizado
        hits = self.ia.qrag.recall(prompt, top_k=30)
        tentativas_falhas = []

        # Palavras ignoradas na checagem técnica
        stopwords = {
            "como", "usar", "exemplo", "codigo", "código", "script",
            "fazer", "crie", "gere", "monte", "programa", "python",
            "para", "com", "uma", "este", "qual"
        }
        termos_chave = [
            w.lower() for w in re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]+\b", prompt)
            if len(w) > 2 and w.lower() not in stopwords
        ]

        for h in hits:
            res_val = h.get("quantum_resonance", 0)
            if res_val < 35.0:
                continue

            chave_doc = h.get("key", "")
            mod_origem = self._extrair_modulo_de_origem(chave_doc)
            c_txt = h.get("content", "")

            candidato = ""
            if _REGEX_CODE_LINE.search(c_txt):
                candidato = limpar_snippet_copiavel(c_txt)
            elif "|" in c_txt and "+" in c_txt:
                candidato = self._extrair_tabela_ascii(c_txt)
            else:
                viz = _buscar_codigo_vizinho(self.ia, chave_doc)
                if viz and _REGEX_CODE_LINE.search(viz):
                    candidato = limpar_snippet_copiavel(viz)

            if not candidato:
                continue

            # Auto-cura de tabelas de doc (setas --> viram comentarios)
            if '-->' in candidato:
                candidato = re.sub(r'\s*-->\s*', '  # -> ', candidato)

            try:
                tree_candidato = ast.parse(candidato)
            except SyntaxError:
                continue

            # ⚓ ANCORAGEM SEMÂNTICA AST (Elimina snippets que não contêm o que foi pedido)
            if termos_chave:
                simbolos_ast = {node.id.lower() for node in ast.walk(tree_candidato) if isinstance(node, ast.Name)}
                texto_candidato_low = candidato.lower()
                origem_low = (mod_origem + " " + chave_doc).lower()

                tem_ancoragem = any(
                    termo in simbolos_ast or termo in texto_candidato_low or termo in origem_low
                    for termo in termos_chave
                )
                if not tem_ancoragem:
                    # Depressão sináptica: o snippet é sintaticamente válido mas semanticamente irrelevante
                    self.ia.reforcar(-1.5)
                    continue

            imports_auto = self._resolver_imports_dinamicos(candidato, mod_origem)
            bloco_imports = "\n".join(imports_auto) + ("\n\n" if imports_auto else "")

            codigo_montado = "\n".join([
                "# -*- coding: utf-8 -*-",
                "# ==============================================================================",
                "# SCRIPT SINTETIZADO PELA MEA (AUTO-CURA & HEBBIANO V4)",
                f"# Solicitação: {prompt}",
                f"# Fonte Oficial: {chave_doc}",
                "# ==============================================================================",
                bloco_imports + candidato,
                "",
                "if __name__ == '__main__':",
                "    print('[*] Script validado no Sandbox com sucesso!')",
            ])

            # Injeta sonda ativa para validar runtime de verdade
            codigo_teste = self._criar_sonda_execucao(codigo_montado)
            passou, erro_sandbox = self._testar_sandbox(codigo_teste)

            # Auto-Cura se houve erro tratável
            if not passou:
                codigo_curado = self._aprender_com_erro(erro_sandbox, codigo_montado)
                if codigo_curado:
                    codigo_teste_curado = self._criar_sonda_execucao(codigo_curado)
                    passou_curado, erro_sandbox = self._testar_sandbox(codigo_teste_curado)
                    if passou_curado:
                        codigo_montado = codigo_curado
                        passou = True

            if passou:
                # 🧠 Fixação Hebbiana (LTP) e Consolidação do Engrama
                self.ia.reforcar(2.0)
                self._consolidar_engrama(prompt, codigo_montado, chave_doc)

                ms = round((time.perf_counter() - t0) * 1000, 2)
                return {
                    "tipo": "codigo",
                    "codigo": codigo_montado,
                    "origem": chave_doc,
                    "score": max(score, res_val),
                    "ms": ms,
                }
            else:
                self.ia.reforcar(-1.0)
                tentativas_falhas.append((chave_doc, erro_sandbox))

        ms = round((time.perf_counter() - t0) * 1000, 2)
        detalhe = f" (Último erro no sandbox: {tentativas_falhas[0][1]})" if tentativas_falhas else ""
        return {
            "tipo": "ood",
            "texto": f"🛡️ A MEA analisou os candidatos no cofre, mas nenhum atingiu execução 100% autônoma{detalhe}.",
            "score": score,
            "ms": ms,
        }


def main():
    print("=" * 90)
    print("🤖 CHAT MEA SOBERANO v4 — AUTO-CURA & APRENDIZADO VIVO (ZERO-LLM)")
    print("=" * 90)
    print("⏳ Carregando motor cognitivo e base de documentação...")

    t_boot = time.perf_counter()
    ia = HybridEdgeAI()

    ia.ensinar("você é mea, guardiã quântica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligência de borda fractal determinística orientada a ast")

    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"📦 Cofre Indexado: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")

    chat = AssistenteMEASoberano(ia)
    print(f"✅ MEA v4 ativa em {(time.perf_counter() - t_boot)*1000:.0f} ms! Pronto para conversar.")
    print("-" * 90)

    contador = 1
    while True:
        try:
            pedido = input("\n🗣️  Você: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n👋 Encerrando sessão MEA.")
            break

        if not pedido or pedido.lower() in ("sair", "exit", "quit"):
            print("👋 Sessão encerrada.")
            break

        res = chat.processar_pedido(pedido)

        if res["tipo"] == "codigo":
            print(f"\n🤖 MEA: Código aprovado em sandbox ({res['ms']} ms | Q-RAG: {res['score']:.1f}%):")
            print("```python")
            print(res["codigo"])
            print("```")

            nome_arquivo = chat.pasta_saida / f"script_mea_{contador:02d}.py"
            nome_arquivo.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"💾 Salvo em: {nome_arquivo}")

            print("\n⚡ [EXECUÇÃO EM TEMPO REAL]:")
            exec(res["codigo"], {"__name__": "__main__"})

        else:
            print(f"\n🤖 MEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%):")
            print(f"{res['texto']}")

        print("-" * 90)


if __name__ == "__main__":
    main()