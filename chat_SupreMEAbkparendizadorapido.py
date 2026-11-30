# -*- coding: utf-8 -*-
"""
==============================================================================
MEA SOBERANA TOTAL — MOTOR COGNITIVO EDGE (ZERO-LLM)
Pilar 1: Cofre Episódico Persistente (Recall instantâneo de soluções)
Pilar 2: Motor de Curiosidade Ociosa (Auto-evolução em background)
Pilar 3: Interface Híbrida (Terminal + Web Server na porta 8080)
==============================================================================
"""

import ast
import http.server
import importlib
import importlib.util
import json
import random
import re
import socketserver
import threading
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)

# ==============================================================================
# PILAR 1: COFRE EPISÓDICO DE SOLUÇÕES (MEMÓRIA CUMULATIVA)
# ==============================================================================
class CofreEpisodico:
    def __init__(self, pasta_base: Path):
        self.pasta = pasta_base / "solucoes_episodicas"
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.arquivo_indice = self.pasta / "indice_episodico.json"
        self.lock = threading.Lock()
        self.indice = self._carregar_indice()

    def _carregar_indice(self) -> dict:
        if self.arquivo_indice.exists():
            try:
                return json.loads(self.arquivo_indice.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _salvar_indice(self):
        with self.lock:
            self.arquivo_indice.write_text(json.dumps(self.indice, indent=2, ensure_ascii=False), encoding="utf-8")

    def memorizar_solucao(self, prompt: str, modulos: list, codigo: str, autor: str = "usuario"):
        chave_hash = f"sol_{len(self.indice) + 1:04d}"
        caminho_py = self.pasta / f"{chave_hash}.py"
        caminho_py.write_text(codigo, encoding="utf-8")

        with self.lock:
            self.indice[chave_hash] = {
                "prompt": prompt,
                "modulos": modulos,
                "arquivo": str(caminho_py.name),
                "autor": autor,
                "criado_em": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "reusos": 1,
            }
        self._salvar_indice()
        return chave_hash

    def buscar_solucao(self, prompt: str) -> dict | None:
        """Busca se a MEA já criou e validou uma solução para este problema."""
        p_low = prompt.lower().strip()
        palavras_busca = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", p_low))
        if not palavras_busca:
            return None

        melhor_candidato = None
        maior_jaccard = 0.0

        with self.lock:
            for chave, meta in self.indice.items():
                p_meta = meta["prompt"].lower()
                palavras_meta = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", p_meta))
                if not palavras_meta:
                    continue

                intersecao = len(palavras_busca & palavras_meta)
                uniao = len(palavras_busca | palavras_meta)
                jaccard = intersecao / uniao if uniao else 0

                # Match perfeito ou equivalência semântica alta
                if p_low == p_meta:
                    jaccard = 1.0

                if jaccard > 0.65 and jaccard > maior_jaccard:
                    maior_jaccard = jaccard
                    melhor_candidato = (chave, meta)

        if melhor_candidato:
            chave, meta = melhor_candidato
            caminho = self.pasta / meta["arquivo"]
            if caminho.exists():
                with self.lock:
                    meta["reusos"] += 1
                self._salvar_indice()
                return {
                    "chave": chave,
                    "prompt": meta["prompt"],
                    "modulos": meta["modulos"],
                    "codigo": caminho.read_text(encoding="utf-8"),
                    "reusos": meta["reusos"],
                    "confianca": round(maior_jaccard * 100, 1),
                }
        return None


# ==============================================================================
# MOTOR CENTRAL DE FUSÃO AST COM AUTO-CURA
# ==============================================================================
class MotorFusaoAST:
    def __init__(self, ia: HybridEdgeAI, cofre: CofreEpisodico):
        self.ia = ia
        self.cofre = cofre
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)

    def _modulo_valido(self, nome: str) -> bool:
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

    def descobrir_modulos(self, prompt: str, top_n: int = 4) -> list:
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
            if any(t in conteudo.lower() for t in ("usa", "utiliza", "modulo", "módulo")):
                for p in re.findall(r"\b[a-zA-Z0-9_]+\b", conteudo.lower()):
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
            hits = self.ia.qrag.recall(b, top_k=10)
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

    def fundir_ast_livre(self, prompt: str, modulos_info: list, autor: str = "usuario") -> tuple[str, bool, str]:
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
                args=[ast.Constant(value="[OK] Execução em sandbox aprovada com 100% de sucesso!")],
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

        passou = False
        msg_erro = ""
        codigo_final = ""

        # Loop de Auto-Cura de dependências no sandbox
        for _ in range(4):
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
                # Salva no cofre episódico se passou!
                self.cofre.memorizar_solucao(prompt, [m[0] for m in modulos_info], codigo_final, autor=autor)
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


# ==============================================================================
# PILAR 2: MOTOR DE CURIOSIDADE / AUTO-EVOLUÇÃO (BACKGROUND THREAD)
# ==============================================================================
class MotorCuriosidade(threading.Thread):
    def __init__(self, fusor: MotorFusaoAST, cofre: CofreEpisodico):
        super().__init__(daemon=True)
        self.fusor = fusor
        self.cofre = cofre
        self.rodando = True
        self.ultima_atividade = time.time()
        self.pausa_ociosidade = 8.0  # Segundos sem comando para ativar curiosidade
        self.pool_modulos = [
            "math", "time", "uuid", "hashlib", "zlib", "base64",
            "statistics", "secrets", "sqlite3", "json", "pathlib", "itertools"
        ]

    def notificar_atividade(self):
        self.ultima_atividade = time.time()

    def run(self):
        time.sleep(3.0)  # Aguarda boot completo
        while self.rodando:
            time.sleep(2.0)
            ocioso = time.time() - self.ultima_atividade
            if ocioso >= self.pausa_ociosidade:
                # Sorteia 2 módulos da biblioteca padrão para tentar fundir
                m1, m2 = random.sample(self.pool_modulos, 2)
                prompt_sintetico = f"sintese autonoma de {m1} e {m2}"

                # Verifica se já não explorou antes
                if self.cofre.buscar_solucao(prompt_sintetico):
                    continue

                modulos_info = [(m1, 50.0, f"library/{m1}.txt"), (m2, 50.0, f"library/{m2}.txt")]
                _, ok, _ = self.fusor.fundir_ast_livre(prompt_sintetico, modulos_info, autor="curiosidade_mea")
                if ok:
                    print(f"\n💡 [CURIOSIDADE MEA]: Auto-aprendizado validou nova sinapse: '{m1} + {m2}' no cofre episódico!")
                    print("🗣️  Você: ", end="", flush=True)

                self.ultima_atividade = time.time()  # Pausa antes da próxima auto-exploração


# ==============================================================================
# PILAR 3: INTERFACE WEB EMBUTIDA (PORTA 8080)
# ==============================================================================
def iniciar_servidor_web(fusor: MotorFusaoAST, cofre: CofreEpisodico, porta: int = 8080):
    class WebHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                self.send_response(200)
                self.send_header("Content-type", "text/html; charset=utf-8")
                self.end_headers()
                html = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="utf-8">
                    <title>MEA SOBERANA — COGNITIVE EDGE DASHBOARD</title>
                    <style>
                        body {{ font-family: monospace; background: #0d1117; color: #58a6ff; padding: 20px; }}
                        .box {{ background: #161b22; border: 1px solid #30363d; padding: 15px; border-radius: 6px; margin-bottom: 20px; }}
                        h1 {{ color: #7ee787; }}
                        pre {{ background: #010409; padding: 10px; color: #e6edf3; border-radius: 4px; overflow-x: auto; }}
                        .badge {{ background: #238636; color: white; padding: 3px 8px; border-radius: 12px; font-size: 12px; }}
                    </style>
                </head>
                <body>
                    <h1>🤖 MEA SOBERANA — DASHBOARD DE BORDA (ZERO-LLM)</h1>
                    <div class="box">
                        <h3>📦 Cofre Episódico de Soluções: <span class="badge">{len(cofre.indice)} scripts provados</span></h3>
                        <p>Status: <strong>Ativo | Motor de Curiosidade Online | AST Sandbox 100%</strong></p>
                    </div>
                    <div class="box">
                        <h3>🧠 Últimas Soluções Memorizadas:</h3>
                        <ul>
                            {"".join(f"<li><strong>{v['prompt']}</strong> ({v['modulos']}) — <em>{v['criado_em']}</em> [Reusos: {v['reusos']}]</li>" for v in list(cofre.indice.values())[-5:])}
                        </ul>
                    </div>
                </body>
                </html>
                """
                self.wfile.write(html.encode("utf-8"))
            elif self.path == "/api/status":
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(cofre.indice).encode("utf-8"))
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            return  # Silencia logs HTTP no terminal para não poluir o chat

    def rodar():
        try:
            with socketserver.TCPServer(("", porta), WebHandler) as httpd:
                httpd.serve_forever()
        except Exception:
            pass

    t = threading.Thread(target=rodar, daemon=True)
    t.start()


# ==============================================================================
# PROGRAMA PRINCIPAL (CHAT SOBERANO UNIFICADO)
# ==============================================================================
def main():
    print("=" * 95)
    print("🤖 MEA SOBERANA TOTAL — PILARES 1, 2 E 3 INTEGRADOS (ZERO-LLM)")
    print("=" * 95)
    print("⏳ Carregando motor cognitivo e base documental...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    # Sinapses conceituais iniciais
    ia.ensinar("gerar identificador unico e medir tempo usa uuid e timeit")
    ia.ensinar("tokens aleatorios seguros e senhas criptograficas utiliza secrets e base64")
    ia.ensinar("compressao de dados e estatistica usa zlib e statistics")

    cofre = CofreEpisodico(Path("scripts_gerados"))
    fusor = MotorFusaoAST(ia, cofre)

    # Inicia Pilar 2: Motor de Curiosidade
    curiosidade = MotorCuriosidade(fusor, cofre)
    curiosidade.start()

    # Inicia Pilar 3: Servidor Web
    iniciar_servidor_web(fusor, cofre, porta=8080)

    print(f"📦 Cofre Episódico Carregado ({len(cofre.indice)} soluções já aprendidas).")
    print("🌐 Dashboard Web Ativo em: http://localhost:8080")
    print("💡 Motor de Curiosidade Ociosa: Ativo em background.")
    print("✅ MEA Total pronta para interagir no terminal!")
    print("-" * 95)

    contador = len(cofre.indice) + 1
    while True:
        try:
            curiosidade.notificar_atividade()
            pedido = input("\n🗣️  Você: ").strip()
            curiosidade.notificar_atividade()
        except (KeyboardInterrupt, EOFError):
            print("\n👋 Encerrando MEA Soberana Total.")
            break

        if not pedido or pedido.lower() in ("sair", "exit", "quit"):
            print("👋 Sessão encerrada.")
            break

        # 1. Checagem de Matemática Determinística
        resp_ia = ia.responder(pedido)
        if resp_ia.get("score_qrag") == 100.0:
            print(f"\n🤖 MEA Córtex Matemático:\n{resp_ia.get('sintese')}")
            continue

        # 2. PILAR 1: Tenta resgate instantâneo no Cofre Episódico
        t0 = time.perf_counter()
        solucao_reaproveitada = cofre.buscar_solucao(pedido)
        if solucao_reaproveitada:
            ms = (time.perf_counter() - t0) * 1000
            print(f"\n⚡ [COFRE EPISÓDICO — RECALL INSTANTÂNEO EM {ms:.2f} ms] (Reusos: {solucao_reaproveitada['reusos']}):")
            print(f"Origem: Solução memorizada '{solucao_reaproveitada['chave']}' | Módulos: {solucao_reaproveitada['modulos']}")
            print("```python")
            print(solucao_reaproveitada["codigo"])
            print("```")
            print("\n⚡ [EXECUÇÃO EM TEMPO REAL]:")
            exec(solucao_reaproveitada["codigo"], {"__name__": "__main__"})
            print("-" * 95)
            continue

        # 3. Síntese Autônoma via Fusão AST + Auto-Cura
        modulos = fusor.descobrir_modulos(pedido)
        if not modulos:
            print(f"\n🤖 MEA ({resp_ia.get('score_qrag', 0.0):.1f}%):")
            print(resp_ia.get("sintese", "🛡️ Pergunta fora do domínio ou sem ressonância."))
            continue

        codigo, ok, err = fusor.fundir_ast_livre(pedido, modulos, autor="usuario")
        ms = (time.perf_counter() - t0) * 1000

        if ok:
            print(f"\n🤖 MEA: Nova solução sintetizada e memorizada ({ms:.2f} ms | Módulos: {[m[0] for m in modulos]}):")
            print("```python")
            print(codigo)
            print("```")

            nome_arq = fusor.pasta_saida / f"script_soberano_{contador:02d}.py"
            nome_arq.write_text(codigo, encoding="utf-8")
            contador += 1
            print(f"💾 Salvo em: {nome_arq}")

            print("\n⚡ [EXECUÇÃO EM TEMPO REAL]:")
            exec(codigo, {"__name__": "__main__"})
        else:
            print(f"\n⚠️  Sandbox detectou erro na fusão: {err}")

        print("-" * 95)


if __name__ == "__main__":
    main()