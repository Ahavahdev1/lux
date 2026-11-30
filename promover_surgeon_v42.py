# -*- coding: utf-8 -*-
"""
Promoção Segura da v4.2 para Produção (mea/ast_coder.py)
Inclui preservação cirúrgica de linhas/comentários para arquivos grandes no Quantum Shell.
Backup já garantido em _backup_pre_v42/ast_coder.py.bak
"""

import ast
from pathlib import Path

ARQ_TARGET = Path("mea/ast_coder.py")
conteudo = ARQ_TARGET.read_text(encoding="utf-8-sig")

bloco_antigo = '''    def curar_linha_por_trace(self, codigo: str, trace: str, ln_err: int) -> tuple[str, str | None]:
        linhas = codigo.splitlines()
        if ln_err < 1 or ln_err > len(linhas):
            return codigo, None
        m_attr = re.search(r"AttributeError:.*has no attribute '([a-zA-Z0-9_]+)'", trace)
        if m_attr:
            err_attr = m_attr.group(1)
            certo_attr = self.mapa_metodos_semanticos.get(err_attr)
            if certo_attr:
                nova = re.sub(rf"\\.{re.escape(err_attr)}\\b", f".{certo_attr}", linhas[ln_err - 1])
                if nova != linhas[ln_err - 1]:
                    linhas[ln_err - 1] = nova
                    return "\\n".join(linhas), f"Linha {ln_err}: Corrigiu '.{err_attr}' -> '.{certo_attr}'"
        return codigo, None

    def curar_codigo_iterativo(self, codigo_quebrado: str, max_iter: int = 8, syntax_only: bool = False) -> tuple[str, list, bool, str]:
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
                break
            diags.append(d)
            atual = novo

        passou_f, msg_f, _, _, _ = self.executar_sandbox(atual, syntax_only=False)
        return atual, diags, passou_f, msg_f'''

bloco_novo = '''    @staticmethod
    def _unparse_preservando_header(tree: ast.AST, codigo_original: str) -> str:
        novo = ast.unparse(tree)
        if "# -*- coding: utf-8 -*-" in codigo_original.splitlines()[:2] and not novo.startswith("# -*- coding"):
            novo = "# -*- coding: utf-8 -*-\\n" + novo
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
                    if diag_st and nova_st != st and "\\n" not in nova_st:
                        linhas[ln_err - 1] = indent + nova_st
                        return "\\n".join(linhas), diag_st.replace("L1:", f"L{ln_err}:")
                except SyntaxError:
                    pass

            # Passo 2: Fallback em linha para metodos semanticos
            m_attr = re.search(r"AttributeError:.*has no attribute '([a-zA-Z0-9_]+)'", trace)
            if m_attr:
                err_attr = m_attr.group(1)
                certo_attr = self.mapa_metodos_semanticos.get(err_attr)
                if certo_attr:
                    nova = re.sub(rf"\\.{re.escape(err_attr)}\\b", f".{certo_attr}", linha_orig)
                    if nova != linha_orig:
                        linhas[ln_err - 1] = nova
                        return "\\n".join(linhas), f"Linha {ln_err}: Corrigiu '.{err_attr}' -> '.{certo_attr}'"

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
            frames = re.findall(r'File "([^"]+)", line (\\d+)', stderr)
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

        return resultado'''

if bloco_antigo in conteudo:
    novo_conteudo = conteudo.replace(bloco_antigo, bloco_novo)
    try:
        ast.parse(novo_conteudo)
        ARQ_TARGET.write_text(novo_conteudo, encoding="utf-8")
        print("✅ PROMOÇÃO CONCLUÍDA: mea/ast_coder.py atualizado para MEABugSurgeon v4.2 (Linha-Preservada + Transacional)!")
    except SyntaxError as e:
        print(f"❌ ERRO DE SINTAXE NA PROMOÇÃO: {e}")
else:
    print("⚠️ Bloco antigo não encontrado exatamente. Nenhuma alteração foi feita.")