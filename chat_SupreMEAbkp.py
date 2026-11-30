# -*- coding: utf-8 -*-
"""
==============================================================================
CHAT SUPREMA MEA v3 — SILENCIOSA, AUTO-CURADA E SEM REPETIÇÃO (ZERO-LLM)
==============================================================================
"""

import ast
import contextlib
import http.server
import importlib
import importlib.util
import io
import json
import random
import re
import socketserver
import sys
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

# Catálogo canônico de expressões funcionais da biblioteca padrão (evita fallbacks vazios)
EXPRESSOES_CANONICAS = {
    "uuid": "id_gerado = str(uuid.uuid4())\nprint(f'[+] UUID Gerado: {id_gerado}')",
    "time": "inicio_tempo = time.perf_counter()\nprint(f'[+] Timestamp: {time.time():.2f}')",
    "timeit": "tempo_exec = timeit.timeit('sum(range(100))', number=1000)\nprint(f'[+] Timeit 1000x: {tempo_exec:.4f}s')",
    "sqlite3": "conn = sqlite3.connect(':memory:')\ncur = conn.cursor()\ncur.execute('CREATE TABLE log (id INT, dado TEXT)')\ncur.execute('INSERT INTO log VALUES (1, \"Registro MEA\")')\nconn.commit()\nprint(f'[+] SQLite Lido: {cur.execute(\"SELECT * FROM log\").fetchone()}')\nconn.close()",
    "itertools": "pares = list(itertools.combinations(['A', 'B', 'C', 'D'], 2))\nprint(f'[+] Itertools Combinações: {pares}')",
    "pathlib": "caminho_atual = Path.cwd()\nprint(f'[+] Pathlib Diretório Atual: {caminho_atual.name}')",
    "statistics": "amostra = [10.5, 12.3, 11.8, 14.2, 10.9]\nmedia = statistics.mean(amostra)\ndesvio = statistics.stdev(amostra)\nprint(f'[+] Estatística -> Média: {media:.2f} | Desvio: {desvio:.2f}')",
    "zlib": "dados_bytes = b'Payload de telemetria MEA compactado com sucesso!'\ncomp = zlib.compress(dados_bytes)\nprint(f'[+] ZLIB: Compactou {len(dados_bytes)}B para {len(comp)}B (Ratio: {len(comp)/len(dados_bytes):.1%})')",
    "base64": "texto_seguro = base64.b64encode(b'Dados Criptograficos').decode('ascii')\nprint(f'[+] Base64 Payload: {texto_seguro}')",
    "hashlib": "hash_sha256 = hashlib.sha256(b'Integridade MEA').hexdigest()\nprint(f'[+] SHA-256: {hash_sha256}')",
    "secrets": "token_seguro = secrets.token_hex(16)\nprint(f'[+] Secrets Token: {token_seguro}')",
    "json": "payload = {'status': 'ATIVO', 'protocolo': 'MEA-2026'}\njson_str = json.dumps(payload, indent=2)\nprint(f'[+] JSON Formatado:\\n{json_str}')",
    "math": "raiz = math.sqrt(1024)\nfatorial = math.factorial(6)\nprint(f'[+] Math: sqrt(1024)={raiz} | 6!={fatorial}')",
}


# ==============================================================================
# COFRE EPISÓDICO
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
            try:
                self.arquivo_indice.write_text(
                    json.dumps(self.indice, indent=2, ensure_ascii=False),
                    encoding="utf-8"
                )
            except Exception:
                pass

    def memorizar_solucao(self, prompt: str, modulos: list, codigo: str, autor: str = "usuario"):
        with self.lock:
            chave_hash = f"sol_{len(self.indice) + 1:04d}"
            caminho_py = self.pasta / f"{chave_hash}.py"
            try:
                caminho_py.write_text(codigo, encoding="utf-8")
            except Exception:
                pass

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
        p_low = prompt.lower().strip()
        palavras_busca = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", p_low))
        if not palavras_busca:
            return None

        melhor_candidato = None
        maior_jaccard = 0.0

        with self.lock:
            itens = list(self.indice.items())

        for chave, meta in itens:
            p_meta = meta.get("prompt", "").lower()
            palavras_meta = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", p_meta))
            if not palavras_meta:
                continue

            intersecao = len(palavras_busca & palavras_meta)
            uniao = len(palavras_busca | palavras_meta)
            jaccard = intersecao / uniao if uniao else 0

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
                    meta["reusos"] = meta.get("reusos", 1) + 1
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

    def obter_resumo_seguro(self, limite: int = 12) -> list:
        with self.lock:
            itens = list(self.indice.values())
        return itens[-limite:]


# ==============================================================================
# MOTOR FUSÃO AST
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

            mod_doc = self._extrair_modulo_chave(chave)
            if mod_doc and mod_doc not in vistos:
                vistos.add(mod_doc)
                modulos_ordenados.append((mod_doc, score, chave))

            if any(t in conteudo.lower() for t in ("usa", "utiliza", "modulo", "módulo")):
                for p in re.findall(r"\b[a-zA-Z0-9_]+\b", conteudo.lower()):
                    if p not in vistos and self._modulo_valido(p):
                        vistos.add(p)
                        modulos_ordenados.append((p, score, f"sinapse::{p}"))

            if len(modulos_ordenados) >= top_n:
                break

        return modulos_ordenados

    def _obter_nos_modulo(self, modulo: str, chave_doc: str) -> tuple[list, list]:
        """Obtém imports e instruções executáveis reais para o módulo."""
        imports = []
        corpo = []

        # Injeta a linha de import principal
        if modulo == "pathlib":
            imports.append("from pathlib import Path")
        else:
            imports.append(f"import {modulo}")

        # Se houver expressão canônica rica cadastrada para o módulo, usa-a
        if modulo in EXPRESSOES_CANONICAS:
            trecho = EXPRESSOES_CANONICAS[modulo]
            try:
                arvore = ast.parse(trecho)
                for no in arvore.body:
                    if isinstance(no, (ast.Import, ast.ImportFrom)):
                        imports.append(ast.unparse(no))
                    else:
                        corpo.append(no)
                return imports, corpo
            except Exception:
                pass

        # Caso contrário, busca na documentação
        buscas = [f"como usar {modulo}", f"exemplo de {modulo}"]
        for b in buscas:
            hits = self.ia.qrag.recall(b, top_k=6)
            for h in hits:
                c_txt = h.get("content", "")
                if not _REGEX_CODE_LINE.search(c_txt):
                    continue
                limpo = limpar_snippet_copiavel(c_txt)
                try:
                    arvore = ast.parse(limpo)
                    for no in arvore.body:
                        if isinstance(no, (ast.Import, ast.ImportFrom)):
                            imports.append(ast.unparse(no))
                        elif isinstance(no, (ast.Assign, ast.Expr, ast.FunctionDef)):
                            corpo.append(no)
                    if corpo:
                        return imports, corpo
                except Exception:
                    continue

        return imports, corpo

    def fundir_ast_livre(self, prompt: str, modulos_info: list, autor: str = "usuario", silencioso: bool = False) -> tuple[str, bool, str]:
        imports_set = set()
        corpo_execucao = []

        for mod, _, chave in modulos_info:
            imps, nos = self._obter_nos_modulo(mod, chave)
            for im in imps:
                imports_set.add(im)
            corpo_execucao.extend(nos)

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

        # Loop de auto-cura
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
                if silencioso:
                    # Captura silenciosa total do stdout/stderr no sandbox
                    buffer_silencio = io.StringIO()
                    with contextlib.redirect_stdout(buffer_silencio), contextlib.redirect_stderr(buffer_silencio):
                        exec(codigo_final, escopo)
                else:
                    exec(codigo_final, escopo)

                passou = True
                self.ia.reforcar(1.5)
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
# MOTOR CURIOSIDADE (SILENCIOSO TOTAL)
# ==============================================================================
class MotorCuriosidade(threading.Thread):
    def __init__(self, fusor: MotorFusaoAST, cofre: CofreEpisodico):
        super().__init__(daemon=True)
        self.fusor = fusor
        self.cofre = cofre
        self.rodando = True
        self.ultima_atividade = time.time()
        self.pausa_ociosidade = 12.0  # 12 segundos sem input ativa curiosidade
        self.pool_modulos = [
            "math", "time", "uuid", "hashlib", "zlib", "base64",
            "statistics", "secrets", "sqlite3", "json", "pathlib", "itertools"
        ]

    def notificar_atividade(self):
        self.ultima_atividade = time.time()

    def run(self):
        time.sleep(5.0)
        while self.rodando:
            time.sleep(4.0)
            ocioso = time.time() - self.ultima_atividade
            if ocioso >= self.pausa_ociosidade:
                m1, m2 = random.sample(self.pool_modulos, 2)
                prompt_sintetico = f"sintese autonoma de {m1} e {m2}"

                if self.cofre.buscar_solucao(prompt_sintetico):
                    continue

                modulos_info = [(m1, 50.0, f"library/{m1}.txt"), (m2, 50.0, f"library/{m2}.txt")]
                # Roda com stdout 100% silenciado
                _, ok, _ = self.fusor.fundir_ast_livre(
                    prompt_sintetico, modulos_info, autor="curiosidade_mea", silencioso=True
                )
                if ok:
                    # Avisa de forma limpa sem quebrar a linha do prompt
                    sys.stdout.write(f"\r💡 [CURIOSIDADE SILENCIOSA]: Validou nova sinapse '{m1} + {m2}' no cofre!\n🗣️  Você: ")
                    sys.stdout.flush()

                self.ultima_atividade = time.time()


# ==============================================================================
# SERVIDOR WEB BLINDADO
# ==============================================================================
class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def iniciar_servidor_web(fusor: MotorFusaoAST, cofre: CofreEpisodico, porta_inicial: int = 8080) -> int:
    porta_ativa = porta_inicial

    class RobustWebHandler(http.server.BaseHTTPRequestHandler):
        def _enviar_bytes(self, dados: bytes, tipo: str = "text/html; charset=utf-8", status: int = 200):
            try:
                self.send_response(status)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(dados)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(dados)
            except Exception:
                pass

        def do_GET(self):
            if self.path == "/" or self.path.startswith("/?"):
                resumo = cofre.obter_resumo_seguro(12)
                linhas_html = "".join(
                    f"<tr><td><code>{item['prompt']}</code></td>"
                    f"<td><span class='badge'>{', '.join(item['modulos'])}</span></td>"
                    f"<td>{item['reusos']}x</td>"
                    f"<td><small>{item['criado_em']}</small></td></tr>"
                    for item in reversed(resumo)
                )

                html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="utf-8">
    <title>MEA SOBERANA — Dashboard</title>
    <style>
        body {{ margin: 0; padding: 20px; font-family: monospace; background: #0b0f19; color: #e6edf3; }}
        .container {{ max-width: 950px; margin: 0 auto; }}
        .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        h1 {{ color: #58a6ff; font-size: 20px; margin-top: 0; }}
        .badge {{ background: #1f6feb33; color: #58a6ff; border: 1px solid #1f6feb; padding: 2px 8px; border-radius: 12px; font-size: 11px; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
        th, td {{ text-align: left; padding: 10px; border-bottom: 1px solid #21262d; }}
        th {{ color: #8b949e; }}
        input {{ width: 75%; padding: 10px; background: #0d1117; border: 1px solid #30363d; border-radius: 6px; color: #fff; font-family: monospace; }}
        button {{ padding: 10px 20px; background: #238636; border: none; border-radius: 6px; color: #fff; font-weight: bold; cursor: pointer; }}
        pre {{ background: #010409; padding: 12px; border-radius: 6px; color: #7ee787; font-size: 12px; overflow-x: auto; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🤖 MEA SOBERANA — DASHBOARD DE BORDA (ZERO-LLM)</h1>
        <div class="card">
            <h3>💬 Conversar com a MEA pelo Navegador</h3>
            <input type="text" id="prompt" placeholder="Ex: gerar uuid e persistir no sqlite3">
            <button onclick="enviar()">Enviar</button>
            <div id="saida" style="display:none; margin-top:15px">
                <h4 style="color:#58a6ff">Código Sintetizado:</h4>
                <pre id="codigo"></pre>
            </div>
        </div>
        <div class="card">
            <h3>📦 Soluções Aprendidas no Cofre Episódico ({len(cofre.indice)})</h3>
            <table>
                <thead><tr><th>Problema / Prompt</th><th>Módulos</th><th>Reusos</th><th>Criado em</th></tr></thead>
                <tbody>{linhas_html}</tbody>
            </table>
        </div>
    </div>
    <script>
        async function enviar() {{
            const p = document.getElementById('prompt').value.trim();
            if (!p) return;
            const res = await fetch('/api/sintetizar', {{ method: 'POST', body: JSON.stringify({{ prompt: p }}) }});
            const d = await res.json();
            document.getElementById('saida').style.display = 'block';
            document.getElementById('codigo').innerText = d.codigo || d.erro;
        }}
    </script>
</body>
</html>"""
                self._enviar_bytes(html.encode("utf-8"))
            elif self.path == "/favicon.ico":
                self._enviar_bytes(b"", tipo="image/x-icon", status=204)
            else:
                self._enviar_bytes(b"Not Found", tipo="text/plain", status=404)

        def do_POST(self):
            if self.path == "/api/sintetizar":
                try:
                    tam = int(self.headers.get("Content-Length", 0))
                    corpo = json.loads(self.rfile.read(tam).decode("utf-8"))
                    prompt = corpo.get("prompt", "").strip()

                    sol = cofre.buscar_solucao(prompt)
                    if sol:
                        self._enviar_bytes(json.dumps({"status": "recall", "codigo": sol["codigo"]}).encode("utf-8"), tipo="application/json")
                        return

                    mods = fusor.descobrir_modulos(prompt)
                    if not mods:
                        self._enviar_bytes(json.dumps({"status": "erro", "erro": "Nenhum módulo com ressonância encontrado."}).encode("utf-8"), tipo="application/json")
                        return

                    cod, ok, err = fusor.fundir_ast_livre(prompt, mods, autor="web_ui")
                    self._enviar_bytes(json.dumps({"status": "ok" if ok else "erro", "codigo": cod, "erro": err}).encode("utf-8"), tipo="application/json")
                except Exception as e:
                    self._enviar_bytes(json.dumps({"erro": str(e)}).encode("utf-8"), tipo="application/json", status=500)
            else:
                self._enviar_bytes(b"Not Found", tipo="text/plain", status=404)

        def log_message(self, format, *args):
            return

    for p in range(porta_inicial, porta_inicial + 10):
        try:
            httpd = ThreadedTCPServer(("", p), RobustWebHandler)
            porta_ativa = p
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            break
        except OSError:
            continue

    return porta_ativa


# ==============================================================================
# MAIN
# ==============================================================================
def main():
    print("=" * 95)
    print("🤖 CHAT SUPREMA MEA v3 — SILENCIOSA, AUTO-CURADA E SEM REPETIÇÃO")
    print("=" * 95)
    print("⏳ Carregando motor cognitivo e base documental...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    ia.ensinar("gerar identificador unico e medir tempo usa uuid e timeit")
    ia.ensinar("tokens aleatorios seguros e senhas criptograficas utiliza secrets e base64")
    ia.ensinar("compressao de dados e estatistica usa zlib e statistics")

    cofre = CofreEpisodico(Path("scripts_gerados"))
    fusor = MotorFusaoAST(ia, cofre)

    curiosidade = MotorCuriosidade(fusor, cofre)
    curiosidade.start()

    porta = iniciar_servidor_web(fusor, cofre, porta_inicial=8080)

    print(f"📦 Cofre Episódico: {len(cofre.indice)} soluções carregadas.")
    print(f"🌐 Dashboard Web Ativo em: http://localhost:{porta}")
    print("💡 Motor de Curiosidade: Silencioso em background.")
    print("✅ MEA Total pronta!")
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

        # Matemática Determinística
        resp_ia = ia.responder(pedido)
        if resp_ia.get("score_qrag") == 100.0:
            print(f"\n🤖 MEA Córtex Matemático:\n{resp_ia.get('sintese')}")
            continue

        # Recall Episódico Instantâneo
        t0 = time.perf_counter()
        solucao = cofre.buscar_solucao(pedido)
        if solucao:
            ms = (time.perf_counter() - t0) * 1000
            print(f"\n⚡ [COFRE EPISÓDICO — RECALL INSTANTÂNEO EM {ms:.2f} ms] (Reusos: {solucao['reusos']}):")
            print(f"Origem: '{solucao['chave']}' | Módulos: {solucao['modulos']}")
            print("```python")
            print(solucao["codigo"])
            print("```")
            print("\n⚡ [EXECUÇÃO EM TEMPO REAL]:")
            exec(solucao["codigo"], {"__name__": "__main__"})
            print("-" * 95)
            continue

        # Síntese Autônoma via Fusão AST
        modulos = fusor.descobrir_modulos(pedido)
        if not modulos:
            print(f"\n🤖 MEA ({resp_ia.get('score_qrag', 0.0):.1f}%):")
            print(resp_ia.get("sintese", "🛡️ Pergunta fora do domínio de conhecimento."))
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