# -*- coding: utf-8 -*-
"""
==============================================================================
PROVA DE CONCEITO: CIRURGIÃO GLOBAL AST v3 (MULTI-BUG EM 1 CLIQUE)
Cura simultaneamente múltiplos bugs espalhados em arquivos grandes (>300 linhas)
PRESERVANDO 100% dos comentários e formatação original!
==============================================================================
"""

import ast
import builtins
import difflib
import importlib
import re
import sys
import time


class CirurgiaoGlobalMEAv3:
    def __init__(self):
        self.blacklist_mods = {"this", "antigravity", "idlelib", "turtle", "tkinter"}
        self.builtins_set = set(dir(builtins))

    # =========================================================================
    # PASSO 1: LOOP GLOBAL DE SINTAXE (LIMPA TODOS OS SYNTAX/INDENT ERRORS)
    # =========================================================================
    def _curar_sintaxe_global(self, codigo: str, max_iter: int = 10) -> tuple[str, list]:
        linhas = codigo.splitlines()
        diags = []

        for _ in range(max_iter):
            atual = "\n".join(linhas)
            try:
                compile(atual, "<mea_global>", "exec")
                return atual, diags
            except (SyntaxError, IndentationError) as se:
                ln_idx = (se.lineno or 1) - 1
                if ln_idx < 0 or ln_idx >= len(linhas):
                    break
                linha_orig = linhas[ln_idx]
                msg = (se.msg or "").lower()
                mudou = False

                # A. '}' solto dentro de f-string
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
                        diags.append(f"Linha {se.lineno}: Corrigiu '}}' solto em f-string")
                        mudou = True

                # B. Falta ':' no cabecalho
                elif "expected ':'" in msg or (
                    re.match(r"^\s*(def|class|if|elif|else|for|while|try|except|finally|with)\b", linha_orig)
                    and not linha_orig.split("#")[0].rstrip().endswith(":")
                ):
                    parte = linha_orig.split("#")[0].rstrip()
                    coment = (" #" + linha_orig.split("#", 1)[1]) if "#" in linha_orig else ""
                    linhas[ln_idx] = parte + ":" + coment
                    diags.append(f"Linha {se.lineno}: Adicionou ':' ausente")
                    mudou = True

                # C. '=' em vez de '==' dentro de if/elif/while
                elif "maybe you meant '=='" in msg or (
                    re.match(r"^\s*(?:if|elif|while)\b", linha_orig) and re.search(r"[^=!<>]=[^=]", linha_orig)
                ):
                    nova = re.sub(r"([^=!<>])=([^=])", r"\1==\2", linha_orig, count=1)
                    if nova != linha_orig:
                        linhas[ln_idx] = nova
                        diags.append(f"Linha {se.lineno}: Corrigiu '=' -> '=='")
                        mudou = True

                # D. Parenteses/Colchetes nao fechados
                elif "was never closed" in msg or "unmatched" in msg or "eof" in msg:
                    pares = {"(": ")", "[": "]", "{": "}"}
                    abertos = []
                    for ch in linha_orig.split("#")[0]:
                        if ch in pares: abertos.append(pares[ch])
                        elif ch in pares.values() and abertos and abertos[-1] == ch: abertos.pop()
                    if abertos:
                        linhas[ln_idx] = linha_orig.rstrip() + "".join(reversed(abertos))
                        diags.append(f"Linha {se.lineno}: Fechou '{''.join(reversed(abertos))}'")
                        mudou = True

                # E. IndentationError
                elif isinstance(se, IndentationError) or "indent" in msg:
                    prev = ln_idx - 1
                    while prev >= 0 and not linhas[prev].strip():
                        prev -= 1
                    if prev >= 0:
                        pi = len(linhas[prev]) - len(linhas[prev].lstrip(" "))
                        ni = " " * (pi + 4 if ("expected an indented block" in msg or linhas[prev].split("#")[0].rstrip().endswith(":")) else pi)
                        linhas[ln_idx] = ni + linhas[ln_idx].lstrip(" \t")
                        diags.append(f"Linha {se.lineno}: Ajustou indentacao")
                        mudou = True

                # F. Texto solto/corrompido
                if not mudou:
                    st = linha_orig.strip()
                    if st and not re.search(r"[=(){}\[\]:]", st) and len(st.split()) >= 3:
                        ind = linha_orig[:len(linha_orig) - len(linha_orig.lstrip())]
                        linhas[ln_idx] = f"{ind}# [MEA-Cura: texto isolado] {st}"
                        diags.append(f"Linha {se.lineno}: Isolou texto invalido")
                        mudou = True

                if not mudou:
                    break

        return "\n".join(linhas), diags

    # =========================================================================
    # PASSO 2: VARREDURA ESTÁTICA GLOBAL DE SÍMBOLOS & TYPOS NA AST COMPLETA
    # =========================================================================
    def _varredura_estatica_global(self, codigo: str) -> tuple[str, list]:
        linhas = codigo.splitlines()
        diags = []

        try:
            tree = ast.parse(codigo)
        except SyntaxError:
            return codigo, diags

        # 1. Coleta todos os simbolos definidos no arquivo inteiro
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

        # 2. Encontra TODOS os simbolos usados que NAO existem (NameError latentes!)
        faltantes = []
        vistos = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                if n.id not in definidos:
                    chave = (n.id, n.lineno)
                    if chave not in vistos:
                        vistos.add(chave)
                        faltantes.append((n.id, n.lineno))

        imports_a_adicionar = []

        for simb, ln in sorted(faltantes, key=lambda x: x[1]):
            # 2A. E typo de variavel/funcao existente no arquivo?
            parecidos = difflib.get_close_matches(simb, list(definidos - self.builtins_set), n=1, cutoff=0.72)
            if parecidos:
                certo = parecidos[0]
                ln_idx = ln - 1
                nova = re.sub(rf"\b{re.escape(simb)}\b", certo, linhas[ln_idx])
                if nova != linhas[ln_idx]:
                    linhas[ln_idx] = nova
                    diags.append(f"Linha {ln}: Corrigiu typo '{simb}' -> '{certo}'")
                continue

            # 2B. E um modulo da biblioteca padrao usado sem import?
            if simb not in self.blacklist_mods and simb not in imports_a_adicionar:
                try:
                    importlib.import_module(simb)
                    imports_a_adicionar.append(simb)
                except Exception:
                    pass

        # Insere imports faltantes logo apos cabecalho/docstring sem destruir comentarios!
        if imports_a_adicionar:
            pos_insert = 0
            for idx, l in enumerate(linhas[:10]):
                if l.startswith("#") or l.strip().startswith(('"""', "'''")):
                    pos_insert = idx + 1
            for mod in reversed(imports_a_adicionar):
                linhas.insert(pos_insert, f"import {mod}")
                diags.append(f"Topo: Injetou 'import {mod}' ausente")

        return "\n".join(linhas), diags

    def curar_tudo_em_um_passo(self, codigo: str) -> tuple[str, list, bool]:
        # Fase 1: Limpa TODOS os SyntaxErrors do arquivo inteiro
        cod_s, diags_s = self._curar_sintaxe_global(codigo)
        # Fase 2: Varre TODA a AST e corrige todos os typos e imports de uma vez
        cod_g, diags_g = self._varredura_estatica_global(cod_s)

        todos_diags = diags_s + diags_g
        try:
            compile(cod_g, "<mea_final>", "exec")
            return cod_g, todos_diags, True
        except Exception:
            return cod_g, todos_diags, False


def testar_multi_bug_300_linhas():
    print("=" * 90)
    print("🧪 TESTE MULTI-BUG EM 1 CLIQUE (ARQUIVO DE 300 LINHAS COM 6 BUGS ESPALHADOS)")
    print("=" * 90)

    # Monta um arquivo de ~300 linhas com comentarios preservados e 6 bugs espalhados!
    linhas = [
        "# -*- coding: utf-8 -*-",
        "# Comentario importante do sistema (NAO pode ser apagado!)",
        "def gerar_token()",  # <-- BUG 1 (linha 3): falta ':'
        "    return secrets.token_hex(8)",  # <-- BUG 2 (linha 4): falta 'import secrets'
        "",
    ]
    # Preenche linhas 6..289 com codigo normal + comentarios
    for i in range(6, 290):
        if i % 50 == 0:
            linhas.append(f"# Secao {i}: comentario preservado")
        else:
            linhas.append(f"passo_{i} = {i}")

    linhas.extend([
        "aprovamento = 100.0",
        "if aprovamento = 100.0:",  # <-- BUG 3 (linha 291): '=' em vez de '=='
        '    print(f"Relatorio: {aproveitamento}% concluido!}")',  # <-- BUG 4 e 5 (linha 292): typo + '}' solto
        'if aproveitamento == 100.0:',  # <-- BUG 6 (linha 293): segundo typo igual!
        '    print("CERTIFICADO OK! Token:", gerar_token())',
    ])

    codigo_quebrado = "\n".join(linhas)
    print(f"📄 Arquivo gerado com {len(linhas)} linhas e 6 bugs espalhados (linhas 3, 4, 291, 292 e 293).\n")

    cirurgiao = CirurgiaoGlobalMEAv3()
    t0 = time.perf_counter()
    cod_curado, diags, ok = cirurgiao.curar_tudo_em_um_passo(codigo_quebrado)
    ms = (time.perf_counter() - t0) * 1000

    print(f"⚡ Tempo total da Cirurgia Global: {ms:.2f} ms")
    print(f"🔧 Total de correcoes aplicadas de uma vez: {len(diags)}")
    for d in diags:
        print(f"   ✅ {d}")

    comentarios_preservados = "# Comentario importante do sistema" in cod_curado and "# Secao 100: comentario preservado" in cod_curado
    print(f"\n🛡️ Comentarios originais 100% preservados?: {comentarios_preservados}")
    print(f"🧪 Compilacao final validada?: {ok}")

    if ok:
        print("\n⚡ EXECUTANDO O ARQUIVO DE 294 LINHAS CURADO:")
        exec(cod_curado, {"__name__": "__main__"})
        print("\n🎯 SUCESSO TOTAL: TODOS OS 6 BUGS CURADOS EM 1 UNICA PASSADA!")


if __name__ == "__main__":
    testar_multi_bug_300_linhas()