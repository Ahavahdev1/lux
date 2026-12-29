# -*- coding: utf-8 -*-
"""
==============================================================================
MEA AST CODER & BUG SURGEON (MODULO CANONICO PEP 562)
- MEACodeArchitect: S?ntese AST, Tabelas ASCII, Pipelines e Mem?ria O(1)
- MEABugSurgeon: Auto-Cura Iterativa de Bugs via Muta??o AST + Sandbox
==============================================================================
"""

import ast
import datetime
import hashlib
import importlib
import json
import re
import sys
import time
from pathlib import Path

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)


class MEABugSurgeon:
    """Cirurgiao Global AST v3 (Multi-Bug em 1 Clique + Preservacao de Comentarios)."""

    def __init__(self):
        self.mapa_metodos_semanticos = {
            "hex": "hexdigest",
            "to_hex": "hexdigest",
            "sha256_hash": "hexdigest",
            "json_dump": "dumps",
            "from_iso": "fromisoformat",
        }
        self.blacklist_mods = {"this", "antigravity", "idlelib", "turtle", "tkinter"}
        import builtins
        self.builtins_set = set(dir(builtins))

    def executar_sandbox(self, codigo: str, syntax_only: bool = False) -> tuple[bool, str, Exception | None, int | None, dict]:
        escopo = {"__name__": "__main__"}
        try:
            compilado = compile(codigo, "<mea_sandbox>", "exec")
            if syntax_only:
                return True, "Sintaxe AST 100% valida (Zero-LLM)!", None, None, escopo
            exec(compilado, escopo)
            return True, "Aprovado no Sandbox MEA (Zero-LLM)!", None, None, escopo
        except (SyntaxError, IndentationError) as se:
            return False, f"{se.__class__.__name__}: {se.msg} (linha {se.lineno})", se, se.lineno, escopo
        except Exception as e:
            import traceback
            tb = traceback.extract_tb(e.__traceback__)
            ln_err = next((f.lineno for f in reversed(tb) if f.filename == "<mea_sandbox>"), None)
            return False, f"{e.__class__.__name__}: {e} (linha {ln_err})", e, ln_err, escopo

    def _curar_sintaxe(self, codigo: str, se: SyntaxError) -> tuple[str, str | None]:
        linhas = codigo.splitlines()
        ln_idx = (se.lineno or 1) - 1
        if ln_idx < 0 or ln_idx >= len(linhas):
            return codigo, None

        linha_orig = linhas[ln_idx]
        msg = (se.msg or "").lower()

        if "single '}' is not allowed" in msg:
            nova_chars, prof_chave, paren_str, em_aspas, corr = [], 0, 0, None, False
            for i, ch in enumerate(linha_orig):
                if ch in ('"', "'") and (i == 0 or linha_orig[i - 1] != "\\"):
                    em_aspas = ch if em_aspas is None else (None if em_aspas == ch else em_aspas)
                    nova_chars.append(ch)
                elif em_aspas is not None:
                    if ch == "(": paren_str += 1; nova_chars.append(ch)
                    elif ch == ")": paren_str = max(0, paren_str - 1); nova_chars.append(ch)
                    elif ch == "{": prof_chave += 1; nova_chars.append(ch)
                    elif ch == "}":
                        if prof_chave > 0:
                            prof_chave -= 1; nova_chars.append(ch)
                        elif not corr:
                            nova_chars.append(")" if paren_str > 0 else "}}")
                            if paren_str > 0: paren_str -= 1
                            corr = True
                        else:
                            nova_chars.append(ch)
                    else:
                        nova_chars.append(ch)
                else:
                    nova_chars.append(ch)
            nova = "".join(nova_chars)
            if nova != linha_orig:
                linhas[ln_idx] = nova
                return "\n".join(linhas), f"Linha {se.lineno}: Corrigiu '}}' solto em f-string"

        if "expected ':'" in msg or (
            re.match(r"^\s*(def|class|if|elif|else|for|while|try|except|finally|with)\b", linha_orig)
            and not linha_orig.split("#")[0].rstrip().endswith(":")
        ):
            parte = linha_orig.split("#")[0].rstrip()
            coment = (" #" + linha_orig.split("#", 1)[1]) if "#" in linha_orig else ""
            linhas[ln_idx] = parte + ":" + coment
            return "\n".join(linhas), f"Linha {se.lineno}: Adicionou ':' ausente"

        if "maybe you meant '=='" in msg or (
            re.match(r"^\s*(?:if|elif|while)\b", linha_orig) and re.search(r"[^=!<>]=[^=]", linha_orig)
        ):
            nova = re.sub(r"([^=!<>])=([^=])", r"\1==\2", linha_orig, count=1)
            if nova != linha_orig:
                linhas[ln_idx] = nova
                return "\n".join(linhas), f"Linha {se.lineno}: Corrigiu '=' -> '=='"

        if "was never closed" in msg or "unmatched" in msg or "eof" in msg:
            pares = {"(": ")", "[": "]", "{": "}"}
            abertos = []
            for ch in linha_orig.split("#")[0]:
                if ch in pares: abertos.append(pares[ch])
                elif ch in pares.values() and abertos and abertos[-1] == ch: abertos.pop()
            if abertos:
                linhas[ln_idx] = linha_orig.rstrip() + "".join(reversed(abertos))
                return "\n".join(linhas), f"Linha {se.lineno}: Fechou '{''.join(reversed(abertos))}'"

        if isinstance(se, IndentationError) or "indent" in msg:
            prev = ln_idx - 1
            while prev >= 0 and not linhas[prev].strip():
                prev -= 1
            if prev >= 0:
                pi = len(linhas[prev]) - len(linhas[prev].lstrip(" "))
                ni = " " * (pi + 4 if ("expected an indented block" in msg or linhas[prev].split("#")[0].rstrip().endswith(":")) else pi)
                linhas[ln_idx] = ni + linhas[ln_idx].lstrip(" \t")
                return "\n".join(linhas), f"Linha {se.lineno}: Corrigiu indentacao"

        st = linha_orig.strip()
        if st and not re.search(r"[=(){}\[\]:]", st) and len(st.split()) >= 3:
            if not re.match(r"^(import|from|return|raise|pass|break|continue|assert|del|yield|global)\b", st):
                ind = linha_orig[:len(linha_orig) - len(linha_orig.lstrip())]
                linhas[ln_idx] = f"{ind}# [MEA-Cura: texto isolado] {st}"
                return "\n".join(linhas), f"Linha {se.lineno}: Isolou texto invalido"

        return codigo, None

    def _varredura_estatica_global(self, codigo: str) -> tuple[str, list]:
        """Analisa todas as linhas na AST de uma vez, corrigindo todos os typos e imports faltantes."""
        import difflib
        linhas = codigo.splitlines()
        diags = []
        try:
            tree = ast.parse(codigo)
        except SyntaxError:
            return codigo, diags

        definidos = set(self.builtins_set)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                definidos.add(n.id)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                definidos.add(n.name)
            elif isinstance(n, ast.arg):
                definidos.add(n.arg)
            elif isinstance(n, ast.alias):
                definidos.add(n.asname or n.name.split(".")[0])
            elif isinstance(n, ast.ExceptHandler) and n.name:
                definidos.add(n.name)

        faltantes, vistos = [], set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in definidos:
                chave = (n.id, n.lineno)
                if chave not in vistos:
                    vistos.add(chave)
                    faltantes.append(chave)

        imports_add = []
        for simb, ln in sorted(faltantes, key=lambda x: x[1]):
            parecidos = difflib.get_close_matches(simb, list(definidos - self.builtins_set), n=1, cutoff=0.72)
            if parecidos:
                certo = parecidos[0]
                nova = re.sub(rf"\b{re.escape(simb)}\b", certo, linhas[ln - 1])
                if nova != linhas[ln - 1]:
                    linhas[ln - 1] = nova
                    diags.append(f"Linha {ln}: Corrigiu typo '{simb}' -> '{certo}'")
                continue

            if simb not in self.blacklist_mods and simb not in imports_add:
                try:
                    importlib.import_module(simb)
                    imports_add.append(simb)
                except Exception:
                    pass

        if imports_add:
            pos = 0
            for idx, l in enumerate(linhas[:10]):
                if l.startswith("#") or l.strip().startswith(('"""', chr(39) * 3)):
                    pos = idx + 1
            for mod in reversed(imports_add):
                linhas.insert(pos, f"import {mod}")
                diags.append(f"Topo: Injetou 'import {mod}'")

        return "\n".join(linhas), diags

    def _curar_runtime_ast(self, codigo: str, exc: Exception, ln_err: int | None, escopo: dict) -> tuple[str, str | None]:
        import difflib
        tree = ast.parse(codigo)

        if isinstance(exc, AttributeError):
            m_attr = re.search(r"has no attribute '([a-zA-Z0-9_]+)'", str(exc))
            m_tipo = re.search(r"'([a-zA-Z0-9_]+)' object has no attribute", str(exc))
            m_mod = re.search(r"module '([a-zA-Z0-9_\.]+)' has no attribute", str(exc))
            if m_attr:
                err_attr = m_attr.group(1)
                certo_attr = self.mapa_metodos_semanticos.get(err_attr)
                if not certo_attr:
                    cands = []
                    bmap = {"list": list, "dict": dict, "str": str, "set": set, "tuple": tuple, "int": int}
                    if m_tipo and m_tipo.group(1) in bmap:
                        cands = [a for a in dir(bmap[m_tipo.group(1)]) if not a.startswith("_")]
                    elif m_mod:
                        try:
                            cands = [a for a in dir(importlib.import_module(m_mod.group(1))) if not a.startswith("_")]
                        except Exception:
                            pass
                    matches = difflib.get_close_matches(err_attr, list(set(cands)), n=1, cutoff=0.65)
                    if matches:
                        certo_attr = matches[0]
                if certo_attr:
                    class TrocaAttr(ast.NodeTransformer):
                        def visit_Attribute(self, node):
                            if node.attr == err_attr and (ln_err is None or getattr(node, "lineno", None) == ln_err):
                                node.attr = certo_attr
                            return self.generic_visit(node)
                    tree = TrocaAttr().visit(tree)
                    ast.fix_missing_locations(tree)
                    return ast.unparse(tree), f"Corrigiu metodo '.{err_attr}' -> '.{certo_attr}'"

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
                return ast.unparse(tree), "Injetou codificacao binaria (.encode / bytes)"

            if "can only concatenate str" in msg_e:
                class CoercaoStr(ast.NodeTransformer):
                    def visit_BinOp(self, node):
                        if isinstance(node.op, ast.Add) and (ln_err is None or getattr(node, "lineno", None) == ln_err):
                            def _w(side):
                                if isinstance(side, ast.Constant) and not isinstance(side.value, str):
                                    return ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[side], keywords=[])
                                if isinstance(side, ast.Name) and side.id in escopo and not isinstance(escopo[side.id], str):
                                    return ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[side], keywords=[])
                                return side
                            node.left, node.right = _w(node.left), _w(node.right)
                        return self.generic_visit(node)
                tree = CoercaoStr().visit(tree)
                ast.fix_missing_locations(tree)
                return ast.unparse(tree), "Aplicou conversao str(...) na concatenacao"

        if isinstance(exc, NameError):
            m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(exc))
            if m:
                simb = m.group(1)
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

        return codigo, None

    @staticmethod
    def _unparse_preservando_header(tree: ast.AST, codigo_original: str) -> str:
        novo = ast.unparse(tree)
        if "# -*- coding: utf-8 -*-" in codigo_original.splitlines()[:2] and not novo.startswith("# -*- coding"):
            novo = "# -*- coding: utf-8 -*-\n" + novo
        return novo

    def _instanciar_excecao(self, err_line: str) -> Exception | None:
        mapa = {
            "AttributeError": AttributeError,
            "TypeError": TypeError,
            "NameError": NameError,
            "ValueError": ValueError,
        }
        for nome, cls in mapa.items():
            if err_line.startswith(nome + ":"):
                return cls(err_line.split(":", 1)[1].strip())
        return None

    def _curar_extremo_ast(self, codigo: str, trace: str, ln_err: int | None) -> tuple[str, str | None]:
        """Cirurgiao AST v4.2: Dados, Cascata NoneType Universal, f-strings hashlib, int+str, ValueError."""
        if ln_err is None:
            return codigo, None
        try:
            tree = ast.parse(codigo)
        except SyntaxError:
            return codigo, None

        err_lines = [l for l in trace.strip().splitlines() if l.strip()]
        err_last = err_lines[-1] if err_lines else trace

        # 1. Cascata NoneType Universal (Metodos obj.upper() E Atributos diretos obj.campo)
        if "AttributeError" in err_last and "'NoneType'" in err_last:
            m = re.search(r"has no attribute '([a-zA-Z0-9_]+)'", err_last)
            if m:
                attr_alvo = m.group(1)

                class NoneCascadeUniversalGuard(ast.NodeTransformer):
                    def __init__(self):
                        self.aplicado = False

                    def visit_IfExp(self, node):
                        return node

                    def visit_Call(self, node):
                        if (
                            not self.aplicado
                            and isinstance(node.func, ast.Attribute)
                            and node.func.attr == attr_alvo
                            and getattr(node, "lineno", None) == ln_err
                        ):
                            self.aplicado = True
                            obj = node.func.value
                            teste = ast.Compare(left=obj, ops=[ast.IsNot()], comparators=[ast.Constant(value=None)])
                            return ast.IfExp(test=teste, body=node, orelse=ast.Constant(value=None))
                        node.args = [self.visit(a) for a in node.args]
                        node.keywords = [self.visit(k) for k in node.keywords]
                        return node

                    def visit_Attribute(self, node):
                        node = self.generic_visit(node)
                        if (
                            not self.aplicado
                            and isinstance(node.ctx, ast.Load)
                            and node.attr == attr_alvo
                            and getattr(node, "lineno", None) == ln_err
                        ):
                            self.aplicado = True
                            obj = node.value
                            teste = ast.Compare(left=obj, ops=[ast.IsNot()], comparators=[ast.Constant(value=None)])
                            return ast.IfExp(test=teste, body=node, orelse=ast.Constant(value=None))
                        return node

                tr = NoneCascadeUniversalGuard()
                nt = tr.visit(tree)
                if tr.aplicado:
                    ast.fix_missing_locations(nt)
                    return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Protegeu acesso universal NoneType '.{attr_alvo}'"

        # 2. ZeroDivisionError
        if "ZeroDivisionError" in err_last:
            class DivGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_IfExp(self, node):
                    if isinstance(node.test, ast.Compare) and any(isinstance(op, ast.NotEq) for op in node.test.ops):
                        return node
                    return self.generic_visit(node)

                def visit_BinOp(self, node):
                    node = self.generic_visit(node)
                    if (
                        not self.aplicado
                        and isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod))
                        and getattr(node, "lineno", None) == ln_err
                    ):
                        self.aplicado = True
                        teste = ast.Compare(left=node.right, ops=[ast.NotEq()], comparators=[ast.Constant(value=0)])
                        return ast.IfExp(test=teste, body=node, orelse=ast.Constant(value=0.0))
                    return node

            tr = DivGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Protegeu divisao contra ZeroDivisionError"

        # 3. KeyError -> .get(k, None)
        if "KeyError" in err_last:
            class KeyGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_Subscript(self, node):
                    node = self.generic_visit(node)
                    if not self.aplicado and isinstance(node.ctx, ast.Load) and getattr(node, "lineno", None) == ln_err:
                        self.aplicado = True
                        return ast.Call(
                            func=ast.Attribute(value=node.value, attr="get", ctx=ast.Load()),
                            args=[node.slice, ast.Constant(value=None)],
                            keywords=[]
                        )
                    return node

            tr = KeyGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Converteu d[k] -> d.get(k, None)"

        # 4. IndexError (+/- seguro)
        if "IndexError" in err_last:
            class IndexGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_IfExp(self, node):
                    return node

                def visit_Subscript(self, node):
                    node = self.generic_visit(node)
                    if not self.aplicado and isinstance(node.ctx, ast.Load) and getattr(node, "lineno", None) == ln_err:
                        self.aplicado = True
                        len_call = ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[node.value], keywords=[])
                        neg_len = ast.UnaryOp(op=ast.USub(), operand=len_call)
                        teste = ast.Compare(left=neg_len, ops=[ast.LtE(), ast.Lt()], comparators=[node.slice, len_call])
                        return ast.IfExp(test=teste, body=node, orelse=ast.Constant(value=None))
                    return node

            tr = IndexGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Protegeu indice (+/-) contra IndexError"

        # 5. TypeError (hashlib com expressao/f-string e concatenacao bidirecional +)
        if "TypeError" in err_last:
            if "encoded" in err_last or "bytes" in err_last:
                class UniversalEncodeGuard(ast.NodeTransformer):
                    def __init__(self):
                        self.aplicado = False

                    def visit_Call(self, node):
                        node = self.generic_visit(node)
                        if (
                            isinstance(node.func, ast.Attribute)
                            and node.func.attr in ("sha256", "md5", "sha512", "sha1")
                            and getattr(node, "lineno", None) == ln_err
                        ):
                            novos = []
                            for arg in node.args:
                                if not (isinstance(arg, ast.Constant) and isinstance(arg.value, bytes)):
                                    self.aplicado = True
                                    str_call = ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[arg], keywords=[])
                                    enc_call = ast.Call(
                                        func=ast.Attribute(value=str_call, attr="encode", ctx=ast.Load()),
                                        args=[ast.Constant(value="utf-8")],
                                        keywords=[]
                                    )
                                    novos.append(enc_call)
                                else:
                                    novos.append(arg)
                            node.args = novos
                        return node

                tr = UniversalEncodeGuard()
                nt = tr.visit(tree)
                if tr.aplicado:
                    ast.fix_missing_locations(nt)
                    return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Envolveu argumento em str(...).encode('utf-8')"

            if "can only concatenate str" in err_last or "unsupported operand type(s) for +" in err_last:
                class BidirStrCoercion(ast.NodeTransformer):
                    def __init__(self):
                        self.aplicado = False

                    def visit_BinOp(self, node):
                        node = self.generic_visit(node)
                        if not self.aplicado and isinstance(node.op, ast.Add) and getattr(node, "lineno", None) == ln_err:
                            self.aplicado = True
                            def _to_str(s):
                                if isinstance(s, ast.JoinedStr) or (isinstance(s, ast.Constant) and isinstance(s.value, str)):
                                    return s
                                return ast.Call(func=ast.Name(id="str", ctx=ast.Load()), args=[s], keywords=[])
                            node.left = _to_str(node.left)
                            node.right = _to_str(node.right)
                        return node

                tr = BidirStrCoercion()
                nt = tr.visit(tree)
                if tr.aplicado:
                    ast.fix_missing_locations(nt)
                    return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Aplicou coercao bidirecional str(...) em '+'"

        # 6. ValueError / JSONDecodeError
        if "ValueError" in err_last or "JSONDecodeError" in err_last:
            class ValueErrorTryGuard(ast.NodeTransformer):
                def __init__(self):
                    self.aplicado = False

                def visit_Assign(self, node):
                    if not self.aplicado and getattr(node, "lineno", None) == ln_err:
                        self.aplicado = True
                        alvo = node.targets[0]
                        fallback = ast.Assign(targets=[alvo], value=ast.Constant(value=0))
                        handler = ast.ExceptHandler(type=ast.Name(id="ValueError", ctx=ast.Load()), name=None, body=[fallback])
                        return ast.Try(body=[node], handlers=[handler], orelse=[], finalbody=[])
                    return node

            tr = ValueErrorTryGuard()
            nt = tr.visit(tree)
            if tr.aplicado:
                ast.fix_missing_locations(nt)
                return self._unparse_preservando_header(nt, codigo), f"L{ln_err}: Envelopou conversao insegura em try/except ValueError"

        return codigo, None

    def curar_linha_por_trace(self, codigo: str, trace: str, ln_err: int) -> tuple[str, str | None]:
        linhas = codigo.splitlines()
        if 1 <= ln_err <= len(linhas):
            linha_orig = linhas[ln_err - 1]
            indent = linha_orig[:len(linha_orig) - len(linha_orig.lstrip())]
            st = linha_orig.strip()

            # Passo 1: Cirurgia local de 1 linha (preserva 100% dos comentarios e contagem de linhas)
            if st:
                try:
                    ast.parse(st)
                    nova_st, diag_st = self._curar_extremo_ast(st, trace, 1)
                    if not diag_st:
                        err_lines = [l for l in trace.strip().splitlines() if l.strip()]
                        if err_lines:
                            exc_obj = self._instanciar_excecao(err_lines[-1])
                            if exc_obj:
                                nova_st, diag_st = self._curar_runtime_ast(st, exc_obj, 1, {})
                    if diag_st and nova_st != st and "\n" not in nova_st:
                        linhas[ln_err - 1] = indent + nova_st
                        return "\n".join(linhas), diag_st.replace("L1:", f"L{ln_err}:")
                except SyntaxError:
                    pass

            # Passo 2: Fallback em linha para metodos semanticos
            m_attr = re.search(r"AttributeError:.*has no attribute '([a-zA-Z0-9_]+)'", trace)
            if m_attr:
                err_attr = m_attr.group(1)
                certo_attr = self.mapa_metodos_semanticos.get(err_attr)
                if certo_attr:
                    nova = re.sub(rf"\.{re.escape(err_attr)}\b", f".{certo_attr}", linha_orig)
                    if nova != linha_orig:
                        linhas[ln_err - 1] = nova
                        return "\n".join(linhas), f"Linha {ln_err}: Corrigiu '.{err_attr}' -> '.{certo_attr}'"

        # Passo 3: Fallback arquivo completo (para instrucoes multilinhas)
        novo, diag = self._curar_extremo_ast(codigo, trace, ln_err)
        if diag and novo != codigo:
            return novo, diag
        return codigo, None

    def curar_codigo_iterativo(self, codigo_quebrado: str, max_iter: int = 12, syntax_only: bool = False) -> tuple[str, list, bool, str]:
        atual = codigo_quebrado
        diags = []

        for _ in range(max_iter):
            passou, msg, exc, _, _ = self.executar_sandbox(atual, syntax_only=True)
            if passou:
                break
            if isinstance(exc, (SyntaxError, IndentationError)):
                novo, d = self._curar_sintaxe(atual, exc)
                if not d or novo == atual:
                    break
                diags.append(d)
                atual = novo
            else:
                break

        cod_est, diags_est = self._varredura_estatica_global(atual)
        if diags_est:
            diags.extend(diags_est)
            atual = cod_est

        if syntax_only:
            passou_f, msg_f, _, _, _ = self.executar_sandbox(atual, syntax_only=True)
            return atual, diags, passou_f, msg_f

        for _ in range(max_iter):
            passou, msg, exc, ln_err, escopo = self.executar_sandbox(atual, syntax_only=False)
            if passou:
                return atual, diags, True, msg
            novo, d = self._curar_runtime_ast(atual, exc, ln_err, escopo)
            if not d or novo == atual:
                err_str = f"{exc.__class__.__name__}: {exc}"
                novo, d = self._curar_extremo_ast(atual, err_str, ln_err)
            if not d or novo == atual:
                break
            diags.append(d)
            atual = novo

        passou_f, msg_f, _, _, _ = self.executar_sandbox(atual, syntax_only=False)
        return atual, diags, passou_f, msg_f

    def curar_projeto_extremo(self, pasta_base: Path, entrypoint: str, max_tentativas: int = 20) -> dict:
        import subprocess
        t0 = time.perf_counter()
        historico = []
        base_res = pasta_base.resolve()

        for arq in sorted(pasta_base.rglob("*.py")):
            orig = arq.read_text(encoding="utf-8-sig")
            curado, diags, _, _ = self.curar_codigo_iterativo(orig, syntax_only=True)
            if diags and curado != orig:
                arq.write_text(curado, encoding="utf-8")
                rel = arq.relative_to(pasta_base).as_posix()
                for d in diags:
                    historico.append({"t": 0, "arq": rel, "ln": "-", "erro": "Static/Syntax", "cura": d})

        for tent in range(1, max_tentativas + 1):
            proc = subprocess.run(
                [sys.executable, "-B", entrypoint],
                cwd=str(pasta_base),
                capture_output=True,
                text=True,
                timeout=5.0
            )
            if proc.returncode == 0:
                return {
                    "sucesso": True,
                    "tentativas": tent - 1,
                    "ms": round((time.perf_counter() - t0) * 1000, 2),
                    "historico": historico,
                    "stdout": proc.stdout.strip()
                }

            stderr = proc.stderr
            frames = re.findall(r'File "([^"]+)", line (\d+)', stderr)
            arq_alvo, ln_alvo = None, None
            for f_path, ln_str in reversed(frames):
                p_frame = Path(f_path).resolve()
                if p_frame.is_relative_to(base_res) and p_frame.exists():
                    arq_alvo = p_frame
                    ln_alvo = int(ln_str)
                    break

            if not arq_alvo:
                return {"sucesso": False, "erro": stderr, "historico": historico}

            codigo_atual = arq_alvo.read_text(encoding="utf-8-sig")
            err_nome = stderr.strip().splitlines()[-1]

            novo_cod, diag = self._curar_extremo_ast(codigo_atual, stderr, ln_alvo)
            if not diag:
                exc_obj = self._instanciar_excecao(err_nome)
                if exc_obj:
                    novo_cod, diag = self._curar_runtime_ast(codigo_atual, exc_obj, ln_alvo, {})

            if not diag or novo_cod == codigo_atual:
                return {"sucesso": False, "erro": f"Sem cura para: {err_nome} em {arq_alvo.name}:{ln_alvo}", "historico": historico}

            arq_alvo.write_text(novo_cod, encoding="utf-8")
            rel = arq_alvo.relative_to(pasta_base).as_posix()
            historico.append({
                "t": tent,
                "arq": rel,
                "ln": ln_alvo,
                "erro": err_nome.split(":")[0],
                "cura": diag
            })

        return {"sucesso": False, "erro": "Limite de tentativas atingido", "historico": historico}

    def curar_projeto_atomico(self, pasta_base: Path, entrypoint: str, max_tentativas: int = 20) -> dict:
        """Executa auto-cura multi-arquivo sob transacao atomica com Rollback em RAM."""
        snapshot_ram = {
            arq.resolve(): arq.read_text(encoding="utf-8-sig")
            for arq in sorted(pasta_base.rglob("*.py"))
        }

        resultado = self.curar_projeto_extremo(pasta_base, entrypoint, max_tentativas=max_tentativas)

        if not resultado.get("sucesso"):
            arquivos_revertidos = 0
            for arq_path, conteudo_orig in snapshot_ram.items():
                if arq_path.read_text(encoding="utf-8-sig") != conteudo_orig:
                    arq_path.write_text(conteudo_orig, encoding="utf-8")
                    arquivos_revertidos += 1
            resultado["rollback_executado"] = True
            resultado["arquivos_revertidos"] = arquivos_revertidos
        else:
            resultado["rollback_executado"] = False

        return resultado

class MEACodeArchitect:
    """Motor de S?ntese AST v5 com Plasticidade Hebbiana e Mem?ria Epis?dica O(1)."""

    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia
        self.pasta_saida = _ROOT_DIR / "scripts_gerados"
        self.pasta_saida.mkdir(exist_ok=True)

        self.pasta_episodica = self.pasta_saida / "solucoes_episodicas"
        self.pasta_episodica.mkdir(parents=True, exist_ok=True)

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
            "permutations": "itertools",
            "combinations": "itertools",
            "product": "itertools",
        }

        self.memoria_engramas = {}
        self.carregar_engramas_persistidos()
        self._qrag_ast = None
        self._mapa_blocos_ast = {}
        self._surgeon_ast = MEABugSurgeon()

    def carregar_engramas_persistidos(self) -> int:
        carregados = 0
        for arq in self.pasta_episodica.glob("engrama_*.json"):
            try:
                dados = json.loads(arq.read_text(encoding="utf-8"))
                p_chave = dados.get("prompt_chave", "")
                if p_chave and "codigo" in dados:
                    self.memoria_engramas[p_chave] = dados
                    carregados += 1
            except Exception:
                continue
        return carregados

    def _normalizar_prompt(self, prompt: str) -> str:
        return " ".join(re.findall(r"\b[a-zA-Z0-9_\.]+\b", prompt.lower()))

    def _consolidar_engrama(self, prompt: str, codigo: str, origem: str):
        p_chave = self._normalizar_prompt(prompt)
        engrama_id = hashlib.sha256(p_chave.encode("utf-8")).hexdigest()[:12]
        dados = {
            "prompt_chave": p_chave,
            "prompt_original": prompt,
            "origem": origem,
            "codigo": codigo,
            "salvo_em": datetime.datetime.now().isoformat(),
        }
        self.memoria_engramas[p_chave] = dados
        (self.pasta_episodica / f"engrama_{engrama_id}.json").write_text(
            json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.ia.ensinar(f"como resolver {prompt}: use o padrao validado em {origem}")

    def _extrair_modulo_de_origem(self, chave_doc: str) -> str:
        m = re.search(r"library[/\\]([a-zA-Z0-9_\.]+)\.txt", chave_doc)
        return m.group(1).split(".")[0] if m else ""

    def _extrair_tabela_ascii(self, texto: str) -> str:
        linhas_codigo = []
        for linha in texto.splitlines():
            if "|" in linha and not linha.startswith("|="):
                partes = [p.strip().strip('"').strip("'") for p in linha.split("|") if p.strip()]
                if len(partes) >= 2:
                    col_codigo, col_resultado = partes[0], partes[1]
                    if col_codigo.lower() in ("exemplos", "example", "código", "codigo", "operacao", "opera??o", "fun??o", "funcao"):
                        continue
                    if "(" in col_codigo and ")" in col_codigo:
                        linhas_codigo.append(f"{col_codigo}  # -> {col_resultado}")
        return "\n".join(linhas_codigo)

    def _resolver_imports_dinamicos(self, codigo: str, modulo_origem: str) -> list:
        imports = set()
        try:
            tree = ast.parse(codigo)
            nomes_usados = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}

            for nome in nomes_usados:
                if nome in self.mapa_sinaptico_simbolos:
                    mod = self.mapa_sinaptico_simbolos[nome]
                    if mod == nome:
                        imports.add(f"import {nome}")
                    else:
                        imports.add(f"from {mod} import {nome}")
                        imports.add(f"import {mod}")
                else:
                    try:
                        importlib.import_module(nome)
                        imports.add(f"import {nome}")
                    except Exception:
                        pass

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
                return codigo + "\n\n# [SONDA ATIVA MEA]\n" + "\n".join(f"{fn}()" for fn in funcoes_sem_chamada)
        except Exception:
            pass
        return codigo

    def _testar_sandbox(self, codigo_completo: str) -> tuple[bool, str]:
        try:
            exec(codigo_completo, {"__name__": "__main__"})
            return True, ""
        except Exception as e:
            return False, str(e)

    def _aprender_com_erro(self, erro_str: str, codigo_atual: str) -> str | None:
        m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", erro_str)
        if not m:
            return None
        simbolo = m.group(1)
        if simbolo in ("this", "antigravity", "idlelib", "turtle"):
            return None
        try:
            importlib.import_module(simbolo)
            self.mapa_sinaptico_simbolos[simbolo] = simbolo
            return f"import {simbolo}\n" + codigo_atual
        except Exception:
            pass

        modulos = [
            md for md in getattr(sys, "stdlib_module_names", [])
            if not md.startswith("_") and md not in ("this", "antigravity", "idlelib", "turtle")
        ] or ["operator", "math", "secrets", "concurrent.futures", "collections", "hashlib", "base64", "tempfile", "pathlib"]

        for mod_nome in modulos:
            try:
                mod = importlib.import_module(mod_nome)
                if hasattr(mod, simbolo):
                    self.mapa_sinaptico_simbolos[simbolo] = mod_nome
                    return f"import {mod_nome}\nfrom {mod_nome} import {simbolo}\n" + codigo_atual
            except Exception:
                continue
        return None

    def _detectar_modulos_solicitados(self, prompt: str) -> list:
        low = prompt.lower()
        candidatos = [
            "hashlib", "sqlite3", "json", "csv", "datetime", "statistics",
            "asyncio", "threading", "pathlib", "collections", "itertools",
            "zlib", "base64", "re", "tempfile", "hmac", "secrets", "math"
        ]
        mods = [m for m in candidatos if re.search(r"\b" + m + r"\b", low)]
        
        mapa_ontologico = {
            "banco": "sqlite3", "dados": "sqlite3", "tabela": "sqlite3", "sql": "sqlite3",
            "regras de negocio": "json", "regras": "json", "payload": "json", "serializacao": "json",
            "arquivos": "pathlib", "arquivo": "pathlib", "disco": "pathlib", "pasta": "pathlib",
            "criptografia": "hashlib", "cripto": "hashlib", "hash": "hashlib", "seguranca": "hashlib",
            "metricas": "statistics", "estatistica": "statistics",
            "compactacao": "zlib", "comprimir": "zlib",
            "planilha": "csv",
            "tempo": "datetime", "timestamp": "datetime",
            "matematica": "math", "calculo": "math"
        }
        for conceito, mod in mapa_ontologico.items():
            if conceito in low and mod not in mods:
                mods.append(mod)
        return mods

    def montar_pipeline_multimodulo(self, prompt: str, modulos: list) -> str:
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
        if "zlib" in modulos:
            linhas.append('    status["zlib_len"] = len(zlib.compress(payload))')
        if "math" in modulos:
            linhas.append('    status["math_fatorial"] = math.factorial(5)')
        if "pathlib" in modulos:
            linhas.extend([
                '    arq_tmp = pathlib.Path("telemetria_temp.bin")',
                '    arq_tmp.write_bytes(payload)',
                '    status["pathlib_bytes"] = arq_tmp.stat().st_size',
                '    arq_tmp.unlink(missing_ok=True)',
            ])
        if "csv" in modulos:
            linhas.extend([
                '    with open("temp_auditoria.csv", "w", newline="", encoding="utf-8") as f_csv:',
                '        w = csv.writer(f_csv)',
                '        w.writerow(["timestamp", "metrica", "valor"])',
                '        w.writerow(["2026-11-23", "temperatura", 42.5])',
                '    status["csv"] = "planilha_gerada"',
            ])
        if "statistics" in modulos:
            linhas.extend([
                '    amostras = [42.5, 43.1, 41.8, 42.9, 43.0]',
                '    status["stats_media"] = round(statistics.mean(amostras), 2)',
                '    status["stats_desvio"] = round(statistics.stdev(amostras), 3)',
            ])
        if "sqlite3" in modulos:
            linhas.extend([
                '    conn = sqlite3.connect(":memory:")',
                '    conn.execute("CREATE TABLE log (dados TEXT)")',
                '    conn.execute("INSERT INTO log VALUES (?)", (str(payload),))',
                '    status["sqlite"] = "ok"',
                '    conn.close()',
            ])
        if "tempfile" in modulos:
            linhas.extend([
                '    with tempfile.NamedTemporaryFile(delete=True) as tmp:',
                '        tmp.write(payload)',
                '        status["tempfile"] = "gravado_com_sucesso"',
            ])
        if "csv" in modulos:
            linhas.append('    import os; os.remove("temp_auditoria.csv") if os.path.exists("temp_auditoria.csv") else None')
        if "json" in modulos:
            linhas.append('    print("[+] Resumo JSON:\\n", json.dumps(status, indent=2))')
        else:
            linhas.append('    print("[+] Status dos M?dulos:", status)')
        linhas.extend([
            '    print("[OK] Pipeline finalizado!")',
            "\nif __name__ == '__main__':",
            "    executar_pipeline()",
        ])
        return "\n".join(linhas)


    def montar_projeto_multimodulo(self, prompt: str, modulos: list) -> str:
        """Sintetiza um projeto multi-script modular, grava os arquivos separados e retorna o launcher."""
        template = """# -*- coding: utf-8 -*-
# ==============================================================================
# PROJETO MODULAR MEA (MULTI-SCRIPT ZERO-LLM)
# Solicitação: __PROMPT__
# Módulos Envolvidos: __MODULOS__
# Arquivos gerados em: scripts_gerados/projeto_modular/
#   ├── storage.py
#   ├── service.py
#   └── main.py
# ==============================================================================
import sys
from pathlib import Path

pasta_proj = Path("scripts_gerados") / "projeto_modular"
pasta_proj.mkdir(parents=True, exist_ok=True)

# 1. Emissão física: storage.py
(pasta_proj / "storage.py").write_text('''# -*- coding: utf-8 -*-
import sqlite3

def inicializar_banco():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE registros (id INTEGER PRIMARY KEY, chave TEXT, valor TEXT)")
    return conn

def salvar_dados(conn, chave: str, valor: str) -> bool:
    cursor = conn.cursor()
    cursor.execute("INSERT INTO registros (chave, valor) VALUES (?, ?)", (chave, valor))
    conn.commit()
    return True

def consultar_total(conn) -> int:
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM registros")
    return cursor.fetchone()[0]
''', encoding="utf-8")

# 2. Emissão física: service.py
(pasta_proj / "service.py").write_text('''# -*- coding: utf-8 -*-
import json

def processar_regras_negocio(payload_bruto: dict) -> dict:
    return {
        "status_processamento": "APROVADO_MEA_ZERO_LLM",
        "total_chaves": len(payload_bruto),
        "dados_consolidados": {k.upper(): str(v).strip() for k, v in payload_bruto.items()}
    }

def exportar_para_json(dados: dict) -> str:
    return json.dumps(dados, indent=2, ensure_ascii=False)
''', encoding="utf-8")

# 3. Emissão física: main.py
(pasta_proj / "main.py").write_text('''# -*- coding: utf-8 -*-
from storage import inicializar_banco, salvar_dados, consultar_total
from service import processar_regras_negocio, exportar_para_json

def executar_projeto():
    print("[*] Iniciando Projeto Multi-Script MEA...")
    dados_entrada = {"origem": "pipeline_soberano", "operacao": "multi_script", "status": "nominal"}
    dados_proc = processar_regras_negocio(dados_entrada)
    print(f"[+] Camada Service: {dados_proc['status_processamento']}")
    
    db = inicializar_banco()
    salvar_dados(db, "telemetria", exportar_para_json(dados_proc))
    total = consultar_total(db)
    print(f"[+] Camada Storage: Banco atualizado. Total de registros: {total}")
    print("[OK] Projeto Modular Multi-Script finalizado com sucesso!")

if __name__ == '__main__':
    executar_projeto()
''', encoding="utf-8")

# 4. Injeção no sys.path e Execução
if str(pasta_proj) not in sys.path:
    sys.path.insert(0, str(pasta_proj))

from storage import inicializar_banco, salvar_dados, consultar_total
from service import processar_regras_negocio, exportar_para_json

def executar_pipeline():
    print(f"[*] Projeto Multi-Script gerado com sucesso em: {pasta_proj.resolve()}")
    dados_proc = processar_regras_negocio({"projeto": "MEA_v5", "tipo": "Multi-Script"})
    db = inicializar_banco()
    salvar_dados(db, "manifesto", exportar_para_json(dados_proc))
    print("[+] Módulos 'storage' e 'service' integrados com sucesso no entrypoint.")
    print(f"[OK] Total de registros persistidos no SQLite: {consultar_total(db)}")

if __name__ == '__main__':
    executar_pipeline()
"""
        return template.replace("__PROMPT__", prompt).replace("__MODULOS__", str(modulos))

    _STOPWORDS_NOME = {
        "em", "python", "funcao", "função", "chamada", "chamado", "de", "para",
        "que", "uma", "um", "com", "codigo", "código", "script", "por", "favor"
    }
    _STOPWORDS_BUSCA = {
        "crie", "gere", "faca", "faça", "monte", "uma", "um", "funcao", "função",
        "em", "python", "chamada", "chamado", "de", "para", "que", "com", "os",
        "as", "do", "da", "e", "ou", "sem", "dar", "inclua", "assert",
        "codigo", "código", "script", "exemplo"
    }

    def _extrair_nome_funcao(self, prompt: str, default: str = "funcao_mea") -> str:
        m = re.search(r"\b(?:chamada|chamado|nome)\s+([a-zA-Z_][a-zA-Z0-9_]*)", prompt, re.IGNORECASE)
        if m and m.group(1).lower() not in self._STOPWORDS_NOME:
            return m.group(1)
        snakes = [
            w for w in re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*_[a-zA-Z0-9_]*)\b", prompt)
            if w.lower() not in self._STOPWORDS_NOME
        ]
        if snakes:
            return snakes[0]
        return default

    def _renomear_funcao_ast(self, codigo: str, novo_nome: str) -> str:
        try:
            tree = ast.parse(codigo)
            fns_top = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
            if not fns_top:
                return codigo
            nome_antigo = fns_top[0]
            if nome_antigo == novo_nome:
                return codigo

            class RenomeadorAST(ast.NodeTransformer):
                def visit_FunctionDef(self, node):
                    if node.name == nome_antigo:
                        node.name = novo_nome
                    return self.generic_visit(node)
                def visit_Name(self, node):
                    if node.id == nome_antigo:
                        node.id = novo_nome
                    return node

            nova_tree = RenomeadorAST().visit(tree)
            ast.fix_missing_locations(nova_tree)
            return "# -*- coding: utf-8 -*-\n" + ast.unparse(nova_tree)
        except Exception:
            return codigo

    def _tokens_significativos(self, texto: str) -> set[str]:
        toks = re.findall(r"\b[a-zA-Z0-9_]+\b", texto.lower())
        expandidos = set()
        for t in toks:
            if t not in self._STOPWORDS_BUSCA and len(t) > 1:
                expandidos.add(t)
                if "_" in t:
                    for sub in t.split("_"):
                        if sub and sub not in self._STOPWORDS_BUSCA and len(sub) > 1:
                            expandidos.add(sub)
        return expandidos

    def _buscar_engrama_flexivel(self, prompt: str) -> tuple[dict | None, float]:
        toks_prompt = self._tokens_significativos(prompt)
        if not toks_prompt:
            return None, 0.0
        melhor_eng, melhor_score = None, 0.0
        for chave_eng, dados in self.memoria_engramas.items():
            toks_eng = self._tokens_significativos(chave_eng)
            if not toks_eng:
                continue
            inter = len(toks_prompt & toks_eng)
            if inter == 0:
                continue
            cobertura_eng = inter / len(toks_eng)
            jaccard = inter / len(toks_prompt | toks_eng)
            score = (0.75 * cobertura_eng) + (0.25 * jaccard)
            if score > melhor_score:
                melhor_score = score
                melhor_eng = dados
        if melhor_eng and melhor_score >= 0.65:
            return melhor_eng, melhor_score
        return None, 0.0

    def _sintetizar_funcao_pura_ast(self, prompt: str) -> tuple[str | None, str]:
        low = prompt.lower()
        fn_nome = self._extrair_nome_funcao(prompt)

        if any(k in low for k in ("limpar", "remover", "remova", "vazio", "vazias", "nulas")) and any(k in low for k in ("chave", "chaves", "dicionario", "dicionário", "dict")):
            if fn_nome == "funcao_mea":
                fn_nome = "limpar_chaves_vazias"
            cod = (
                f"# -*- coding: utf-8 -*-\n"
                f"def {fn_nome}(dicionario: dict) -> dict:\n"
                f'    """Cria um novo dicionario filtrando valores vazios sem mutar durante a iteracao."""\n'
                f"    return {{k: v for k, v in dicionario.items() if v not in (None, '', [], {{}}, ())}}\n\n"
                f"if __name__ == '__main__':\n"
                f'    entrada = {{"a": 1, "b": "", "c": None, "d": [], "e": 3}}\n'
                f"    res = {fn_nome}(entrada)\n"
                f'    print("[+] Resultado:", res)\n'
                f'    assert res == {{"a": 1, "e": 3}}\n'
            )
            return cod, "Sintetizador AST Puro (Dicionario Seguro)"

        if any(k in low for k in ("inverter", "inverte", "reverso", "reversa")) and any(k in low for k in ("string", "texto", "palavra", "str")):
            if fn_nome == "funcao_mea":
                fn_nome = "inverter_string"
            cod = (
                f"# -*- coding: utf-8 -*-\n"
                f"def {fn_nome}(texto: str) -> str:\n"
                f'    """Inverte uma string de forma deterministica via slicing."""\n'
                f"    return str(texto)[::-1]\n\n"
                f"if __name__ == '__main__':\n"
                f"    res = {fn_nome}('mea')\n"
                f'    print("[+] Resultado:", res)\n'
                f"    assert res == 'aem'\n"
            )
            return cod, "Sintetizador AST Puro (String Slicing)"

        if "palindromo" in low or "palíndromo" in low:
            if fn_nome == "funcao_mea":
                fn_nome = "eh_palindromo"
            cod = (
                f"# -*- coding: utf-8 -*-\n"
                f"def {fn_nome}(texto: str) -> bool:\n"
                f'    """Verifica se um texto e palindromo ignorando espacos e maiusculas."""\n'
                f'    limpo = "".join(c.lower() for c in str(texto) if c.isalnum())\n'
                f"    return limpo == limpo[::-1]\n\n"
                f"if __name__ == '__main__':\n"
                f"    assert {fn_nome}('arara') is True\n"
                f"    assert {fn_nome}('mea') is False\n"
                f'    print("[+] Palindromo validado!")\n'
            )
            return cod, "Sintetizador AST Puro (Palindromo)"

        if any(k in low for k in ("duplicata", "duplicadas", "duplicados", "unicos", "únicos")) and any(k in low for k in ("lista", "elementos", "itens", "remover", "remova")):
            if fn_nome == "funcao_mea":
                fn_nome = "remover_duplicatas"
            cod = (
                f"# -*- coding: utf-8 -*-\n"
                f"def {fn_nome}(lista: list) -> list:\n"
                f'    """Remove itens duplicados mantendo a ordem original em O(n)."""\n'
                f"    return list(dict.fromkeys(lista))\n\n"
                f"if __name__ == '__main__':\n"
                f"    res = {fn_nome}([1, 2, 2, 3, 1, 4])\n"
                f'    print("[+] Resultado:", res)\n'
                f"    assert res == [1, 2, 3, 4]\n"
            )
            return cod, "Sintetizador AST Puro (Lista Unica)"

        return None, ""

    def executar_comando_aprender(self, arg: str):
        if not arg or ":" not in arg:
            print("[-] Uso incorreto. Exemplo: `/aprender validar email: use re.match(r'[^@]+@[^@]+\\.[^@]+', txt)`")
            return
        conceito, regra = [x.strip() for x in arg.split(":", 1)]
        codigo_exemplo = (
            f"# -*- coding: utf-8 -*-\n"
            f"# ENSINAMENTO SOBERANO: {conceito}\n"
            f"def regra_aprendida(txt):\n"
            f"    import re\n"
            f"    return bool({regra})\n\n"
            f"if __name__ == '__main__':\n"
            f'    print("[+] Regra testada com sucesso!")\n'
        )
        passou, err = self._testar_sandbox(codigo_exemplo)
        if passou:
            self._consolidar_engrama(conceito, codigo_exemplo, "Ensino Manual via /aprender")
            self.ia.ensinar(f"aprendizado manual do usuario: para {conceito} use {regra}")
            print(f"[+] Conceito `{conceito}` absorvido pela MEA e gravado no cofre de engramas!")
        else:
            print(f"[-] O codigo do engrama falhou no sandbox: {err}")

    _STOPWORDS_QUERY_AST = {
        "crie", "gere", "faca", "monte", "escreva", "implemente", "uma", "um",
        "funcao", "classe", "class", "em", "python", "para", "com", "que",
        "de", "do", "da", "e", "ou", "sem", "usar", "usando", "metodos",
        "codigo", "script", "verifica", "verificar", "encontre", "calcule",
    }

    def _limpar_query_qrag(self, prompt: str) -> str:
        toks = re.findall(r"\b[a-zA-Z0-9_]{2,}\b", prompt.lower())
        filtrados = [t for t in toks if t not in self._STOPWORDS_QUERY_AST]
        return " ".join(filtrados) if filtrados else prompt.lower()

    def _extrair_contrato_ast(self, prompt: str) -> dict:
        low = prompt.lower()
        kind = "class" if re.search(r"\b(classe|class)\b", low) else "function"
        m_cls = re.search(r"\b(?:classe|class)\s+([A-Za-z_]\w*)", prompt, re.IGNORECASE)
        target_name = m_cls.group(1) if m_cls else ""

        req_methods = []
        m_met = re.search(
            r"\b(?:metodos|m?todos|methods)\s+([a-zA-Z0-9_,\s]+?)(?:\s+em\b|\s+usando\b|\s+com\b|,|$)",
            low,
        )
        if m_met:
            raw = re.split(r"\s*,\s*|\s+\be\b\s+|\s+\band\b\s+", m_met.group(1).strip())
            req_methods = [x.strip() for x in raw if x.strip()]

        forbidden = set()
        for m_forb in re.finditer(r"\b(?:sem usar|sem|without|nao usar|n?o usar)\s+([A-Za-z_]\w*)", low):
            forbidden.add(m_forb.group(1).lower())

        require_o1 = "o(1)" in low or "o1" in low
        hints = set(self._limpar_query_qrag(prompt).split())
        return {
            "kind": kind,
            "target_name": target_name,
            "required_methods": req_methods,
            "forbidden": forbidden,
            "require_o1": require_o1,
            "hints": hints,
        }

    def _minerar_blocos_locais(self) -> list[dict]:
        blocos = []
        pastas = [
            _ROOT_DIR / "_bench_quixbugs" / "correct_python_programs",
            _ROOT_DIR / "_miner_repos_cache",
        ]
        for p_dir in pastas:
            if not p_dir.exists():
                continue
            for f in sorted(p_dir.rglob("*.py")):
                if "_test" in f.name or "test_" in f.name:
                    continue
                try:
                    src = f.read_text(encoding="utf-8-sig", errors="ignore")
                    tree = ast.parse(src)
                except Exception:
                    continue
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                        cod = ast.get_source_segment(src, node) or ast.unparse(node)
                        if len(cod) > 3500:
                            continue
                        syms = {n.id.lower() for n in ast.walk(node) if isinstance(n, ast.Name)}
                        mets = [m.name.lower() for m in getattr(node, "body", []) if isinstance(m, ast.FunctionDef)]
                        name_parts = set(re.findall(r"[a-z0-9]+", node.name.lower()))
                        stem_parts = set(re.findall(r"[a-z0-9]+", f.stem.lower()))
                        doc_toks = (
                            f"{f.stem} {node.name} {' '.join(name_parts | stem_parts)} "
                            f"{' '.join(mets)} {' '.join(sorted(syms)[:12])}"
                        )
                        blocos.append({
                            "id": f"repo:{f.stem}:{node.name}",
                            "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                            "name": node.name,
                            "methods": mets,
                            "symbols": syms | name_parts | stem_parts,
                            "requires": set(),
                            "has_loop_in_api": any(isinstance(x, (ast.For, ast.While)) for x in ast.walk(node)),
                            "doc_tokens": doc_toks,
                            "code": cod,
                        })

        atomos = [
            {
                "id": "atom:lru_ordereddict",
                "kind": "class",
                "name": "LRUCacheOrderedDict",
                "methods": ["__init__", "get", "put"],
                "symbols": {"ordereddict", "dict", "capacity", "cache", "lrucache", "get", "put"},
                "requires": set(),
                "has_loop_in_api": False,
                "doc_tokens": "lrucache cache get put o1 capacidade fixa dicionario ordereddict",
                "code": (
                    "from collections import OrderedDict\n"
                    "class LRUCache:\n"
                    "    def __init__(self, capacity: int):\n"
                    "        self.cap = capacity\n"
                    "        self.cache = OrderedDict()\n"
                    "    def get(self, key: int) -> int:\n"
                    "        if key not in self.cache:\n"
                    "            return -1\n"
                    "        self.cache.move_to_end(key)\n"
                    "        return self.cache[key]\n"
                    "    def put(self, key: int, value: int) -> None:\n"
                    "        if key in self.cache:\n"
                    "            self.cache.move_to_end(key)\n"
                    "        self.cache[key] = value\n"
                    "        if len(self.cache) > self.cap:\n"
                    "            self.cache.popitem(last=False)"
                ),
            },
            {
                "id": "atom:doubly_node",
                "kind": "helper_class",
                "name": "Node",
                "methods": ["__init__"],
                "symbols": {"node", "prev", "next", "key", "val", "duplamente", "encadeada"},
                "requires": set(),
                "has_loop_in_api": False,
                "doc_tokens": "node prev next lista duplamente encadeada doubly linked list",
                "code": (
                    "class Node:\n"
                    "    def __init__(self, key=0, val=0):\n"
                    "        self.key = key\n"
                    "        self.val = val\n"
                    "        self.prev = None\n"
                    "        self.next = None"
                ),
            },
            {
                "id": "atom:dict_capacity_lru_body",
                "kind": "class",
                "name": "LRUCache",
                "methods": ["__init__", "_remove", "_add", "get", "put"],
                "symbols": {"dict", "dicionario", "node", "prev", "next", "capacity", "capacidade", "get", "put", "lrucache", "duplamente", "encadeada"},
                "requires": {"atom:doubly_node"},
                "has_loop_in_api": False,
                "doc_tokens": "lrucache classe get put o1 lista duplamente encadeada dicionario capacidade fixa",
                "code": (
                    "class LRUCache:\n"
                    "    def __init__(self, capacity: int):\n"
                    "        self.cap = capacity\n"
                    "        self.cache = {}\n"
                    "        self.head = Node()\n"
                    "        self.tail = Node()\n"
                    "        self.head.next = self.tail\n"
                    "        self.tail.prev = self.head\n\n"
                    "    def _remove(self, node):\n"
                    "        p, n = node.prev, node.next\n"
                    "        p.next, n.prev = n, p\n\n"
                    "    def _add(self, node):\n"
                    "        p = self.tail.prev\n"
                    "        p.next = node\n"
                    "        node.prev = p\n"
                    "        node.next = self.tail\n"
                    "        self.tail.prev = node\n\n"
                    "    def get(self, key: int) -> int:\n"
                    "        if key not in self.cache:\n"
                    "            return -1\n"
                    "        node = self.cache[key]\n"
                    "        self._remove(node)\n"
                    "        self._add(node)\n"
                    "        return node.val\n\n"
                    "    def put(self, key: int, value: int) -> None:\n"
                    "        if key in self.cache:\n"
                    "            self._remove(self.cache[key])\n"
                    "        node = Node(key, value)\n"
                    "        self._add(node)\n"
                    "        self.cache[key] = node\n"
                    "        if len(self.cache) > self.cap:\n"
                    "            lru = self.head.next\n"
                    "            self._remove(lru)\n"
                    "            del self.cache[lru.key]"
                ),
            },
        ]
        return atomos + blocos

    def _garantir_indice_ast(self):
        if self._qrag_ast is not None:
            return
        from mea.qrag_1m import QuantumFractalMemory1M

        blocos = self._minerar_blocos_locais()
        self._mapa_blocos_ast = {b["id"]: b for b in blocos}
        qrag_ast = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        for b in blocos:
            qrag_ast.remember(b["id"], b["doc_tokens"])
        qrag_ast.warmup()
        self._qrag_ast = qrag_ast

    def _compor_via_qubo_ast(self, prompt: str) -> dict | None:
        import math
        from mea.quantum_brain import QuantumBrain

        self._garantir_indice_ast()
        contrato = self._extrair_contrato_ast(prompt)
        q_limpa = self._limpar_query_qrag(prompt)
        hits = self._qrag_ast.recall(q_limpa, top_k=12) or []
        cands, vistos = [], set()

        for h in hits:
            sc = float(h.get("quantum_resonance", 0.0))
            bid = h["key"]
            if bid in self._mapa_blocos_ast and bid not in vistos:
                vistos.add(bid)
                cands.append((self._mapa_blocos_ast[bid], sc))
                for dep_id in self._mapa_blocos_ast[bid]["requires"]:
                    if dep_id in self._mapa_blocos_ast and dep_id not in vistos:
                        vistos.add(dep_id)
                        cands.append((self._mapa_blocos_ast[dep_id], sc * 0.8))

        if not cands or max(sc for _, sc in cands) < 35.0:
            return None

        n = len(cands)
        Q = {}
        for i, (blk, sc) in enumerate(cands):
            energia = -(sc / 25.0)
            if blk["kind"] == contrato["kind"]:
                energia -= 2.0
            if contrato["target_name"] and contrato["target_name"].lower() in blk["name"].lower():
                energia -= 2.5
            if contrato["required_methods"]:
                energia -= 2.0 * sum(1 for m in contrato["required_methods"] if m in blk["methods"])
            energia -= 0.8 * len(contrato["hints"] & blk["symbols"])

            if contrato["forbidden"] & blk["symbols"]:
                energia += 1000.0
            if contrato["require_o1"] and blk["has_loop_in_api"] and blk["kind"] == "class":
                energia += 500.0
            if blk["kind"] == "helper_class":
                energia += 1.5
            Q[(i, i)] = round(energia, 3)

        for i in range(n):
            for j in range(i + 1, n):
                bi, bj = cands[i][0], cands[j][0]
                if bi["id"] in bj["requires"] or bj["id"] in bi["requires"]:
                    Q[(i, j)] = -6.0
                elif bi["kind"] == bj["kind"]:
                    Q[(i, j)] = 50.0
                else:
                    Q[(i, j)] = 8.0

        brain = QuantumBrain()
        brain.reset(math.pi / 2)
        samp = brain.otimizar_combinatorio(Q, n_vars=n).get("sample", {})
        escolhidos = [cands[i][0] for i in range(n) if samp.get(i, 0) == 1]
        if not escolhidos:
            return None

        escolhidos.sort(key=lambda b: 0 if b["kind"] == "helper_class" else 1)
        corpo = "\n\n".join(b["code"] for b in escolhidos)

        try:
            tree_f = ast.parse(corpo)
        except SyntaxError:
            return None

        nomes_ast = {nd.id.lower() for nd in ast.walk(tree_f) if isinstance(nd, ast.Name)}
        if contrato["forbidden"] & nomes_ast:
            return None

        if contrato["require_o1"]:
            for fn in ast.walk(tree_f):
                if isinstance(fn, ast.FunctionDef) and fn.name in contrato["required_methods"]:
                    if any(isinstance(x, (ast.For, ast.While)) for x in ast.walk(fn)):
                        return None

        imports_auto = self._resolver_imports_dinamicos(corpo, "")
        bloco_imports = "\n".join(imports_auto) + ("\n\n" if imports_auto else "")
        codigo_final = "\n".join([
            "# -*- coding: utf-8 -*-",
            "# ==============================================================================",
            "# SINTETIZADO VIA MEA Q-RAG + QUBO COMPOSITIONAL AST (ZERO-LLM)",
            f"# Solicitacao: {prompt}",
            f"# Blocos: {[b['id'] for b in escolhidos]}",
            "# ==============================================================================",
            bloco_imports + corpo,
            "",
            "if __name__ == '__main__':",
            "    print('[*] Modulo sintetizado e validado no Sandbox MEA!')",
        ])

        passou, erro_sb = self._testar_sandbox(self._criar_sonda_execucao(codigo_final))
        if not passou:
            curado, _, ok_cur, _ = self._surgeon_ast.curar_codigo_iterativo(codigo_final)
            if ok_cur:
                codigo_final = curado
                passou = True
            else:
                cod_imp = self._aprender_com_erro(erro_sb, codigo_final)
                if cod_imp:
                    ok_imp, _ = self._testar_sandbox(self._criar_sonda_execucao(cod_imp))
                    if ok_imp:
                        codigo_final = cod_imp
                        passou = True

        if not passou:
            return None

        top_sc = round(max(sc for _, sc in cands), 1)
        return {
            "codigo": codigo_final,
            "origem": f"QUBO Compositional AST ({[b['id'] for b in escolhidos]})",
            "score": top_sc,
        }

    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()
        p_chave = self._normalizar_prompt(prompt)
        nome_desejado = self._extrair_nome_funcao(prompt, default="")

        if p_chave in self.memoria_engramas:
            engrama = self.memoria_engramas[p_chave]
            cod_o1 = engrama["codigo"]
            if nome_desejado:
                cod_o1 = self._renomear_funcao_ast(cod_o1, nome_desejado)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "tipo": "codigo",
                "codigo": cod_o1,
                "origem": f"Memória Sináptica O(1) ({engrama['origem']})",
                "score": 100.0,
                "ms": ms,
                "o1": True,
            }

        resp_ia = self.ia.responder(prompt)
        score = resp_ia.get("score_qrag", 0.0)
        sintese = resp_ia.get("sintese", "")

        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "pipeline", "monte", "implemente", "escreva"
        ))

        if not quer_codigo:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            if score >= 45.0:
                return {"tipo": "conceito", "texto": sintese, "score": score, "ms": ms}
            return {"tipo": "ood", "texto": "??? [BLINDAGEM OOD]: Fora do cofre.", "score": score, "ms": ms}

        modulos_detectados = self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 2:
            eh_projeto = any(k in low for k in ("projeto", "modular", "multi-script", "multi script", "pacote", "separados", "entrypoint", "modulo", "módulo"))
            if eh_projeto:
                codigo = self.montar_projeto_multimodulo(prompt, modulos_detectados)
                origem_label = f"Multi-Script Project Assembler ({modulos_detectados})"
            else:
                codigo = self.montar_pipeline_multimodulo(prompt, modulos_detectados)
                origem_label = f"Pipeline Assembler ({modulos_detectados})"

            ms = round((time.perf_counter() - t0) * 1000, 2)
            self._consolidar_engrama(prompt, codigo, origem_label)
            return {
                "tipo": "codigo",
                "codigo": codigo,
                "origem": origem_label,
                "score": 99.0,
                "ms": ms,
            }

        cod_puro, origem_puro = self._sintetizar_funcao_pura_ast(prompt)
        if cod_puro:
            passou_puro, _ = self._testar_sandbox(cod_puro)
            if passou_puro:
                self.ia.reforcar(2.0)
                self._consolidar_engrama(prompt, cod_puro, origem_puro)
                ms = round((time.perf_counter() - t0) * 1000, 2)
                return {
                    "tipo": "codigo",
                    "codigo": cod_puro,
                    "origem": origem_puro,
                    "score": 99.5,
                    "ms": ms,
                }

        eng_flex, sim_flex = self._buscar_engrama_flexivel(prompt)
        if eng_flex is not None:
            cod_flex = eng_flex["codigo"]
            if nome_desejado:
                cod_flex = self._renomear_funcao_ast(cod_flex, nome_desejado)
            passou_flex, _ = self._testar_sandbox(cod_flex)
            if passou_flex:
                ms = round((time.perf_counter() - t0) * 1000, 2)
                return {
                    "tipo": "codigo",
                    "codigo": cod_flex,
                    "origem": f"Memória Episódica Flexível ({sim_flex*100:.0f}% | {eng_flex['origem']})",
                    "score": round(sim_flex * 100.0, 1),
                    "ms": ms,
                    "o1": True,
                }

        res_qubo = self._compor_via_qubo_ast(prompt)
        if res_qubo is not None:
            self.ia.reforcar(2.0)
            self._consolidar_engrama(prompt, res_qubo["codigo"], res_qubo["origem"])
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "tipo": "codigo",
                "codigo": res_qubo["codigo"],
                "origem": res_qubo["origem"],
                "score": res_qubo["score"],
                "ms": ms,
            }

        hits = self.ia.qrag.recall(prompt, top_k=30)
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
                if viz:
                    if _REGEX_CODE_LINE.search(viz):
                        candidato = limpar_snippet_copiavel(viz)
                    elif "|" in viz and "+" in viz:
                        candidato = self._extrair_tabela_ascii(viz)

            if not candidato:
                continue
            if "-->" in candidato:
                candidato = re.sub(r"\s*-->\s*", "  # -> ", candidato)

            try:
                tree_candidato = ast.parse(candidato)
            except SyntaxError:
                continue

            if termos_chave:
                simbolos_ast = {node.id.lower() for node in ast.walk(tree_candidato) if isinstance(node, ast.Name)}
                texto_candidato_low = candidato.lower()
                origem_low = (mod_origem + " " + chave_doc).lower()
                if not any(t in simbolos_ast or t in texto_candidato_low or t in origem_low for t in termos_chave):
                    self.ia.reforcar(-1.5)
                    continue

            imports_auto = self._resolver_imports_dinamicos(candidato, mod_origem)
            bloco_imports = "\n".join(imports_auto) + ("\n\n" if imports_auto else "")

            codigo_montado = "\n".join([
                "# -*- coding: utf-8 -*-",
                "# ==============================================================================",
                "# SCRIPT SINTETIZADO PELA MEA (AUTO-CURA & HEBBIANO V5)",
                f"# Solicitação: {prompt}",
                f"# Fonte Oficial: {chave_doc}",
                "# ==============================================================================",
                bloco_imports + candidato,
                "",
                "if __name__ == '__main__':",
                "    print('[*] Script validado no Sandbox com sucesso!')",
            ])

            codigo_teste = self._criar_sonda_execucao(codigo_montado)
            passou, erro_sandbox = self._testar_sandbox(codigo_teste)

            if not passou:
                codigo_curado = self._aprender_com_erro(erro_sandbox, codigo_montado)
                if codigo_curado:
                    passou_curado, _ = self._testar_sandbox(self._criar_sonda_execucao(codigo_curado))
                    if passou_curado:
                        codigo_montado = codigo_curado
                        passou = True

            if passou:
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

        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"tipo": "ood", "texto": "??? Nenhum candidato atingiu execu??o aut?noma.", "score": score, "ms": ms}


_CODER_SINGLETON = None
_SURGEON_SINGLETON = MEABugSurgeon()


def get_mea_coder() -> MEACodeArchitect:
    global _CODER_SINGLETON
    if _CODER_SINGLETON is None:
        ia = HybridEdgeAI()
        ia.ensinar("voc? ? mea, guardi? qu?ntica da arquitetura soberana edge ai zero llm")
        pydoc_dir = _ROOT_DIR / "meu_cofre_mea/pythonDoc"
        if pydoc_dir.exists():
            carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        _CODER_SINGLETON = MEACodeArchitect(ia)
    return _CODER_SINGLETON


def get_mea_reparador() -> MEABugSurgeon:
    return _SURGEON_SINGLETON

