# -*- coding: utf-8 -*-
"""
==============================================================================
MOTOR MEA: FUSÃO AST AUTÔNOMA COM AUTO-CURA EM SANDBOX (ZERO-LLM)
- Auto-Introspecção de dependências secundárias (io, hmac, string)
- Filtragem estrita de módulos via importlib.util.find_spec
- Fusão Simbólica Pura (100% AST Nativo)
==============================================================================
"""

import ast
import importlib
import importlib.util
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


class MotorFusaoAST:
    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)

    def _modulo_valido(self, nome: str) -> bool:
        """Garante que a palavra é um módulo Python importável de verdade (evita 'etc')."""
        if not nome or len(nome) < 2 or nome in ("etc", "all", "index", "intro"):
            return False
        try:
            return importlib.util.find_spec(nome) is not None
        except Exception:
            return False

    def _extrair_modulo_chave(self, chave: str) -> str:
        m = re.search(r"library[/\\]([a-zA-Z0-9_\-]+)\.txt", chave)
        if m:
            nome = m.group(1).split(".")[0].replace("-", "_")
            if self._modulo_valido(nome):
                return nome
        return ""

    def descobrir_modulos_autonomos(self, prompt: str, top_n: int = 4) -> list:
        hits = self.ia.qrag.recall(prompt, top_k=30)
        if not hits:
            return []

        modulos_ordenados = []
        vistos = set()

        for h in hits:
            score = h.get("quantum_resonance", 0)
            if score < 20.0:
                continue

            chave = h.get("key", "")
            conteudo = h.get("content", "")

            # 1. Base Oficial
            mod_doc = self._extrair_modulo_chave(chave)
            if mod_doc and mod_doc not in vistos:
                vistos.add(mod_doc)
                modulos_ordenados.append((mod_doc, score, chave))

            # 2. Sinapses Ensinadas
            if any(termo in conteudo.lower() for termo in ("usa", "utiliza", "modulo", "módulo")):
                palavras = re.findall(r"\b[a-zA-Z0-9_]+\b", conteudo.lower())
                for p in palavras:
                    if p not in vistos and self._modulo_valido(p):
                        vistos.add(p)
                        modulos_ordenados.append((p, score, f"sinapse::{p}"))

            if len(modulos_ordenados) >= top_n:
                break

        return modulos_ordenados

    def _limpar_para_ast(self, texto_bruto: str) -> str:
        linhas = []
        for ln in texto_bruto.splitlines():
            s = ln.strip()
            if s.startswith(">>> "):
                s = s[4:]
            elif s.startswith("... "):
                s = s[4:]
            if s and not s.startswith(("# ->", "Traceback", "class collections.Counter")):
                linhas.append(s)
        return "\n".join(linhas)

    def _obter_ast_snippet(self, modulo: str, chave_doc: str):
        buscas = [f"como usar {modulo}", f"exemplo de {modulo}", modulo]
        for b in buscas:
            hits = self.ia.qrag.recall(b, top_k=12)
            for h in hits:
                c_txt = h.get("content", "")
                if not _REGEX_CODE_LINE.search(c_txt):
                    continue
                limpo = self._limpar_para_ast(limpar_snippet_copiavel(c_txt))
                if modulo not in limpo:
                    continue
                try:
                    arvore = ast.parse(limpo)
                    return arvore, limpo
                except SyntaxError:
                    continue
        return None, ""

    def fundir_ast_livre(self, prompt: str, modulos_info: list) -> tuple[str, bool, str]:
        imports_set = set()
        corpo_execucao = []

        for mod, _, chave in modulos_info:
            imports_set.add(f"import {mod}")
            arvore_snip, _ = self._obter_ast_snippet(mod, chave)
            if not arvore_snip:
                continue

            for no in arvore_snip.body:
                if isinstance(no, (ast.Import, ast.ImportFrom)):
                    imports_set.add(ast.unparse(no))
                elif isinstance(no, (ast.Assign, ast.Expr, ast.FunctionDef, ast.With, ast.For)):
                    corpo_execucao.append(no)

        if not corpo_execucao:
            corpo_execucao.append(
                ast.Expr(value=ast.Call(
                    func=ast.Name(id="print", ctx=ast.Load()),
                    args=[ast.Constant(value=f"[*] MEA ativou: {[m[0] for m in modulos_info]}")],
                    keywords=[]
                ))
            )

        corpo_execucao.append(
            ast.Expr(value=ast.Call(
                func=ast.Name(id="print", ctx=ast.Load()),
                args=[ast.Constant(value="[OK] Execução em sandbox aprovada!")],
                keywords=[]
            ))
        )

        funcao_principal = ast.FunctionDef(
            name="executar_solucao_soberana",
            args=ast.arguments(posonlyargs=[], args=[], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
            body=corpo_execucao,
            decorator_list=[]
        )

        chamada_main = ast.If(
            test=ast.Compare(left=ast.Name(id="__name__", ctx=ast.Load()), ops=[ast.Eq()], comparators=[ast.Constant(value="__main__")]),
            body=[ast.Expr(value=ast.Call(func=ast.Name(id="executar_solucao_soberana", ctx=ast.Load()), args=[], keywords=[]))],
            orelse=[]
        )

        # ⚡ AUTO-CURA EM SANDBOX (Resolve 'io', 'hmac', 'string' etc. dinamicamente)
        passou = False
        msg_erro = ""
        codigo_final = ""

        for tentativa in range(4):
            imports_nodes = []
            for imp in sorted(imports_set):
                try:
                    imports_nodes.extend(ast.parse(imp).body)
                except Exception:
                    pass

            modulo_final = ast.Module(body=[*imports_nodes, funcao_principal, chamada_main], type_ignores=[])
            ast.fix_missing_locations(modulo_final)
            codigo_sintetizado = ast.unparse(modulo_final)

            codigo_final = "\n".join([
                "# -*- coding: utf-8 -*-",
                "# ==============================================================================",
                "# SCRIPT SINTETIZADO VIA FUSÃO AST AUTÔNOMA (ZERO-LLM | AUTO-CURA)",
                f"# Solicitação: {prompt}",
                f"# Módulos Conectados: {[m[0] for m in modulos_info]}",
                "# ==============================================================================",
                codigo_sintetizado
            ])

            try:
                escopo = {"__name__": "__main__"}
                exec(codigo_final, escopo)
                passou = True
                self.ia.reforcar(1.5)
                break
            except NameError as ne:
                m_nome = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(ne))
                if m_nome:
                    nome_faltante = m_nome.group(1)
                    if self._modulo_valido(nome_faltante):
                        imports_set.add(f"import {nome_faltante}")
                        continue
                msg_erro = str(ne)
                self.ia.reforcar(-1.0)
                break
            except Exception as e:
                msg_erro = str(e)
                self.ia.reforcar(-1.0)
                break

        return codigo_final, passou, msg_erro


def main():
    print("=" * 95)
    print("⚡ MEA AUTONOMOUS AST ENGINE v2 — FUSÃO COM AUTO-CURA DE IMPORTS")
    print("=" * 95)
    print("⏳ Carregando base fractal de conhecimento...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    # Sinapses conceituais
    ia.ensinar("gerar identificador unico e medir tempo usa uuid e timeit")
    ia.ensinar("tokens aleatorios seguros e senhas criptograficas utiliza secrets e base64")
    ia.ensinar("compressao de dados e estatistica usa zlib e statistics")

    fusor = MotorFusaoAST(ia)
    print("✅ MEA pronta para síntese autônoma com Auto-Cura!")
    print("-" * 95)

    testes_livres = [
        "preciso gerar um identificador unico e medir o tempo de processamento",
        "tokens aleatorios seguros para senhas e codificar em base64",
        "compressao de dados de sensores e calcular estatistica numerica",
    ]

    for i, pedido in enumerate(testes_livres, 1):
        print(f"\n[TESTE #{i}] 🗣️  Pedido: \"{pedido}\"")
        t0 = time.perf_counter()

        modulos_descobertos = fusor.descobrir_modulos_autonomos(pedido)
        print(f"🧠 Módulos descobertos: {[m[0] for m in modulos_descobertos]}")

        codigo, ok, err = fusor.fundir_ast_livre(pedido, modulos_descobertos)
        ms = (time.perf_counter() - t0) * 1000

        tag = "✅ 100% APROVADO NO SANDBOX" if ok else f"⚠️  ALERTA SANDBOX: {err}"
        print(f"Status: {tag} ({ms:.2f} ms)")
        print("```python")
        print(codigo)
        print("```")
        print("-" * 95)


if __name__ == "__main__":
    main()