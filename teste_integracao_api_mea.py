# -*- coding: utf-8 -*-
"""
==============================================================================
TESTE DE INTEGRAÇÃO PRÉ-PRODUÇÃO (API FASTAPI <-> MOTOR MEA v5)
Validação de Contrato de Dados sem alterar o servidor de produção.
Com suporte a BUGS EM CASCATA via Loop de Convergência Iterativa AST.
==============================================================================
"""

import ast
import importlib
import re
import time
from pathlib import Path
from pydantic import BaseModel

from Chat_MEA import AssistenteMEASoberano, HybridEdgeAI, carregar_pydoc


class ReparadorSimbólicoASTIterativo:
    def __init__(self):
        self.mapa_correcao_metodos = {
            "hex": "hexdigest",
            "to_hex": "hexdigest",
            "sha256_hash": "hexdigest",
            "json_dump": "dumps",
            "from_iso": "fromisoformat",
        }

    def executar_sandbox(self, codigo: str) -> tuple[bool, str, Exception | None]:
        try:
            escopo = {"__name__": "__main__"}
            exec(codigo, escopo)
            return True, "Executou com sucesso!", None
        except Exception as e:
            return False, f"{e.__class__.__name__}: {e}", e

    def curar_codigo_iterativo(self, codigo_quebrado: str, max_iter: int = 4) -> tuple[str, list, bool, str]:
        """
        Loop de Convergência: Executa, diagnostica, muta e repete
        até o código rodar 100% liso ou esgotar as iterações.
        """
        codigo_atual = codigo_quebrado
        diagnosticos = []
        passou_final = False
        msg_final = ""

        for ciclo in range(1, max_iter + 1):
            passou, msg_sandbox, excecao = self.executar_sandbox(codigo_atual)
            if passou:
                passou_final = True
                msg_final = msg_sandbox
                break

            msg_final = msg_sandbox
            try:
                tree = ast.parse(codigo_atual)
            except SyntaxError as se:
                diagnosticos.append(f"Erro de sintaxe irrecuperável: {se}")
                break

            mutou = False

            # 1. CURA DE TypeError: Strings must be encoded before hashing
            if isinstance(excecao, TypeError) and ("encoded" in str(excecao) or "bytes" in str(excecao)):
                class InjetorEncode(ast.NodeTransformer):
                    def visit_Call(self, node):
                        if isinstance(node.func, ast.Attribute) and node.func.attr in ("sha256", "md5", "sha512", "sha1"):
                            novos_args = []
                            for arg in node.args:
                                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                    novos_args.append(ast.Constant(value=arg.value.encode("utf-8")))
                                elif isinstance(arg, ast.Name):
                                    call_encode = ast.Call(
                                        func=ast.Attribute(value=arg, attr="encode", ctx=ast.Load()),
                                        args=[ast.Constant(value="utf-8")],
                                        keywords=[]
                                    )
                                    novos_args.append(call_encode)
                                else:
                                    novos_args.append(arg)
                            node.args = novos_args
                        return self.generic_visit(node)

                tree = InjetorEncode().visit(tree)
                ast.fix_missing_locations(tree)
                diagnosticos.append("Passo 1: Injetou codificação binária obrigatória")
                mutou = True

            # 2. CURA DE AttributeError: método inexistente (.hex -> .hexdigest)
            elif isinstance(excecao, AttributeError):
                m = re.search(r"has no attribute '([a-zA-Z0-9_]+)'", str(excecao))
                if m:
                    metodo_errado = m.group(1)
                    metodo_certo = self.mapa_correcao_metodos.get(metodo_errado)
                    if metodo_certo:
                        class TrocadorMetodo(ast.NodeTransformer):
                            def visit_Attribute(self, node):
                                if node.attr == metodo_errado:
                                    node.attr = metodo_certo
                                return self.generic_visit(node)

                        tree = TrocadorMetodo().visit(tree)
                        ast.fix_missing_locations(tree)
                        diagnosticos.append(f"Passo 2: Substituiu '.{metodo_errado}()' por '.{metodo_certo}()'")
                        mutou = True

            # 3. CURA DE NameError: módulo ou símbolo sem importação
            elif isinstance(excecao, NameError):
                m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(excecao))
                if m:
                    simbolo = m.group(1)
                    try:
                        importlib.import_module(simbolo)
                        nodo_import = ast.Import(names=[ast.alias(name=simbolo, asname=None)])
                        tree.body.insert(0, nodo_import)
                        ast.fix_missing_locations(tree)
                        diagnosticos.append(f"Injetou 'import {simbolo}' no topo")
                        mutou = True
                    except Exception:
                        pass

            if not mutou:
                break

            codigo_atual = ast.unparse(tree)

        # Checagem final
        passou_final, msg_final, _ = self.executar_sandbox(codigo_atual)
        return codigo_atual, diagnosticos, passou_final, msg_final


class LlmFixPayload(BaseModel):
    trace: str
    cell_code: str = ""
    file_path: str = "script_teste.py"
    line_number: int = 1

class MeaCmdPayload(BaseModel):
    query: str
    session_id: str = "terminal_cli"


class ModuloIntegracaoMEA:
    def __init__(self):
        print("⏳ Inicializando Motor MEA para simulação de API...")
        self.ia = HybridEdgeAI()
        pydoc_dir = Path("meu_cofre_mea/pythonDoc")
        if pydoc_dir.exists():
            carregar_pydoc(self.ia, pydoc_dir, max_arquivos=1000)
        self.chat = AssistenteMEASoberano(self.ia)
        self.reparador = ReparadorSimbólicoASTIterativo()
        print("✅ Motor MEA pronto para responder requisições de API.\n")

    def simular_api_llm_fix(self, p: LlmFixPayload) -> dict:
        t0 = time.perf_counter()
        codigo_alvo = p.cell_code.strip()

        # ⚡ Auto-Cura Iterativa em Loop
        codigo_curado, diagnosticos, passou, msg_sandbox = self.reparador.curar_codigo_iterativo(codigo_alvo)
        ms = round((time.perf_counter() - t0) * 1000, 2)

        return {
            "status": "CURADO_VIA_MEA_AST" if passou else "FALLBACK_NECESSARIO",
            "file": Path(p.file_path).name,
            "rel_path": p.file_path,
            "line": p.line_number,
            "original_snippet": codigo_alvo,
            "fix_suggestion": f"```python\n{codigo_curado}\n```",
            "diagnosticos": diagnosticos,
            "sandbox_ok": passou,
            "sandbox_msg": msg_sandbox,
            "motor": "Zero-LLM AST Mutator Iterativo",
            "ms": ms,
        }

    def simular_api_mea(self, p: MeaCmdPayload) -> dict:
        t0 = time.perf_counter()
        res = self.chat.processar_pedido(p.query)
        ms = round((time.perf_counter() - t0) * 1000, 2)

        return {
            "query": p.query,
            "tipo": res.get("tipo", "ood"),
            "codigo": res.get("codigo", ""),
            "resposta": res.get("texto", "") if res.get("tipo") != "codigo" else "Código gerado com sucesso via MEA.",
            "origem": res.get("origem", ""),
            "score": res.get("score", 100.0),
            "o1": res.get("o1", False),
            "ms": ms,
        }


def testar_integracao():
    print("=" * 85)
    print("🚀 INICIANDO TESTE DE INTEGRAÇÃO DA API MEA (COM LOOP DE CONVERGÊNCIA)")
    print("=" * 85)

    app_simulada = ModuloIntegracaoMEA()

    # TESTE 1: BUGS EM CASCATA (String sem encode + método .hex() incorreto)
    print("\n[TESTE 1] Frontend clicando no Botão 'FIX' em código com 2 bugs encadeados...")
    print("-" * 85)

    payload_fix = LlmFixPayload(
        trace="""Traceback (most recent call last):
  File "teste.py", line 2, in <module>
    h = hashlib.sha256("minha_senha").hex()
AttributeError: '_hashlib.HASH' object has no attribute 'hex'""",
        cell_code='import hashlib\nh = hashlib.sha256("minha_senha").hex()\nprint(f"Hash: {h}")',
        file_path="src/seguranca.py",
        line_number=2
    )

    resp_fix = app_simulada.simular_api_llm_fix(payload_fix)

    print(f"📡 Resposta da API recebida em: {resp_fix['ms']} ms (Motor: {resp_fix['motor']})")
    print(f"🔍 Diagnósticos dos Ciclos: {resp_fix['diagnosticos']}")
    print(f"🧪 Sandbox Aprovado?: {resp_fix['sandbox_ok']} ({resp_fix['sandbox_msg']})")
    print("🟢 Código totalmente curado:")
    print(resp_fix["fix_suggestion"])

    assert resp_fix["sandbox_ok"] is True, "Falha: O código deveria ter curado os dois bugs!"
    print("✅ TESTE 1 APROVADO: O botão FIX curou os dois bugs em cascata em milissegundos!")

    # TESTE 2: CHAMADO DA MEA
    print("\n" + "=" * 85)
    print("[TESTE 2] Simulando chamada 'mea' para criação de código...")
    print("-" * 85)

    payload_cmd = MeaCmdPayload(
        query="crie um pipeline com csv, json e hashlib",
        session_id="web_session_99"
    )

    resp_cmd = app_simulada.simular_api_mea(payload_cmd)

    print(f"📡 Resposta da API recebida em: {resp_cmd['ms']} ms (Score: {resp_cmd['score']}%)")
    assert resp_cmd["tipo"] == "codigo", "Falha: Deveria retornar código!"
    print("✅ TESTE 2 APROVADO: Síntese de código via API funcionando!")

    # TESTE 3: PROVA DO ATALHO O(1)
    print("\n" + "=" * 85)
    print("[TESTE 3] Repetição imediata para testar o Atalho O(1)...")
    print("-" * 85)

    resp_cmd_o1 = app_simulada.simular_api_mea(payload_cmd)
    print(f"⚡ Resposta disparada em: {resp_cmd_o1['ms']} ms")
    print(f"🧠 Atalho O(1) ativado?: {resp_cmd_o1['o1']}")

    assert resp_cmd_o1["o1"] is True, "Falha: O(1) não ativado!"
    print("✅ TESTE 3 APROVADO: Resposta instantânea confirmada!")

    print("\n" + "=" * 85)
    print("🎯 TODOS OS 3 TESTES DE INTEGRAÇÃO PASSARAM COM SUCESSO ABSOLUTO!")
    print("=" * 85)


if __name__ == "__main__":
    testar_integracao()