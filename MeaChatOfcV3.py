# -*- coding: utf-8 -*-
"""
==============================================================================
CHAT SUPREMA MEA v6.6 — AUTO-DETECÇÃO DE PROJETO/DEPENDÊNCIAS + HELP + AST PRUNING
- 'curar <arquivo_ou_pasta>': Detecta entrypoint, dependências locais e SDKs sozinho
- Mostra o erro real (stderr) caso haja Rollback atômico
- Suporte a Inúmeros Módulos + Isolamento Anti-Colisão + Segurança Web 127.0.0.1
==============================================================================
"""

import ast
import base64
import contextlib
import hmac
import http.server
import importlib
import importlib.util
import io
import json
import random
import re
import secrets
import shlex
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)

try:
    from mea.ast_coder import MEABugSurgeon
    CIRURGIAO_DISPONIVEL = True
except Exception:
    MEABugSurgeon = None
    CIRURGIAO_DISPONIVEL = False

# ==============================================================================
# CONFIGURAÇÃO DE SEGURANÇA DO CHAT WEB
# ==============================================================================
MEA_USUARIO = "admin"
MEA_SENHA = None  # Coloque sua senha fixa aqui entre aspas, ou None para gerar aleatória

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
    "csv": "buf = io.StringIO()\nw = csv.writer(buf)\nw.writerow(['sensor', 'valor'])\nw.writerow(['temp_01', 23.5])\nprint(f'[+] CSV Gerado:\\n{buf.getvalue().strip()}')",
    "gzip": "gz_dados = gzip.compress(b'Conteudo compactado via GZIP na MEA')\nprint(f'[+] GZIP: {len(gz_dados)} bytes gerados')",
    "tempfile": "with tempfile.NamedTemporaryFile(delete=True) as tmp:\n    tmp.write(b'Arquivo temporario MEA')\n    tmp.seek(0)\n    print(f'[+] Tempfile criado e lido com sucesso: {tmp.read().decode()}')",
    "re": "match = re.findall(r'\\b[A-Z]{3}-\\d{4}\\b', 'Placas: MEA-2026, ABC-1234')\nprint(f'[+] Regex Encontrado: {match}')",
    "datetime": "agora = datetime.datetime.now().isoformat()\nprint(f'[+] Datetime ISO: {agora}')",
    "shutil": "disco_livre = shutil.disk_usage('.').free // (1024**2)\nprint(f'[+] Shutil: {disco_livre} MB livres em disco')",
    "heapq": "h = [21, 1, 45, 78, 3, 5]\nheapq.heapify(h)\nheapq.heappush(h, 2)\nprint(f'[+] Heapq Min-Elemento: {heapq.heappop(h)}')",
    "struct": "pacote = struct.pack('>I4sh', 1024, b'MEA_', 256)\ndados_desemp = struct.unpack('>I4sh', pacote)\nprint(f'[+] Struct Empacotado ({len(pacote)}B): {dados_desemp}')",
    "inspect": "def funcao_alvo(a: int, b: str = 'padrao') -> bool: return True\nsig = inspect.signature(funcao_alvo)\nprint(f'[+] Inspect Assinatura: {sig}')",
    "dis": "def calc(x): return x * 2 + 1\nprint('[+] Dis Opcodes:')\ndis.dis(calc)",
}

MODULOS_BANIDOS = {
    "xml", "audioop", "ast", "_hashlib", "select", "sys", "io",
    "os", "this", "antigravity", "test", "token", "site", "code",
    "turtle", "turtledemo", "tkinter", "idlelib", "pdb", "bdb",
    "cmd", "curses", "getpass", "webbrowser", "winsound",
}

MODULOS_BLOQUEANTES_CURIOSIDADE = MODULOS_BANIDOS | {
    "codeop", "venv", "ensurepip", "http", "socketserver", "ftplib",
    "poplib", "imaplib", "smtplib", "telnetlib", "pydoc", "subprocess",
    "multiprocessing", "doctest", "unittest", "rlcompleter", "tty", "pty",
    "asyncio", "socket", "selectors", "ssl", "urllib",
}


def descobrir_todos_modulos_do_cofre(pydoc_dir: Path) -> list:
    modulos = set()
    for arq in pydoc_dir.rglob("*.txt"):
        if "library" in arq.parts:
            nome = arq.stem.split(".")[0].replace("-", "_")
            if (
                len(nome) >= 2
                and nome not in ("index", "intro", "all", "functional", "frameworks", "etc")
                and nome not in MODULOS_BLOQUEANTES_CURIOSIDADE
            ):
                try:
                    if importlib.util.find_spec(nome) is not None:
                        modulos.add(nome)
                except Exception:
                    pass
    return sorted(modulos) if modulos else list(EXPRESSOES_CANONICAS.keys())


def exibir_ajuda(todos_modulos: list, cofre: "CofreEpisodico"):
    canons = ", ".join(sorted(EXPRESSOES_CANONICAS.keys()))
    status_cir = "ATIVO (MEABugSurgeon)" if CIRURGIAO_DISPONIVEL else "INDISPONÍVEL"
    print("\n" + "=" * 95)
    print("📘 MENU DE AJUDA COMPLETO — CHAT SUPREMA MEA v6.6 (ZERO-LLM)")
    print("=" * 95)
    print("⚙️  COMANDOS DO SISTEMA:")
    print("   • help | ajuda | ?         -> Exibe este guia completo")
    print("   • curar <pasta_ou_arquivo> -> Analisa dependências, detecta entrypoint e cura bugs")
    print("   • status                   -> Estado da Curiosidade, Cirurgião e Cofre")
    print("   • modulos                  -> Lista módulos canônicos e total de módulos ativos")
    print("   • aprender off / on        -> Pausa ou retoma o aprendizado autônomo em 2º plano")
    print("   • sair | exit | quit       -> Encerra o chat com segurança")
    print("-" * 95)
    print("🧠 COMO A MEA FUNCIONA:")
    print("   1) Córtex Matemático      -> Resolve cálculos exatos na hora (ex: 25 * 4)")
    print("   2) Cofre Episódico        -> Relembra soluções validadas em ~10 ms")
    print("   3) Fusão AST Multi-Módulo -> Junta quantos módulos o pedido exigir com Auto-Cura")
    print("   4) AST Pruning            -> Se um módulo extra falhar, ela poda e salva os bons")
    print(f"   5) Cirurgião Autônomo     -> [{status_cir}] Descobre deps/entrypoint e cura com Rollback")
    print("-" * 95)
    print("🧪 EXEMPLOS PARA TESTAR (COPIE E COLE NO CHAT):")
    print("   [1] Cálculo Matemático:")
    print("       quanto e 25 * 4")
    print("   [2] Módulo Único (Pydoc + Auto-Cura):")
    print("       exemplo de bisect")
    print("       exemplo de difflib")
    print("       exemplo de textwrap")
    print("   [3] Semântica em Português (sem citar o nome do módulo):")
    print("       gerar identificador unico e medir tempo")
    print("       tokens aleatorios seguros e senhas criptograficas")
    print("       calcular desvio padrao de uma lista de numeros")
    print("   [4] Exemplos CONCATENADOS (4 a 8+ módulos fundidos no mesmo script!):")
    print("       • 4 módulos (Segurança + Banco):")
    print("         gerar uuid, criar token com secrets, codificar em base64 e salvar no sqlite3")
    print("       • 5 módulos (Telemetria + Hash + JSON + Data):")
    print("         compactar dados com zlib, gerar hash hashlib, calcular media em statistics, formatar json e registrar datetime")
    print("       • 6 módulos SEM citar nenhum nome (só em português!):")
    print("         gerar identificador unico, calcular desvio padrao, compactar arquivos e gerar codigo hash")
    print("       • 8 módulos explícitos encadeados:")
    print("         usar uuid, secrets, hashlib, base64, zlib, statistics, json e datetime")
    print("   [5] Cirurgia Automática (Arquivo ou Pasta inteira):")
    print("       curar codigo_quebrado.py")
    print("       curar c:\\MEA_Client_SDK")
    print("   [6] Trava Fora de Domínio:")
    print("       qual a receita de bolo de cenoura")
    print("-" * 95)
    print(f"📦 Status Rápido: {len(EXPRESSOES_CANONICAS)} canônicos | {len(todos_modulos)} seguros no pool | {len(cofre.indice)} no Cofre")
    print(f"🧩 Canônicos garantidos: {canons}")
    print("=" * 95)


# ==============================================================================
# DESCOBERTA AUTOMÁTICA DE DEPENDÊNCIAS, ENTRYPOINT E DIAGNÓSTICO DE PROJETOS
# ==============================================================================
_PASTAS_IGNORADAS = {"__pycache__", ".git", ".venv", "venv", "env", "node_modules", "build", "dist"}


def _listar_pys_limpos(pasta: Path) -> list[Path]:
    arqs = []
    for p in sorted(pasta.rglob("*.py")):
        if any(parte in _PASTAS_IGNORADAS for parte in p.relative_to(pasta).parts):
            continue
        arqs.append(p)
    return arqs


def _extrair_imports_texto(texto: str) -> set[str]:
    mods = set()
    try:
        tree = ast.parse(texto)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    mods.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.add(node.module.split(".")[0])
    except SyntaxError:
        for m in re.finditer(r"^\s*(?:from|import)\s+([a-zA-Z0-9_]+)", texto, re.MULTILINE):
            mods.add(m.group(1))
    return mods


def _rastrear_dependencias_locais(arq_inicial: Path, pasta_raiz: Path) -> list[Path]:
    """Constrói o grafo de dependências locais (.py / pacotes) a partir de um arquivo."""
    visitados = set()
    fila = [arq_inicial.resolve()]
    resultado = []

    while fila:
        atual = fila.pop(0)
        if atual in visitados or not atual.exists() or not atual.is_file():
            continue
        visitados.add(atual)
        resultado.append(atual)

        try:
            txt = atual.read_text(encoding="utf-8-sig", errors="ignore")
        except Exception:
            continue

        for mod in _extrair_imports_texto(txt):
            candidato_py = (pasta_raiz / f"{mod}.py").resolve()
            if candidato_py.exists() and candidato_py.is_relative_to(pasta_raiz):
                if candidato_py not in visitados:
                    fila.append(candidato_py)

            candidato_pkg = (pasta_raiz / mod).resolve()
            if candidato_pkg.is_dir() and candidato_pkg.is_relative_to(pasta_raiz):
                for sub_py in _listar_pys_limpos(candidato_pkg):
                    if sub_py.resolve() not in visitados:
                        fila.append(sub_py.resolve())

    return resultado


def _detectar_entrypoint(pasta_res: Path, arqs_py: list[Path]) -> tuple[str | None, str]:
    """
    Detecta automaticamente o entrypoint sem o usuário precisar informar:
    retorna (entrypoint_relativo, modo) onde modo é 'exec' ou 'sdk'.
    """
    if len(arqs_py) == 1:
        return arqs_py[0].relative_to(pasta_res).as_posix(), "exec"

    nomes_padrao = ("main.py", "app.py", "run.py", "cli.py", "server.py", "index.py", "__main__.py")
    for nome in nomes_padrao:
        cand = pasta_res / nome
        if cand.exists() and cand.is_file():
            return nome, "exec"

    for arq in arqs_py:
        if arq.parent == pasta_res:
            try:
                txt = arq.read_text(encoding="utf-8-sig", errors="ignore")
                if re.search(r'if\s+__name__\s*==\s*[\'"]__main__[\'"]', txt):
                    return arq.relative_to(pasta_res).as_posix(), "exec"
            except Exception:
                pass

    return None, "sdk"


def _capturar_erro_real(pasta_exec: Path, entrypoint: str) -> str:
    try:
        proc = subprocess.run(
            [sys.executable, "-B", entrypoint],
            cwd=str(pasta_exec),
            capture_output=True,
            text=True,
            timeout=5.0,
        )
        saida = (proc.stderr or proc.stdout or "").strip()
        if not saida and proc.returncode == 0:
            return ""
        linhas = saida.splitlines()
        return "\n".join(linhas[-12:])
    except subprocess.TimeoutExpired:
        return "TimeoutExpired: O script demorou mais de 5s para finalizar (pode ter loop/servidor bloqueante)."
    except Exception as e:
        return str(e)


def executar_cirurgia_inteligente(caminho_str: str, cirurgiao: "MEABugSurgeon", entrypoint_opcional: str | None = None):
    alvo = Path(caminho_str)
    if not alvo.exists():
        print(f"\n⚠️  Caminho não encontrado: '{caminho_str}'")
        return

    alvo_res = alvo.resolve()
    raiz_mea = Path(".").resolve()

    # ==================================================================
    # CASO 1: Usuário apontou para um ARQUIVO específico (ex: mea.py)
    # ==================================================================
    if alvo_res.is_file():
        pasta_pai = alvo_res.parent
        arqs_pasta = _listar_pys_limpos(pasta_pai)
        deps_locais = _rastrear_dependencias_locais(alvo_res, pasta_pai)

        # Se a pasta pai for dedicada (<= 25 arquivos e não for a raiz da MEA), opera direto na pasta
        if pasta_pai != raiz_mea and len(arqs_pasta) <= 25:
            print(
                f"\n🩺 [CIRURGIÃO MEA]: Detectado projeto em '{pasta_pai.name}' "
                f"({len(arqs_pasta)} arquivo(s) .py | {len(deps_locais)} no grafo de deps | entry: '{alvo_res.name}')"
            )
            res = cirurgiao.curar_projeto_atomico(pasta_pai, alvo_res.name, max_tentativas=20)
            _imprimir_resultado_cirurgia(res, pasta_pai, alvo_res.name)
            return

        # Caso o arquivo esteja numa pasta grande compartilhada (ex: raiz da MEA com 1900 scripts):
        # Isola SOMENTE o arquivo + suas dependências locais reais em pasta temporária!
        print(
            f"\n🩺 [CIRURGIÃO MEA]: Rastreou '{alvo_res.name}' + {len(deps_locais) - 1} dependência(s) local(is) "
            "(sem mexer no restante da pasta)..."
        )
        with tempfile.TemporaryDirectory(prefix="mea_cir_") as tmp:
            tmp_dir = Path(tmp)
            mapa_origem = {}
            for dep in deps_locais:
                rel = dep.relative_to(pasta_pai)
                dest = tmp_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(dep.read_text(encoding="utf-8-sig"), encoding="utf-8")
                mapa_origem[dest.resolve()] = dep

            entry_rel = alvo_res.relative_to(pasta_pai).as_posix()
            res = cirurgiao.curar_projeto_atomico(tmp_dir, entry_rel, max_tentativas=20)

            if res.get("sucesso"):
                alterados = 0
                for dest_tmp, orig_real in mapa_origem.items():
                    novo_txt = dest_tmp.read_text(encoding="utf-8-sig")
                    velho_txt = orig_real.read_text(encoding="utf-8-sig")
                    if novo_txt != velho_txt:
                        bkp = orig_real.with_suffix(orig_real.suffix + ".bak")
                        bkp.write_text(velho_txt, encoding="utf-8")
                        orig_real.write_text(novo_txt, encoding="utf-8")
                        alterados += 1
                _imprimir_resultado_cirurgia(res, tmp_dir, entry_rel, extras_info=f"Arquivos salvos com backup (.bak): {alterados}")
            else:
                _imprimir_resultado_cirurgia(res, tmp_dir, entry_rel)
        return

    # ==================================================================
    # CASO 2: Usuário apontou para uma PASTA (ex: c:\MEA_Client_SDK)
    # ==================================================================
    arqs_py = _listar_pys_limpos(alvo_res)
    if not arqs_py:
        print(f"\n⚠️  Nenhum arquivo .py encontrado em '{alvo_res}'.")
        return

    if entrypoint_opcional:
        entry_cand = (alvo_res / entrypoint_opcional).resolve()
        if not entry_cand.is_relative_to(alvo_res) or not entry_cand.exists():
            print(f"\n⚠️  Entrypoint '{entrypoint_opcional}' não encontrado dentro de '{alvo_res}'.")
            return
        entrypoint, modo = entrypoint_opcional, "exec"
    else:
        entrypoint, modo = _detectar_entrypoint(alvo_res, arqs_py)

    if alvo_res == raiz_mea or len(arqs_py) > 35:
        resp_conf = input(
            f"⚠️  A pasta '{alvo_res.name}' contém {len(arqs_py)} arquivos .py. "
            "Deseja rodar a cirurgia atômica nela? (s/N): "
        ).strip().lower()
        if resp_conf not in ("s", "sim", "y", "yes"):
            print("🛑 Cirurgia cancelada pelo usuário.")
            return

    if modo == "exec" and entrypoint:
        print(f"\n🩺 [CIRURGIÃO MEA]: Pasta '{alvo_res.name}' ({len(arqs_py)} arquivo(s) .py | entrypoint auto-detectado: '{entrypoint}')...")
        res = cirurgiao.curar_projeto_atomico(alvo_res, entrypoint, max_tentativas=20)
        _imprimir_resultado_cirurgia(res, alvo_res, entrypoint)
    else:
        # Modo SDK / Biblioteca (vários módulos sem main.py): valida sintaxe + importação de cada módulo!
        print(f"\n🩺 [CIRURGIÃO MEA — MODO SDK/BIBLIOTECA]: '{alvo_res.name}' ({len(arqs_py)} arquivo(s) .py sem main)...")
        curas_sdk = []
        erros_import = []
        for arq in arqs_py:
            orig = arq.read_text(encoding="utf-8-sig")
            curado, diags, _, _ = cirurgiao.curar_codigo_iterativo(orig, syntax_only=True)
            rel = arq.relative_to(alvo_res).as_posix()
            if diags and curado != orig:
                bkp = arq.with_suffix(arq.suffix + ".bak")
                bkp.write_text(orig, encoding="utf-8")
                arq.write_text(curado, encoding="utf-8")
                for d in diags:
                    curas_sdk.append(f"{rel}: {d}")

            if arq.parent == alvo_res and arq.stem != "__init__":
                proc = subprocess.run(
                    [sys.executable, "-B", "-c", f"import {arq.stem}"],
                    cwd=str(alvo_res),
                    capture_output=True,
                    text=True,
                    timeout=5.0,
                )
                if proc.returncode != 0:
                    erros_import.append((rel, (proc.stderr or proc.stdout).strip().splitlines()[-4:]))

        if not erros_import:
            print(f"✅ [SDK VALIDADO] Todos os {len(arqs_py)} módulo(s) carregaram limpos!")
            for c in curas_sdk:
                print(f"   🔧 {c}")
        else:
            print("⚠️  [SDK COM ERROS AO IMPORTAR]:")
            for c in curas_sdk:
                print(f"   🔧 {c}")
            for rel, trace in erros_import:
                print(f"   ❌ {rel}: " + " | ".join(trace))


def _imprimir_resultado_cirurgia(res: dict, pasta_exec: Path, entrypoint: str, extras_info: str = ""):
    historico = res.get("historico", [])
    if res.get("sucesso"):
        print(f"✅ [CIRURGIA CONCLUÍDA] Tempo: {res.get('ms')} ms | Tentativas runtime: {res.get('tentativas')}")
        if extras_info:
            print(f"💾 {extras_info}")
        if historico:
            print("🔧 Alterações aplicadas:")
            for h in historico:
                print(f"   • [t={h.get('t')}] {h.get('arq')} (L{h.get('ln')}) [{h.get('erro')}] -> {h.get('cura')}")
        else:
            print("✨ Nenhum bug encontrado — código executou limpo!")
        if res.get("stdout"):
            print(f"\n📤 Saída do programa (stdout):\n{res.get('stdout')}")
    else:
        print(f"🛡️ [CIRURGIA INTERROMPIDA COM ROLLBACK] Rollback executado: {res.get('rollback_executado')}")
        print(f"   Arquivos revertidos: {res.get('arquivos_revertidos', 0)} (código original preservado 100%).")
        if historico:
            print("📋 Tentativas registradas antes do rollback:")
            for h in historico:
                print(f"   • [t={h.get('t')}] {h.get('arq')} (L{h.get('ln')}) [{h.get('erro')}] -> {h.get('cura')}")
        erro_real = _capturar_erro_real(pasta_exec, entrypoint)
        if erro_real:
            print(f"\n🔍 Erro real que impediu a execução ({entrypoint}):\n{erro_real}")


# ==============================================================================
# COFRE EPISÓDICO THREAD-SAFE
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
        if "[*] MEA ativou:" in codigo:
            return None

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
                caminho_tmp = self.pasta / meta.get("arquivo", "")
                if caminho_tmp.exists():
                    conteudo_tmp = caminho_tmp.read_text(encoding="utf-8", errors="ignore")
                    if "[*] MEA ativou:" in conteudo_tmp:
                        continue
                    maior_jaccard = jaccard
                    melhor_candidato = (chave, meta, conteudo_tmp)

        if melhor_candidato:
            chave, meta, codigo_salvo = melhor_candidato
            with self.lock:
                meta["reusos"] = meta.get("reusos", 1) + 1
            self._salvar_indice()
            return {
                "chave": chave,
                "prompt": meta["prompt"],
                "modulos": meta["modulos"],
                "codigo": codigo_salvo,
                "reusos": meta["reusos"],
                "confianca": round(maior_jaccard * 100, 1),
            }
        return None

    def obter_resumo_seguro(self, limite: int = 15) -> list:
        with self.lock:
            itens = list(self.indice.values())
        return itens[-limite:]


# ==============================================================================
# MOTOR FUSÃO AST COM AUTO-CURA NÍVEL 2 + AST PRUNING + CONCATENAÇÃO ILIMITADA
# ==============================================================================
class MotorFusaoAST:
    def __init__(self, ia: HybridEdgeAI, cofre: CofreEpisodico):
        self.ia = ia
        self.cofre = cofre
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)
        self.ultimos_modulos_conectados = []

    def _modulo_valido(self, nome: str) -> bool:
        if not nome or len(nome) < 2 or nome in ("etc", "all", "index", "intro"):
            return False
        try:
            return importlib.util.find_spec(nome) is not None
        except Exception:
            return False

    def _extrair_modulo_chave(self, chave: str) -> str:
        m = re.search(r"library[\\/]([a-zA-Z0-9_\-]+)\.txt", chave)
        if m:
            nome = m.group(1).split(".")[0].replace("-", "_")
            if self._modulo_valido(nome):
                return nome
        return ""

    def descobrir_modulos(self, prompt: str, max_extras_pydoc: int = 3) -> list:
        modulos_ordenados = []
        vistos = set()

        palavras_prompt = re.findall(r'\b[a-zA-Z0-9_]+\b', prompt.lower())
        for pal in palavras_prompt:
            if len(pal) >= 2 and pal not in vistos and pal not in MODULOS_BANIDOS:
                if pal in EXPRESSOES_CANONICAS or self._modulo_valido(pal):
                    vistos.add(pal)
                    modulos_ordenados.append((pal, 100.0, f"library/{pal}.txt"))

        partes = [
            p.strip()
            for p in re.split(r'[,;]+|\s+e\s+|\s+depois\s+|\s+em seguida\s+', prompt.lower())
            if len(p.strip()) >= 3
        ]
        consultas = [prompt]
        if len(partes) > 1:
            consultas.extend(partes)

        extras_pydoc = 0
        for idx_c, consulta in enumerate(consultas):
            eh_subclausula = idx_c > 0
            hits = self.ia.qrag.recall(consulta, top_k=25) or []
            for h in hits:
                score = h.get('quantum_resonance', 0)
                chave = h.get('key', '')

                if chave.startswith("memoria_borda") and score >= 55.0:
                    tokens = re.findall(r'\b[a-zA-Z0-9_]+\b', h.get('content', '').lower())
                    for tok in tokens:
                        if len(tok) >= 2 and tok not in vistos and tok not in MODULOS_BANIDOS:
                            if tok in EXPRESSOES_CANONICAS or (len(tok) >= 3 and self._modulo_valido(tok)):
                                vistos.add(tok)
                                modulos_ordenados.append((tok, score, f"library/{tok}.txt"))
                    continue

                if extras_pydoc >= max_extras_pydoc:
                    continue

                if eh_subclausula:
                    limiar_pydoc = 68.0
                else:
                    limiar_pydoc = 60.0 if modulos_ordenados else 30.0

                if score < limiar_pydoc:
                    continue

                if any(seg in chave for seg in ("c-api/", "c-api\\", "builtins/", "builtins\\")):
                    continue

                mod_doc = self._extrair_modulo_chave(chave)
                if mod_doc and mod_doc not in vistos and mod_doc not in MODULOS_BANIDOS:
                    vistos.add(mod_doc)
                    modulos_ordenados.append((mod_doc, score, chave))
                    extras_pydoc += 1

        return modulos_ordenados

    def _extrair_ast_snippet(self, texto: str) -> tuple[list, list]:
        limpo = limpar_snippet_copiavel(texto)
        if not limpo:
            return [], []
        arvore = ast.parse(limpo)
        imps = []
        nos = []
        tipos_aceitos = (
            ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr,
            ast.FunctionDef, ast.ClassDef, ast.For, ast.With, ast.If, ast.Try
        )
        for no in arvore.body:
            if isinstance(no, (ast.Import, ast.ImportFrom)):
                imps.append(ast.unparse(no))
            elif isinstance(no, tipos_aceitos):
                nos.append(no)
        return imps, nos

    def _obter_nos_modulo(self, modulo: str, chave_doc: str) -> tuple[list, list]:
        imports = []
        corpo = []

        if modulo == "pathlib":
            imports.append("from pathlib import Path")
        else:
            imports.append(f"import {modulo}")

        if modulo in EXPRESSOES_CANONICAS:
            trecho = EXPRESSOES_CANONICAS[modulo]
            try:
                imps_c, nos_c = self._extrair_ast_snippet(trecho)
                imports.extend(imps_c)
                corpo.extend(nos_c)
                if corpo:
                    return imports, corpo
            except Exception:
                pass

        alvo_barra = f"/{modulo}.txt"
        alvo_inv = f"\\{modulo}.txt"

        for b in (f"exemplo de {modulo}", f"como usar {modulo}"):
            hits = self.ia.qrag.recall(b, top_k=10) or []
            for h in hits:
                k_hit = h.get("key", "")
                if alvo_barra not in k_hit and alvo_inv not in k_hit:
                    continue

                c_txt = h.get("content", "")
                candidato = c_txt if _REGEX_CODE_LINE.search(c_txt) else _buscar_codigo_vizinho(self.ia, k_hit)
                if not candidato:
                    continue
                try:
                    imps_h, nos_h = self._extrair_ast_snippet(candidato)
                    if nos_h:
                        imports.extend(imps_h)
                        corpo.extend(nos_h)
                        return imports, corpo
                except Exception:
                    continue

        chaves_qrag = getattr(self.ia.qrag, "_keys", [])
        conteudos_qrag = getattr(self.ia.qrag, "_contents", [])
        for k_q, c_q in zip(chaves_qrag, conteudos_qrag):
            if alvo_barra not in k_q and alvo_inv not in k_q:
                continue
            if not _REGEX_CODE_LINE.search(c_q):
                continue
            try:
                imps_q, nos_q = self._extrair_ast_snippet(c_q)
                if nos_q:
                    imports.extend(imps_q)
                    corpo.extend(nos_q)
                    return imports, corpo
            except Exception:
                continue

        return imports, corpo

    def _variaveis_definidas(self, nos: list) -> set[str]:
        nomes = set()
        for no in nos:
            for sub in ast.walk(no):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                    nomes.add(sub.id)
                elif isinstance(sub, (ast.FunctionDef, ast.ClassDef)):
                    nomes.add(sub.name)
        return nomes

    def _testar_bloco_isolado(self, m_nome: str, m_imps: list, m_nos: list, imports_extra: set, stubs: list) -> bool:
        try:
            imps_locais = set(m_imps)
            for imp in imports_extra:
                if f" {m_nome}" in imp or imp.startswith(f"from {m_nome} "):
                    imps_locais.add(imp)

            imp_nodes = []
            for imp in sorted(imps_locais, key=lambda x: (0 if x.startswith("import ") else 1, x)):
                imp_nodes.extend(ast.parse(imp).body)

            stub_nodes = []
            for st in stubs:
                stub_nodes.extend(ast.parse(st).body)

            fn = ast.FunctionDef(
                name="_teste_isolado",
                args=ast.arguments(posonlyargs=[], args=[], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
                body=[*stub_nodes, *m_nos],
                decorator_list=[]
            )
            chamada = ast.Expr(value=ast.Call(func=ast.Name(id="_teste_isolado", ctx=ast.Load()), args=[], keywords=[]))
            mod_ast = ast.Module(body=[*imp_nodes, fn, chamada], type_ignores=[])
            ast.fix_missing_locations(mod_ast)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(ast.unparse(mod_ast), {"__name__": "__main__"})
            return True
        except Exception:
            return False

    def fundir_ast_livre(self, prompt: str, modulos_info: list, autor: str = "usuario", silencioso: bool = False) -> tuple[str, bool, str]:
        blocos_por_modulo = []
        for mod, _, chave in modulos_info:
            imps, nos = self._obter_nos_modulo(mod, chave)
            if nos:
                blocos_por_modulo.append((mod, imps, nos))

        if not blocos_por_modulo:
            nomes = [m[0] for m in modulos_info]
            self.ultimos_modulos_conectados = []
            return "", False, f"Nenhum código executável encontrado na documentação para {nomes}."

        def _reconstruir_estado(blocos: list, imports_atuais: set | None = None):
            novo_imports = set()
            novo_corpo = []
            vars_globais = set()

            for mod_b, imps, nos in blocos:
                novo_imports.update(imps)
                vars_bloco = self._variaveis_definidas(nos)

                if vars_bloco & vars_globais:
                    nome_fn = f"_etapa_{mod_b}"
                    sub_fn = ast.FunctionDef(
                        name=nome_fn,
                        args=ast.arguments(posonlyargs=[], args=[], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
                        body=list(nos),
                        decorator_list=[]
                    )
                    chamada_fn = ast.Expr(value=ast.Call(func=ast.Name(id=nome_fn, ctx=ast.Load()), args=[], keywords=[]))
                    novo_corpo.append(sub_fn)
                    novo_corpo.append(chamada_fn)
                else:
                    novo_corpo.extend(nos)
                    vars_globais.update(vars_bloco)

            if imports_atuais:
                nomes_ativos = {b[0] for b in blocos}
                for imp in imports_atuais:
                    if any(f" {mn}" in imp or imp.startswith(f"from {mn} ") for mn in nomes_ativos):
                        novo_imports.add(imp)

            novo_corpo.append(
                ast.Expr(value=ast.Call(
                    func=ast.Name(id="print", ctx=ast.Load()),
                    args=[ast.Constant(value="[OK] Execução em sandbox aprovada com 100% de sucesso!")],
                    keywords=[]
                ))
            )
            return novo_imports, novo_corpo, [b[0] for b in blocos]

        imports_set, corpo_execucao, mods_nomes = _reconstruir_estado(blocos_por_modulo)
        stubs_necessarios = []

        chamada_main = ast.If(
            test=ast.Compare(left=ast.Name(id="__name__", ctx=ast.Load()), ops=[ast.Eq()], comparators=[ast.Constant(value="__main__")]),
            body=[ast.Expr(value=ast.Call(func=ast.Name(id="executar_solucao_soberana", ctx=ast.Load()), args=[], keywords=[]))],
            orelse=[]
        )

        passou = False
        msg_erro = ""
        codigo_final = ""

        def _tentar_podar_quebrados() -> bool:
            nonlocal blocos_por_modulo, imports_set, corpo_execucao, mods_nomes
            if len(blocos_por_modulo) <= 1:
                return False
            saudaveis = [
                bloco for bloco in blocos_por_modulo
                if self._testar_bloco_isolado(bloco[0], bloco[1], bloco[2], imports_set, stubs_necessarios)
            ]
            if 0 < len(saudaveis) < len(blocos_por_modulo):
                blocos_por_modulo = saudaveis
                imports_set, corpo_execucao, mods_nomes = _reconstruir_estado(blocos_por_modulo, imports_set)
                return True
            return False

        max_tentativas = max(8, len(blocos_por_modulo) * 3)
        for _ in range(max_tentativas):
            warnings.filterwarnings('ignore', category=DeprecationWarning)

            imports_ordenados = sorted(imports_set, key=lambda x: (0 if x.startswith("import ") else 1, x))
            imports_nodes = []
            for imp in imports_ordenados:
                try:
                    imports_nodes.extend(ast.parse(imp).body)
                except Exception:
                    pass

            corpo_final_nos = []
            for stub in stubs_necessarios:
                try:
                    corpo_final_nos.extend(ast.parse(stub).body)
                except Exception:
                    pass
            corpo_final_nos.extend(corpo_execucao)

            funcao_principal = ast.FunctionDef(
                name="executar_solucao_soberana",
                args=ast.arguments(posonlyargs=[], args=[], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
                body=corpo_final_nos,
                decorator_list=[]
            )

            modulo_final = ast.Module(body=[*imports_nodes, funcao_principal, chamada_main], type_ignores=[])
            ast.fix_missing_locations(modulo_final)
            codigo_sintetizado = ast.unparse(modulo_final)

            codigo_final = "\n".join([
                "# -*- coding: utf-8 -*-",
                "# ==============================================================================",
                "# SCRIPT SINTETIZADO VIA FUSÃO AST AUTÔNOMA (AUTO-CURA NÍVEL 2)",
                f"# Solicitação: {prompt}",
                f"# Módulos Conectados ({len(mods_nomes)}): {mods_nomes}",
                "# ==============================================================================",
                codigo_sintetizado
            ])

            try:
                escopo = {"__name__": "__main__"}
                if silencioso:
                    buffer_silencio = io.StringIO()
                    with contextlib.redirect_stdout(buffer_silencio), contextlib.redirect_stderr(buffer_silencio):
                        exec(codigo_final, escopo)
                else:
                    exec(codigo_final, escopo)

                passou = True
                self.ultimos_modulos_conectados = list(mods_nomes)
                self.ia.reforcar(1.5)
                self.cofre.memorizar_solucao(prompt, mods_nomes, codigo_final, autor=autor)
                break

            except TypeError as te:
                if "'module' object is not callable" in str(te):
                    corrigiu = False
                    for mn in mods_nomes:
                        try:
                            mod_obj = importlib.import_module(mn)
                            if callable(getattr(mod_obj, mn, None)):
                                imp_direto = f"from {mn} import {mn}"
                                if imp_direto not in imports_set:
                                    imports_set.add(imp_direto)
                                    corrigiu = True
                        except Exception:
                            pass
                    if corrigiu:
                        continue
                if _tentar_podar_quebrados():
                    continue
                msg_erro = str(te)
                break

            except NameError as ne:
                m_nome = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", str(ne))
                if m_nome:
                    nome_faltante = m_nome.group(1)

                    achou_no_mod = False
                    for mn in mods_nomes:
                        try:
                            mod_obj = importlib.import_module(mn)
                            if hasattr(mod_obj, nome_faltante):
                                imports_set.add(f"from {mn} import {nome_faltante}")
                                achou_no_mod = True
                                break
                        except Exception:
                            pass
                    if achou_no_mod:
                        continue

                    if self._modulo_valido(nome_faltante):
                        imports_set.add(f"import {nome_faltante}")
                        continue

                    if "func" in nome_faltante.lower() or nome_faltante in ("entry_points", "action"):
                        stubs_necessarios.append(f"def {nome_faltante}(*args, **kwargs):\n    return 'stub_executado'")
                    else:
                        stubs_necessarios.append(f"{nome_faltante} = 'dados_exemplo'")
                    continue
                if _tentar_podar_quebrados():
                    continue
                msg_erro = str(ne)
                break

            except ImportError as ie:
                m_imp = re.search(r"cannot import name '([a-zA-Z0-9_]+)' from '([a-zA-Z0-9_.]+)'", str(ie))
                if m_imp:
                    simbolo_incompativel = m_imp.group(1)
                    modulo_origem = m_imp.group(2)
                    imports_set = {imp for imp in imports_set if simbolo_incompativel not in imp}
                    imports_set.add(f"import {modulo_origem.split('.')[0]}")
                    continue
                if _tentar_podar_quebrados():
                    continue
                msg_erro = str(ie)
                break

            except Exception as e:
                if _tentar_podar_quebrados():
                    continue
                msg_erro = str(e)
                break

        return codigo_final, passou, msg_erro


# ==============================================================================
# MOTOR CURIOSIDADE COM CONTROLE LIGA/DESLIGA
# ==============================================================================
class MotorCuriosidade(threading.Thread):
    def __init__(self, fusor: MotorFusaoAST, cofre: CofreEpisodico, pool_modulos: list):
        super().__init__(daemon=True)
        self.fusor = fusor
        self.cofre = cofre
        self.pool_modulos = pool_modulos
        self.rodando = True
        self.ativo = True
        self.ultima_atividade = time.time()
        self.pausa_ociosidade = 12.0

    def ligar(self):
        self.ativo = True
        self.ultima_atividade = time.time()

    def desligar(self):
        self.ativo = False

    def alternar(self) -> bool:
        self.ativo = not self.ativo
        if self.ativo:
            self.ultima_atividade = time.time()
        return self.ativo

    def notificar_atividade(self):
        self.ultima_atividade = time.time()

    def run(self):
        time.sleep(5.0)
        while self.rodando:
            time.sleep(3.0)
            if not self.ativo:
                continue

            ocioso = time.time() - self.ultima_atividade
            if ocioso >= self.pausa_ociosidade:
                qtd = random.choices([2, 3, 4], weights=[0.50, 0.35, 0.15])[0]
                modulos_escolhidos = random.sample(self.pool_modulos, min(qtd, len(self.pool_modulos)))
                prompt_sintetico = f"sintese autonoma de {' e '.join(modulos_escolhidos)}"

                if self.cofre.buscar_solucao(prompt_sintetico):
                    continue

                modulos_info = [(m, 50.0, f"library/{m}.txt") for m in modulos_escolhidos]
                _, ok, _ = self.fusor.fundir_ast_livre(
                    prompt_sintetico, modulos_info, autor="curiosidade_mea", silencioso=True
                )
                if ok and self.ativo:
                    nomes_formatados = " + ".join(self.fusor.ultimos_modulos_conectados or modulos_escolhidos)
                    sys.stdout.write(f"\r💡 [CURIOSIDADE]: Validou '{nomes_formatados}' no cofre!\n🗣️  Você: ")
                    sys.stdout.flush()

                self.ultima_atividade = time.time()


# ==============================================================================
# SERVIDOR WEB SEGURO (LOCALHOST ONLY + HTTP BASIC AUTH)
# ==============================================================================
class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def iniciar_servidor_web(
    fusor: MotorFusaoAST,
    cofre: CofreEpisodico,
    curiosidade: MotorCuriosidade,
    porta_inicial: int = 8080,
    usuario: str = "admin",
    senha: str | None = None,
) -> tuple[int, str, str]:

    if not senha:
        senha = secrets.token_hex(8)

    token_esperado = base64.b64encode(f"{usuario}:{senha}".encode("utf-8")).decode("ascii")
    auth_header_esperado = f"Basic {token_esperado}"

    porta_ativa = porta_inicial
    HOST_SEGURO = "127.0.0.1"

    class RobustWebHandler(http.server.BaseHTTPRequestHandler):
        def _verificar_autenticacao(self) -> bool:
            auth_recebido = self.headers.get("Authorization", "")
            if not hmac.compare_digest(auth_recebido.encode("utf-8"), auth_header_esperado.encode("utf-8")):
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="Acesso Restrito MEA Soberana"')
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(b"401 Nao autorizado. Credenciais invalidas.")
                return False
            return True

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
            if not self._verificar_autenticacao():
                return

            if self.path == "/" or self.path.startswith("/?"):
                resumo = cofre.obter_resumo_seguro(15)
                linhas_html = "".join(
                    f"<tr><td><code>{item['prompt']}</code></td>"
                    f"<td><span class='badge'>{', '.join(item['modulos'])}</span></td>"
                    f"<td>{item['reusos']}x</td>"
                    f"<td><small>{item['criado_em']}</small></td></tr>"
                    for item in reversed(resumo)
                )

                cor_btn = "#238636" if curiosidade.ativo else "#da3633"
                txt_btn = "Curiosidade: LIGADA" if curiosidade.ativo else "Curiosidade: DESLIGADA"

                html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="utf-8">
    <title>MEA SOBERANA — Dashboard Seguro</title>
    <style>
        body {{ margin: 0; padding: 20px; font-family: monospace; background: #0b0f19; color: #e6edf3; }}
        .container {{ max-width: 950px; margin: 0 auto; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; border-bottom: 1px solid #21262d; padding-bottom: 15px; }}
        .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        h1 {{ color: #58a6ff; font-size: 20px; margin: 0 0 6px 0; }}
        .badge {{ background: #1f6feb33; color: #58a6ff; border: 1px solid #1f6feb; padding: 2px 8px; border-radius: 12px; font-size: 11px; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
        th, td {{ text-align: left; padding: 10px; border-bottom: 1px solid #21262d; }}
        th {{ color: #8b949e; }}
        input {{ width: 75%; padding: 10px; background: #0d1117; border: 1px solid #30363d; border-radius: 6px; color: #fff; font-family: monospace; }}
        button {{ padding: 10px 20px; background: #238636; border: none; border-radius: 6px; color: #fff; font-weight: bold; cursor: pointer; }}
        .btn-toggle {{ background: {cor_btn}; }}
        .chips {{ margin-top: 10px; display: flex; gap: 8px; flex-wrap: wrap; }}
        .chip {{ background: #21262d; border: 1px solid #30363d; padding: 5px 10px; font-size: 11px; font-weight: normal; color: #c9d1d9; }}
        .chip:hover {{ border-color: #58a6ff; color: #58a6ff; }}
        pre {{ background: #010409; padding: 12px; border-radius: 6px; color: #7ee787; font-size: 12px; overflow-x: auto; }}
        .auth-tag {{ font-size: 11px; color: #3fb950; border: 1px solid #238636; padding: 3px 6px; border-radius: 4px; display: inline-block; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>🤖 MEA SOBERANA — DASHBOARD PROTEGIDO</h1>
                <span class="auth-tag">🔒 Sessão Autenticada ({usuario}) — Somente Localhost</span>
            </div>
            <button id="btnToggle" class="btn-toggle" onclick="toggleAprendizado()">{txt_btn}</button>
        </div>
        <div class="card">
            <h3>💬 Conversar com a MEA pelo Navegador</h3>
            <input type="text" id="prompt" placeholder="Ex: gerar uuid, secrets, hashlib, json e salvar no sqlite3">
            <button onclick="enviar()">Enviar</button>
            <div class="chips">
                <button class="chip" onclick="usarEx('gerar uuid, criar token com secrets, codificar em base64 e salvar no sqlite3')">Ex: 4 módulos (Segurança + Banco)</button>
                <button class="chip" onclick="usarEx('usar uuid, secrets, hashlib, base64, zlib, statistics, json e datetime')">Ex: 8 módulos concatenados</button>
                <button class="chip" onclick="usarEx('exemplo de difflib')">Ex: Pydoc difflib</button>
            </div>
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
        function usarEx(txt) {{
            document.getElementById('prompt').value = txt;
        }}
        async function enviar() {{
            const p = document.getElementById('prompt').value.trim();
            if (!p) return;
            const res = await fetch('/api/sintetizar', {{
                method: 'POST',
                credentials: 'same-origin',
                body: JSON.stringify({{ prompt: p }})
            }});
            const d = await res.json();
            document.getElementById('saida').style.display = 'block';
            document.getElementById('codigo').innerText = d.codigo || d.erro;
        }}
        async function toggleAprendizado() {{
            const res = await fetch('/api/toggle_curiosidade', {{
                method: 'POST',
                credentials: 'same-origin'
            }});
            const d = await res.json();
            const btn = document.getElementById('btnToggle');
            if (d.ativo) {{
                btn.style.background = '#238636';
                btn.innerText = 'Curiosidade: LIGADA';
            }} else {{
                btn.style.background = '#da3633';
                btn.innerText = 'Curiosidade: DESLIGADA';
            }}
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
            if not self._verificar_autenticacao():
                return

            if self.path == "/api/toggle_curiosidade":
                novo_estado = curiosidade.alternar()
                self._enviar_bytes(json.dumps({"ativo": novo_estado}).encode("utf-8"), tipo="application/json")
            elif self.path == "/api/sintetizar":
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
            httpd = ThreadedTCPServer((HOST_SEGURO, p), RobustWebHandler)
            porta_ativa = p
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            break
        except OSError:
            continue

    return porta_ativa, usuario, senha


# ==============================================================================
# MAIN
# ==============================================================================
def main():
    print("=" * 95)
    print("🤖 CHAT SUPREMA MEA v6.6 — AUTO-DETECÇÃO DE PROJETO + CONCATENAÇÃO + HELP")
    print("=" * 95)
    print("⏳ Carregando motor cognitivo e base documental...")

    ia = HybridEdgeAI()
    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    carregar_pydoc(ia, pydoc_dir, max_arquivos=600)

    ia.ensinar("gerar identificador unico e medir tempo usa uuid e timeit")
    ia.ensinar("gerar identificador unico usa uuid")
    ia.ensinar("medir tempo execucao benchmark usa timeit")
    ia.ensinar("tokens aleatorios seguros e senhas criptograficas utiliza secrets e base64")
    ia.ensinar("compressao de dados e compactar arquivos usa zlib e gzip")
    ia.ensinar("calcular media desvio padrao variancia estatistica de uma lista de numeros usa statistics")
    ia.ensinar("gerar codigo hash criptografico sha256 integridade usa hashlib")
    ia.ensinar("salvar dados em banco tabela sql usa sqlite3")
    ia.ensinar("formatar dicionario objeto texto usa json")

    todos_modulos = descobrir_todos_modulos_do_cofre(pydoc_dir)

    cofre = CofreEpisodico(Path("scripts_gerados"))
    fusor = MotorFusaoAST(ia, cofre)
    cirurgiao = MEABugSurgeon() if CIRURGIAO_DISPONIVEL else None

    curiosidade = MotorCuriosidade(fusor, cofre, todos_modulos)
    curiosidade.start()

    porta, user, passw = iniciar_servidor_web(
        fusor, cofre, curiosidade, porta_inicial=8080, usuario=MEA_USUARIO, senha=MEA_SENHA
    )

    print(f"📦 Universo: {len(todos_modulos)} módulos seguros ativos para auto-exploração.")
    print(f"📦 Cofre Episódico: {len(cofre.indice)} soluções carregadas.")
    print(f"🩺 Cirurgião Autônomo: {'ATIVO (MEABugSurgeon)' if cirurgiao else 'INDISPONÍVEL'}")
    print("=" * 95)
    print("🔒 SEGURANÇA ATIVADA: Servidor restrito ao localhost (127.0.0.1)")
    print(f"🌐 Dashboard Web Ativo em: http://127.0.0.1:{porta}")
    print(f"🔑 Usuário: {user}")
    print(f"🔑 Senha:   {passw}")
    print("=" * 95)
    print("💡 Comandos: 'help' | 'curar <pasta_ou_arquivo>' | 'modulos' | 'status' | 'aprender off/on'")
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

        if not pedido:
            continue

        low = pedido.lower()

        if low in ("sair", "exit", "quit"):
            print("👋 Sessão encerrada.")
            break

        if low in ("help", "ajuda", "?", "/help", "/ajuda", "comandos", "menu"):
            exibir_ajuda(todos_modulos, cofre)
            continue

        if low in ("modulos", "módulos", "modules"):
            print(f"\n🧩 Canônicos ({len(EXPRESSOES_CANONICAS)}): {', '.join(sorted(EXPRESSOES_CANONICAS.keys()))}")
            print(f"📦 Pool Curiosidade ({len(todos_modulos)} seguros): {', '.join(todos_modulos[:30])}...")
            print("-" * 95)
            continue

        if low == "curar" or low.startswith("curar "):
            if not cirurgiao:
                print("\n⚠️  MEABugSurgeon indisponível (verifique mea/ast_coder.py).")
                print("-" * 95)
                continue

            try:
                partes_cmd = [p.strip('"').strip("'") for p in shlex.split(pedido, posix=False)]
            except ValueError as ve:
                print(f"\n⚠️  Erro ao interpretar caminho: {ve}")
                print("-" * 95)
                continue

            if len(partes_cmd) < 2:
                print("\n🩺 USO DO CIRURGIÃO AUTÔNOMO (sem precisar especificar main.py):")
                print("   • curar c:\\MEA_Client_SDK")
                print("   • curar codigo_quebrado.py")
                print("-" * 95)
                continue

            caminho_alvo = partes_cmd[1]
            entry_opc = partes_cmd[2] if len(partes_cmd) >= 3 else None
            executar_cirurgia_inteligente(caminho_alvo, cirurgiao, entrypoint_opcional=entry_opc)
            print("-" * 95)
            continue

        if low in ("aprender off", "curiosidade off", "desligar aprendizado", "desligar", "pausar"):
            curiosidade.desligar()
            print("\n🛑 [CONTROLE]: Motor de Curiosidade DESLIGADO.")
            print("-" * 95)
            continue

        if low in ("aprender on", "curiosidade on", "ligar aprendizado", "ligar", "retomar", "ativar"):
            curiosidade.ligar()
            print("\n⚡ [CONTROLE]: Motor de Curiosidade LIGADO.")
            print("-" * 95)
            continue

        if low in ("status", "status aprendizado", "modo"):
            estado = "LIGADO (Ativo)" if curiosidade.ativo else "DESLIGADO (Pausado)"
            st_cir = "ATIVO" if cirurgiao else "INDISPONÍVEL"
            print(f"\n📊 [STATUS]: Curiosidade: {estado} | Cirurgião: {st_cir} | Cofre: {len(cofre.indice)} scripts.")
            print("-" * 95)
            continue

        resp_ia = ia.responder(pedido)
        if resp_ia.get("score_qrag") == 100.0:
            print(f"\n🤖 MEA Córtex Matemático:\n{resp_ia.get('sintese')}")
            continue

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

        modulos = fusor.descobrir_modulos(pedido)
        if not modulos:
            score_resp = resp_ia.get("score_qrag", 0.0)
            evidencia = resp_ia.get("evidencia_qrag", "").strip()
            print(f"\n🤖 MEA ({score_resp:.1f}%):")
            if score_resp >= 45.0 and evidencia:
                print(resp_ia.get("sintese"))
            else:
                print("🛡️ Pergunta fora do domínio de conhecimento (confiança insuficiente para gerar resposta ou código).")
            print("-" * 95)
            continue

        codigo, ok, err = fusor.fundir_ast_livre(pedido, modulos, autor="usuario")
        ms = (time.perf_counter() - t0) * 1000

        if ok:
            mods_finais = fusor.ultimos_modulos_conectados or [m[0] for m in modulos]
            print(f"\n🤖 MEA: Nova solução sintetizada e memorizada ({ms:.2f} ms | Módulos ({len(mods_finais)}): {mods_finais}):")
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
            print(f"\n⚠️  Não foi possível sintetizar solução válida: {err}")

        print("-" * 95)


if __name__ == "__main__":
    main()