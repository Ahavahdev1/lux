# -*- coding: utf-8 -*-
"""
==============================================================================
TESTE ISOLADO DO CIRURGIÃO MEA v2 (PRÉ-AST + PÓS-AST + ARQUIVOS GRANDES)
Cobre 10 tipos reais de bugs:
  1. SyntaxError: faltando ':' em def/if/for
  2. SyntaxError: parêntese '(' não fechado
  3. SyntaxError: '=' em vez de '==' dentro de if
  4. SyntaxError: texto/lixo solto no meio do código
  5. IndentationError: bloco sem indentação após if/def
  6. NameError: erro de digitação (typo) em nome de variável
  7. AttributeError: erro de digitação em método (ex: .apend / .uper / .hex)
  8. TypeError: concatenação de str + int
  9. TypeError + AttributeError em cascata (hashlib)
 10. Precisão em Arquivo Grande (> 300 linhas) apontando a linha exata
==============================================================================
"""

import ast
import difflib
import importlib
import re
import sys
import time
import traceback


class CirurgiaoMEAv2:
    def __init__(self):
        self.mapa_metodos_semanticos = {
            "hex": "hexdigest",
            "to_hex": "hexdigest",
            "from_iso": "fromisoformat",
        }
        self.blacklist_mods = {"this", "antigravity", "idlelib", "turtle", "tkinter"}

    def executar_sandbox(self, codigo: str) -> tuple[bool, str, Exception | None, int | None, dict]:
        """Executa e retorna (passou, msg, excecao, linha_exata, escopo_final)."""
        escopo = {"__name__": "__main__"}
        try:
            compilado = compile(codigo, "<mea_sandbox>", "exec")
            exec(compilado, escopo)
            return True, "Aprovado no Sandbox MEA!", None, None, escopo
        except (SyntaxError, IndentationError) as se:
            return False, f"{se.__class__.__name__}: {se.msg} (linha {se.lineno})", se, se.lineno, escopo
        except Exception as e:
            tb = traceback.extract_tb(e.__traceback__)
            linha_err = None
            for frame in reversed(tb):
                if frame.filename == "<mea_sandbox>":
                    linha_err = frame.lineno
                    break
            return False, f"{e.__class__.__name__}: {e} (linha {linha_err})", e, linha_err, escopo

    # =========================================================================
    # MUNDO 1: PRÉ-CIRURGIÃO SINTÁTICO (ANTES DA AST)
    # =========================================================================
    def _curar_sintaxe(self, codigo: str, se: SyntaxError) -> tuple[str, str | None]:
        linhas = codigo.splitlines()
        ln_idx = (se.lineno or 1) - 1
        if ln_idx < 0 or ln_idx >= len(linhas):
            return codigo, None

        linha_orig = linhas[ln_idx]
        msg = (se.msg or "").lower()

        # 1. Falta ':' no final de bloco (def, if, elif, else, for, while, try, except, class)
        if "expected ':'" in msg or (
            re.match(r"^\s*(def|class|if|elif|else|for|while|try|except|finally|with)\b", linha_orig)
            and not linha_orig.split("#")[0].rstrip().endswith(":")
        ):
            parte_cod = linha_orig.split("#")[0].rstrip()
            coment = (" #" + linha_orig.split("#", 1)[1]) if "#" in linha_orig else ""
            linhas[ln_idx] = parte_cod + ":" + coment
            return "\n".join(linhas), f"Linha {se.lineno}: Adicionou ':' ausente no cabeçalho do bloco"

        # 2. '=' em vez de '==' dentro de condicional
        if "maybe you meant '=='" in msg or (
            re.match(r"^\s*(?:if|elif|while)\b", linha_orig) and re.search(r"[^=!<>]=[^=]", linha_orig)
        ):
            nova = re.sub(r"([^=!<>])=([^=])", r"\1==\2", linha_orig, count=1)
            if nova != linha_orig:
                linhas[ln_idx] = nova
                return "\n".join(linhas), f"Linha {se.lineno}: Corrigiu atribuição '=' para comparação '=='"

        # 3. Parêntese / colchete / chave não fechado
        if "was never closed" in msg or "unmatched" in msg or "eof" in msg:
            pares = {"(": ")", "[": "]", "{": "}"}
            abertos = []
            # Verifica da linha apontada para frente (ou linha anterior se EOF)
            alvo_idx = ln_idx
            texto_alvo = linhas[alvo_idx].split("#")[0]
            for ch in texto_alvo:
                if ch in pares:
                    abertos.append(pares[ch])
                elif ch in pares.values() and abertos and abertos[-1] == ch:
                    abertos.pop()
            if abertos:
                linhas[alvo_idx] = linhas[alvo_idx].rstrip() + "".join(reversed(abertos))
                return "\n".join(linhas), f"Linha {alvo_idx+1}: Fechou delimitador(es) '{''.join(reversed(abertos))}'"

        # 4. IndentationError (bloco não indentado ou indentação errada)
        if isinstance(se, IndentationError) or "indent" in msg:
            # Procura linha anterior não vazia
            prev_idx = ln_idx - 1
            while prev_idx >= 0 and not linhas[prev_idx].strip():
                prev_idx -= 1
            if prev_idx >= 0:
                prev_line = linhas[prev_idx]
                prev_indent = len(prev_line) - len(prev_line.lstrip(" "))
                if "expected an indented block" in msg or prev_line.split("#")[0].rstrip().endswith(":"):
                    nova_indent = " " * (prev_indent + 4)
                else:
                    nova_indent = " " * prev_indent
                linhas[ln_idx] = nova_indent + linhas[ln_idx].lstrip(" \t")
                return "\n".join(linhas), f"Linha {se.lineno}: Corrigiu indentação para {len(nova_indent)} espaços"

        # 5. Linha de texto solto / corrompida (como mensagens de erro coladas no código)
        stripped = linha_orig.strip()
        if stripped and not re.search(r"[=(){}\[\]:]", stripped) and len(stripped.split()) >= 3:
            if not re.match(r"^(import|from|return|raise|pass|break|continue|assert|del|yield|global)\b", stripped):
                indent = linha_orig[: len(linha_orig) - len(linha_orig.lstrip())]
                linhas[ln_idx] = f"{indent}# [MEA-Cura: linha nao-Python comentada] {stripped}"
                return "\n".join(linhas), f"Linha {se.lineno}: Isolou texto inválido que quebrava a sintaxe"

        return codigo, None

    # =========================================================================
    # MUNDO 2: CIRURGIÃO AST & INTROSPECÇÃO (PÓS-AST)
    # =========================================================================
    def _curar_runtime_ast(self, codigo: str, exc: Exception, ln_err: int | None, escopo: dict) -> tuple[str, str | None]:
        tree = ast.parse(codigo)

        # 1. NameError: Módulo órfão, símbolo da stdlib ou TYPO de variável local
        if isinstance(exc, NameError):
            m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(exc))
            if m:
                simb = m.group(1)

                # 1A. Tenta achar typo nas variáveis/funções já definidas no código!
                definidos = set()
                for n in ast.walk(tree):
                    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                        definidos.add(n.id)
                    elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        definidos.add(n.name)
                    elif isinstance(n, ast.arg):
                        definidos.add(n.arg)
                    elif isinstance(n, ast.alias):
                        definidos.add(n.asname or n.name.split(".")[0])

                parecidos = difflib.get_close_matches(simb, list(definidos), n=1, cutoff=0.72)
                if parecidos:
                    certo = parecidos[0]
                    class TrocaTypoVar(ast.NodeTransformer):
                        def visit_Name(self, node):
                            if node.id == simb and isinstance(node.ctx, ast.Load):
                                if ln_err is None or getattr(node, "lineno", None) == ln_err:
                                    node.id = certo
                            return node
                    tree = TrocaTypoVar().visit(tree)
                    ast.fix_missing_locations(tree)
                    return ast.unparse(tree), f"Linha {ln_err}: Corrigiu typo de variável '{simb}' -> '{certo}'"

                # 1B. Tenta módulo importável direto ou função da stdlib
                if simb not in self.blacklist_mods:
                    try:
                        importlib.import_module(simb)
                        tree.body.insert(0, ast.Import(names=[ast.alias(name=simb, asname=None)]))
                        ast.fix_missing_locations(tree)
                        return ast.unparse(tree), f"Injetou 'import {simb}' ausente"
                    except Exception:
                        std_mods = [md for md in getattr(sys, "stdlib_module_names", []) if not md.startswith("_") and md not in self.blacklist_mods]
                        for mn in std_mods:
                            try:
                                mod = importlib.import_module(mn)
                                if hasattr(mod, simb):
                                    tree.body.insert(0, ast.ImportFrom(module=mn, names=[ast.alias(name=simb, asname=None)], level=0))
                                    ast.fix_missing_locations(tree)
                                    return ast.unparse(tree), f"Injetou 'from {mn} import {simb}'"
                            except Exception:
                                continue

        # 2. AttributeError: Método errado ou TYPO em método via dir() real!
        if isinstance(exc, AttributeError):
            m_attr = re.search(r"has no attribute '([a-zA-Z0-9_]+)'", str(exc))
            m_tipo = re.search(r"'([a-zA-Z0-9_]+)' object has no attribute", str(exc))
            m_mod = re.search(r"module '([a-zA-Z0-9_\.]+)' has no attribute", str(exc))
            if m_attr:
                err_attr = m_attr.group(1)
                certo_attr = self.mapa_metodos_semanticos.get(err_attr)

                # Se não está no mapa semântico, usa difflib direto no tipo real do Python!
                if not certo_attr:
                    candidatos_dir = []
                    if m_tipo:
                        t_nome = m_tipo.group(1)
                        builtins_map = {"list": list, "dict": dict, "str": str, "set": set, "tuple": tuple, "int": int}
                        if t_nome in builtins_map:
                            candidatos_dir = [a for a in dir(builtins_map[t_nome]) if not a.startswith("_")]
                    elif m_mod:
                        try:
                            mod_obj = importlib.import_module(m_mod.group(1))
                            candidatos_dir = [a for a in dir(mod_obj) if not a.startswith("_")]
                        except Exception:
                            pass

                    # Fallback: procura em objetos vivos no escopo
                    if not candidatos_dir:
                        for v in escopo.values():
                            if not callable(v):
                                candidatos_dir.extend([a for a in dir(v) if not a.startswith("_")])

                    matches = difflib.get_close_matches(err_attr, list(set(candidatos_dir)), n=1, cutoff=0.65)
                    if matches:
                        certo_attr = matches[0]

                if certo_attr:
                    class TrocaAtributo(ast.NodeTransformer):
                        def visit_Attribute(self, node):
                            if node.attr == err_attr:
                                if ln_err is None or getattr(node, "lineno", None) == ln_err:
                                    node.attr = certo_attr
                            return self.generic_visit(node)
                    tree = TrocaAtributo().visit(tree)
                    ast.fix_missing_locations(tree)
                    return ast.unparse(tree), f"Linha {ln_err}: Corrigiu método '.{err_attr}' -> '.{certo_attr}'"

        # 3. TypeError: hashlib str->bytes ou concatenação str + int
        if isinstance(exc, TypeError):
            msg_e = str(exc)
            if "encoded" in msg_e or "bytes" in msg_e:
                class InjetorEncode(ast.NodeTransformer):
                    def visit_Call(self, node):
                        if isinstance(node.func, ast.Attribute) and node.func.attr in ("sha256", "md5", "sha512", "sha1"):
                            novos = []
                            for arg in node.args:
                                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                    novos.append(ast.Constant(value=arg.value.encode("utf-8")))
                                elif isinstance(arg, ast.Name):
                                    novos.append(ast.Call(func=ast.Attribute(value=arg, attr="encode", ctx=ast.Load()), args=[ast.Constant(value="utf-8")], keywords=[]))
                                else:
                                    novos.append(arg)
                            node.args = novos
                        return self.generic_visit(node)
                tree = InjetorEncode().visit(tree)
                ast.fix_missing_locations(tree)
                return ast.unparse(tree), f"Linha {ln_err}: Converteu string para bytes (.encode)"

            if "can only concatenate str" in msg_e:
                class CoercaoStr(ast.NodeTransformer):
                    def visit_BinOp(self, node):
                        if isinstance(node.op, ast.Add) and (ln_err is None or getattr(node, "lineno", None) == ln_err):
                            # Envolve qualquer operando constante numérico ou variável não-str em str()
                            def _wrap_if_needed(side):
                                if isinstance(side, ast.Constant) and not isinstance(side.value, str):
                                    return ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[side], keywords=[])
                                if isinstance(side, ast.Name) and side.id in escopo and not isinstance(escopo[side.id], str):
                                    return ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[side], keywords=[])
                                return side
                            node.left = _wrap_if_needed(node.left)
                            node.right = _wrap_if_needed(node.right)
                        return self.generic_visit(node)
                tree = CoercaoStr().visit(tree)
                ast.fix_missing_locations(tree)
                return ast.unparse(tree), f"Linha {ln_err}: Aplicou conversão segura str(...) na concatenação"

        return codigo, None

    # =========================================================================
    # ORQUESTRADOR ITERATIVO UNIFICADO
    # =========================================================================
    def curar(self, codigo: str, max_iter: int = 6) -> tuple[str, list, bool, str]:
        atual = codigo
        diags = []

        for _ in range(max_iter):
            passou, msg, exc, ln_err, escopo = self.executar_sandbox(atual)
            if passou:
                return atual, diags, True, msg

            if isinstance(exc, (SyntaxError, IndentationError)):
                novo, d = self._curar_sintaxe(atual, exc)
            else:
                novo, d = self._curar_runtime_ast(atual, exc, ln_err, escopo)

            if not d or novo == atual:
                break
            diags.append(d)
            atual = novo

        passou_f, msg_f, _, _, _ = self.executar_sandbox(atual)
        return atual, diags, passou_f, msg_f


def rodar_bateria_avancada():
    print("=" * 90)
    print("🧪 BATERIA AVANÇADA DO CIRURGIÃO MEA v2 (10 TIPOS DE BUGS + ARQUIVO GRANDE)")
    print("=" * 90)

    cirurgiao = CirurgiaoMEAv2()

    # Constrói um script grande simulado (> 300 linhas) com erro na linha 305!
    linhas_grandes = [f"v_{i} = {i}" for i in range(1, 302)]
    linhas_grandes.append("def processar_lote(valor)")  # <- Faltando ':' na linha 302!
    linhas_grandes.append("    return valor * 2")
    linhas_grandes.append("res_grande = processar_lote(21)")
    script_grande = "\n".join(linhas_grandes)

    casos = [
        ("1. SyntaxError: Faltando ':' no def", "def saudar(nome)\n    return f'Ola {nome}'\nprint(saudar('MEA'))"),
        ("2. SyntaxError: Parêntese '(' não fechado", "dados = sum([10, 20, 30]\nprint('Soma:', dados)"),
        ("3. SyntaxError: '=' em vez de '==' no if", "x = 10\nif x = 10:\n    print('Dez!')"),
        ("4. SyntaxError: Linha de texto/lixo solta no código", "a = 5\nNao foi possivel gerar a sugestao.\nprint('A:', a)"),
        ("5. IndentationError: Bloco sem indentação", "ativo = True\nif ativo:\nprint('Indentacao curada!')"),
        ("6. NameError: Typo em nome de variável local", "resultado_final = 42\nprint('Valor:', resutlado_final)"),
        ("7. AttributeError: Typo em método nativo (list.apend)", "itens = [1, 2]\nitens.apend(3)\nprint(itens)"),
        ("8. TypeError: Concatenação str + int", "versao = 5\nprint('MEA v' + versao)"),
        ("9. Cascata (Hashlib str->bytes + .hex())", "import hashlib\nprint(hashlib.sha256('mea_soberana').hex())"),
        ("10. Arquivo Grande (> 300 linhas) c/ erro exato na linha 302", script_grande),
    ]

    aprovados = 0
    t_total0 = time.perf_counter()

    for nome, cod in casos:
        t0 = time.perf_counter()
        curado, diags, passou, msg = cirurgiao.curar(cod)
        ms = (time.perf_counter() - t0) * 1000
        status = "✅ CURADO" if passou else "❌ FALHOU"
        if passou:
            aprovados += 1
        print(f"{status} | {ms:>5.2f} ms | {nome}")
        for d in diags:
            print(f"          ↳ {d}")
        if not passou:
            print(f"          ↳ Erro final: {msg}")

    ms_total = (time.perf_counter() - t_total0) * 1000
    print("\n" + "=" * 90)
    print(f"📊 PLACAR: {aprovados}/{len(casos)} BUGS CURADOS ({aprovados/len(casos)*100:.0f}%) em {ms_total:.2f} ms totais!")
    print("=" * 90)


if __name__ == "__main__":
    rodar_bateria_avancada()