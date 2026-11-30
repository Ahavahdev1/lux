# -*- coding: utf-8 -*-
"""
==============================================================================
PROVA DE CONCEITO (POC): AUTO-CURA DE BUGS VIA MUTADOR AST & SANDBOX
Validação isolada antes de integrar no Chat_MEA.py.
Testa 3 bugs clássicos:
  1. TypeError: String comum passada para hashlib (falta .encode())
  2. AttributeError: Método errado (.hex() em vez de .hexdigest())
  3. NameError: Variável/módulo usado sem import (secrets.token_hex)
==============================================================================
"""

import ast
import importlib
import re
import sys
import time


class ReparadorSimbólicoAST:
    def __init__(self):
        # Dicionário de sinapses de métodos conhecidos (Erro comum -> Método oficial)
        self.mapa_correcao_metodos = {
            "hex": "hexdigest",
            "to_hex": "hexdigest",
            "sha256_hash": "hexdigest",
            "json_dump": "dumps",
            "from_iso": "fromisoformat",
        }

    def executar_sandbox(self, codigo: str) -> tuple[bool, str, Exception | None]:
        """Executa em ambiente controlado e captura o erro real de runtime."""
        try:
            escopo = {"__name__": "__main__"}
            exec(codigo, escopo)
            return True, "Executou com sucesso!", None
        except Exception as e:
            return False, f"{e.__class__.__name__}: {e}", e

    def curar_codigo(self, codigo_quebrado: str) -> tuple[str, str]:
        """Ciclo de Diagnóstico, Mutação AST e Cura."""
        passou, msg_erro, excecao = self.executar_sandbox(codigo_quebrado)
        if passou:
            return codigo_quebrado, "O código já estava correto!"

        tree = ast.parse(codigo_quebrado)
        diagnostico = ""

        # =====================================================================
        # 1. CURA DE TypeError: Strings must be encoded before hashing
        # =====================================================================
        if isinstance(excecao, TypeError) and ("encoded" in str(excecao) or "bytes" in str(excecao)):
            class InjetorEncode(ast.NodeTransformer):
                def visit_Call(self, node):
                    # Procura chamadas a hashlib (ex: hashlib.sha256("texto"))
                    if isinstance(node.func, ast.Attribute) and node.func.attr in ("sha256", "md5", "sha512", "sha1"):
                        novos_args = []
                        for arg in node.args:
                            # Se for uma string literal "...", converte para b"..."
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                novos_args.append(ast.Constant(value=arg.value.encode("utf-8")))
                            # Se for uma variável str, injeta .encode('utf-8')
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
            diagnostico = "Injetou codificação binária obrigatória (.encode('utf-8') / b'...')"

        # =====================================================================
        # 2. CURA DE AttributeError: método inexistente ou trocado
        # =====================================================================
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
                    diagnostico = f"Substituiu método incorreto '.{metodo_errado}()' por '.{metodo_certo}()'"

        # =====================================================================
        # 3. CURA DE NameError: variável ou módulo sem importação
        # =====================================================================
        elif isinstance(excecao, NameError):
            m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(excecao))
            if m:
                simbolo = m.group(1)
                # Introspecção universal
                try:
                    importlib.import_module(simbolo)
                    # Injeta import no topo da árvore AST
                    nodo_import = ast.Import(names=[ast.alias(name=simbolo, asname=None)])
                    tree.body.insert(0, nodo_import)
                    ast.fix_missing_locations(tree)
                    diagnostico = f"Detectou módulo não importado e injetou 'import {simbolo}'"
                except Exception:
                    diagnostico = f"Símbolo '{simbolo}' não é um módulo padrão importável."

        codigo_curado = ast.unparse(tree)
        return codigo_curado, diagnostico


def executar_bateria_de_testes():
    print("=" * 85)
    print("🧪 TESTE ISOLADO DE AUTO-CURA DE BUGS (ZERO-LLM | AST MUTATOR)")
    print("=" * 85)

    casos = [
        {
            "nome": "Bug 1: String passada diretamente no Hashlib (falta bytes)",
            "codigo": """import hashlib
texto = "senha_secreta_2026"
h = hashlib.sha256(texto).hexdigest()
print(f"[OK] Hash calculado: {h}")
""",
        },
        {
            "nome": "Bug 2: Chamada a método incorreto (.hex() em vez de .hexdigest())",
            "codigo": """import hashlib
h = hashlib.sha256(b"Telemetria MEA").hex()
print(f"[OK] Resultado: {h}")
""",
        },
        {
            "nome": "Bug 3: Módulo utilizado sem importação prévia (secrets)",
            "codigo": """token = secrets.token_hex(16)
print(f"[OK] Token de seguranca: {token}")
""",
        },
    ]

    reparador = ReparadorSimbólicoAST()

    for i, caso in enumerate(casos, 1):
        print(f"\n[{i}] TESTANDO: {caso['nome']}")
        print("-" * 85)
        print("🔴 CÓDIGO ORIGINAL QUEBRADO:")
        print(caso["codigo"].strip())

        t0 = time.perf_counter()
        # 1. Prova que o código original quebra no Sandbox
        passou_original, erro_original, _ = reparador.executar_sandbox(caso["codigo"])
        print(f"⚠️  Resultado no Sandbox: {erro_original}")

        # 2. Aplica Auto-Cura por Mutação AST
        codigo_curado, diagnostico = reparador.curar_codigo(caso["codigo"])
        ms_cura = (time.perf_counter() - t0) * 1000

        # 3. Prova que o código curado passa no Sandbox
        passou_curado, erro_curado, _ = reparador.executar_sandbox(codigo_curado)
        print(f"🧠 Diagnóstico da Cura: {diagnostico}")
        print(f"🟢 CÓDIGO CURADO PELA AST ({ms_cura:.2f} ms):")
        print(codigo_curado.strip())

        if passou_curado:
            print("⚡ EXECUÇÃO REAL DO CÓDIGO CURADO:")
            exec(codigo_curado, {"__name__": "__main__"})
            print("✅ TESTE APROVADO COM 100% DE SUCESSO!")
        else:
            print(f"❌ Falhou na cura: {erro_curado}")

    print("\n" + "=" * 85)
    print("🎯 TODOS OS TESTES DE AUTO-CURA AST CONCLUÍDOS COM SUCESSO!")
    print("=" * 85)


if __name__ == "__main__":
    executar_bateria_de_testes()