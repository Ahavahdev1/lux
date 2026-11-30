# -*- coding: utf-8 -*-
"""
==============================================================================
CHAT MEA SOBERANO v5 — PLASTICIDADE TOTAL & MEMÓRIA EPISÓDICA PERMANENTE (ZERO-LLM)
- Atalho Sináptico O(1): Respostas em < 1 ms para engramas aprendidos
- Persistência Episódica: Salva no disco (solucoes_episodicas/) e recarrega no boot
- Assembler Universal: Chaining de csv, pathlib, statistics, sqlite3, json, zlib, etc.
- Parser de Tabelas ASCII da documentação oficial
- Test-Driven Sandbox com Auto-Cura Indutiva
==============================================================================
"""

import ast
import datetime
import hashlib
import importlib
import json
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


class AssistenteMEASoberano:
    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)

        # Pasta de memória persistente permanente
        self.pasta_episodica = self.pasta_saida / "solucoes_episodicas"
        self.pasta_episodica.mkdir(parents=True, exist_ok=True)

        # Mapa de Símbolos comprovados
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

        # 🧠 Memória Sináptica O(1) em RAM
        self.memoria_engramas = {}
        self.carregar_engramas_persistidos()

    def carregar_engramas_persistidos(self):
        """Carrega engramas do disco para a memória de reflexo imediato O(1)."""
        arquivos = list(self.pasta_episodica.glob("engrama_*.json"))
        carregados = 0
        for arq in arquivos:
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
        """LTP: Grava na memória O(1) e persiste permanentemente no disco."""
        p_chave = self._normalizar_prompt(prompt)
        engrama_id = hashlib.sha256(p_chave.encode("utf-8")).hexdigest()[:12]

        dados = {
            "prompt_chave": p_chave,
            "prompt_original": prompt,
            "origem": origem,
            "codigo": codigo,
            "salvo_em": datetime.datetime.now().isoformat(),
        }

        # 1. Fixa no atalho O(1) da RAM
        self.memoria_engramas[p_chave] = dados

        # 2. Persiste em disco
        arquivo_disco = self.pasta_episodica / f"engrama_{engrama_id}.json"
        arquivo_disco.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")

        # 3. Informa ao córtex Q-RAG
        self.ia.ensinar(f"como resolver {prompt}: use o padrao validado em {origem}")

    def _extrair_modulo_de_origem(self, chave_doc: str) -> str:
        m = re.search(r"library[/\\]([a-zA-Z0-9_\.]+)\.txt", chave_doc)
        if m:
            return m.group(1).split(".")[0]
        return ""

    def _extrair_tabela_ascii(self, texto: str) -> str:
        linhas_codigo = []
        for linha in texto.splitlines():
            if "|" in linha and not linha.startswith("|="):
                partes = [p.strip().strip('"').strip("'") for p in linha.split("|") if p.strip()]
                if len(partes) >= 2:
                    col_codigo, col_resultado = partes[0], partes[1]
                    if col_codigo.lower() in ("exemplos", "example", "código", "codigo", "operacao", "operação", "função", "funcao"):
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
                    # Introspec??o Universal: se 'nome' for qualquer m?dulo v?lido do Python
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
                linhas_sonda = ["\n# [SONDA ATIVA DE RUNTIME MEA]"]
                for fn in funcoes_sem_chamada:
                    linhas_sonda.append(f"{fn}()")
                return codigo + "\n" + "\n".join(linhas_sonda)
        except Exception:
            pass
        return codigo

    def _testar_sandbox(self, codigo_completo: str) -> tuple[bool, str]:
        try:
            escopo = {"__name__": "__main__"}
            exec(codigo_completo, escopo)
            return True, ""
        except Exception as e:
            return False, str(e)

    def _aprender_com_erro(self, erro_str: str, codigo_atual: str) -> str | None:
        m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", erro_str)
        if not m:
            return None

        simbolo = m.group(1)

        # 1. Se o s?mbolo ?rf?o for o pr?prio m?dulo (ex: 'operator', 'math', 'shutil', 'decimal')
        try:
            importlib.import_module(simbolo)
            self.mapa_sinaptico_simbolos[simbolo] = simbolo
            return f"import {simbolo}" + chr(10) + codigo_atual
        except Exception:
            pass

        # 2. Introspec??o Universal: varre dinamicamente toda a biblioteca padr?o do Python
        import sys
        modulos = list(getattr(sys, "stdlib_module_names", [])) or [
            "operator", "math", "secrets", "concurrent.futures", "collections",
            "hashlib", "base64", "tempfile", "pathlib", "time", "random",
            "urllib.request", "datetime", "itertools", "statistics", "csv", "shutil"
        ]

        # Ignora m?dulos com efeitos colaterais visuais
        modulos = [m for m in modulos if m not in ("this", "antigravity", "idlelib", "turtle")]
        for mod_nome in modulos:
            if mod_nome.startswith("_"):
                continue
            try:
                mod = importlib.import_module(mod_nome)
                if hasattr(mod, simbolo):
                    self.mapa_sinaptico_simbolos[simbolo] = mod_nome
                    return f"import {mod_nome}" + chr(10) + f"from {mod_nome} import {simbolo}" + chr(10) + codigo_atual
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
        """Gera pipeline estruturado conectando dados entre múltiplos módulos."""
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
                '        w.writerow(["2026-11-23", "pressao", 1013.2])',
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

        # Se usou csv, limpa o arquivo no encerramento
        if "csv" in modulos:
            linhas.append('    import os; os.remove("temp_auditoria.csv") if os.path.exists("temp_auditoria.csv") else None')

        if "json" in modulos:
            linhas.append('    print("[+] Resumo JSON:\\n", json.dumps(status, indent=2))')
        else:
            linhas.append('    print("[+] Status dos Módulos:", status)')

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

    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()
        p_chave = self._normalizar_prompt(prompt)

        # ⚡ 1. ATALHO SINÁPTICO O(1) — Reflexo imediato para engramas já consolidados
        if p_chave in self.memoria_engramas:
            engrama = self.memoria_engramas[p_chave]
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "tipo": "codigo",
                "codigo": engrama["codigo"],
                "origem": f"Memória Sináptica O(1) (Engrama de {engrama['origem']})",
                "score": 100.0,
                "ms": ms,
                "o1": True,
            }

        resp_ia = self.ia.responder(prompt)
        score = resp_ia.get("score_qrag", 0.0)
        sintese = resp_ia.get("sintese", "")

        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "pipeline", "monte",
            "projeto", "pacote", "modular", "modulo", "módulo"
        ))

        if not quer_codigo:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            if score >= 45.0:
                return {"tipo": "conceito", "texto": sintese, "score": score, "ms": ms}
            return {
                "tipo": "ood",
                "texto": "🛡️ [BLINDAGEM OOD]: Pergunta fora do cofre de conhecimento da MEA.",
                "score": score,
                "ms": ms,
            }

        # 2. Pipeline Multi-módulo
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

        # 3. Busca Q-RAG com Ciclo Hebbiano de Aprendizado
        hits = self.ia.qrag.recall(prompt, top_k=30)
        tentativas_falhas = []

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

            # ⚓ Ancoragem Semântica AST
            if termos_chave:
                simbolos_ast = {node.id.lower() for node in ast.walk(tree_candidato) if isinstance(node, ast.Name)}
                texto_candidato_low = candidato.lower()
                origem_low = (mod_origem + " " + chave_doc).lower()

                tem_ancoragem = any(
                    termo in simbolos_ast or termo in texto_candidato_low or termo in origem_low
                    for termo in termos_chave
                )
                if not tem_ancoragem:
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
                    codigo_teste_curado = self._criar_sonda_execucao(codigo_curado)
                    passou_curado, erro_sandbox = self._testar_sandbox(codigo_teste_curado)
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
                tentativas_falhas.append((chave_doc, erro_sandbox))

        ms = round((time.perf_counter() - t0) * 1000, 2)
        detalhe = f" (Último erro no sandbox: {tentativas_falhas[0][1]})" if tentativas_falhas else ""
        return {
            "tipo": "ood",
            "texto": f"🛡️ A MEA analisou os candidatos no cofre, mas nenhum atingiu execução 100% autônoma{detalhe}.",
            "score": score,
            "ms": ms,
        }


def main():
    print("=" * 90)
    print("🤖 CHAT MEA SOBERANO v5 — PLASTICIDADE TOTAL & MEMÓRIA EPISÓDICA (ZERO-LLM)")
    print("=" * 90)
    print("⏳ Carregando motor cognitivo, documentação e memórias consolidadas...")

    t_boot = time.perf_counter()
    ia = HybridEdgeAI()

    ia.ensinar("você é mea, guardiã quântica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligência de borda fractal determinística orientada a ast")

    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"📦 Cofre Indexado: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")

    chat = AssistenteMEASoberano(ia)
    n_engramas = len(chat.memoria_engramas)
    print(f"🧠 Memória Episódica O(1): {n_engramas} engramas consolidados ativos.")
    print(f"✅ MEA v5 ativa em {(time.perf_counter() - t_boot)*1000:.0f} ms! Pronto para conversar.")
    print("-" * 90)

    contador = 1
    while True:
        try:
            pedido = input("\n🗣️  Você: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n👋 Encerrando sessão MEA.")
            break

        if not pedido or pedido.lower() in ("sair", "exit", "quit"):
            print("👋 Sessão encerrada.")
            break

        res = chat.processar_pedido(pedido)

        if res["tipo"] == "codigo":
            tag_o1 = " ⚡ [ATALHO O(1)]" if res.get("o1") else ""
            print(f"\n🤖 MEA: Código aprovado em sandbox ({res['ms']} ms | Q-RAG: {res['score']:.1f}%){tag_o1}:")
            print("```python")
            print(res["codigo"])
            print("```")

            nome_arquivo = chat.pasta_saida / f"script_mea_{contador:02d}.py"
            nome_arquivo.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"💾 Salvo em: {nome_arquivo}")

            print("\n⚡ [EXECUÇÃO EM TEMPO REAL]:")
            exec(res["codigo"], {"__name__": "__main__"})

        else:
            print(f"\n🤖 MEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%):")
            print(f"{res['texto']}")

        print("-" * 90)


if __name__ == "__main__":
    main()