import ast
import os
import re
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc, limpar_snippet_copiavel, _REGEX_CODE_LINE


class ChatASTZeroLLM:
    """Interface Conversacional Zero-LLM para Síntese de Scripts Python via Q-RAG & AST."""

    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)

        # Indexa intenções em linguagem natural no Q-RAG para mapeamento instantâneo
        self._treinar_intencoes()

    def _treinar_intencoes(self):
        """Ensina o Q-RAG a associar frases em português aos módulos Python."""
        mapa_intencoes = {
            "hashlib": "criptografia hash sha256 seguranca integridade senha assinatura digital",
            "sqlite3": "banco de dados sqlite salvar registrar tabela sql persistencia memoria",
            "datetime": "data hora tempo timestamp agora calendario relogio cronometro",
            "json": "json relatorio exportar serializar api payload estruturado dicionario",
            "csv": "csv planilha tabela linhas colunas excel arquivo separado por virgula",
            "statistics": "estatistica media desvio padrao mediana calculo matematico sensores",
            "zlib": "compactar comprimir zip reduzir tamanho binario",
            "base64": "codificar base64 texto seguro transmissao ascii",
        }
        for mod, descricao in mapa_intencoes.items():
            # Registra na memória do Q-RAG com prefixo de intenção
            self.ia.qrag.memorize(f"INTENT_MODULO::{mod}", f"Módulo {mod}: {descricao}")

    def interpretar_pedido(self, prompt_usuario: str) -> list:
        """Traduz linguagem natural para uma lista ordenada de módulos técnicos."""
        prompt_limpo = prompt_usuario.lower()
        modulos_detectados = []

        # 1. Busca semântica no Q-RAG pelas intenções cadastradas
        hits = self.ia.qrag.recall(prompt_limpo, top_k=10)
        for h in hits:
            chave = h.get("key", "")
            if chave.startswith("INTENT_MODULO::"):
                mod = chave.split("::")[1]
                if mod not in modulos_detectados:
                    modulos_detectados.append(mod)

        # 2. Reforço por palavras-chave diretas (garante precisão 100%)
        regras_diretas = {
            "hashlib": ["hash", "sha256", "cripto", "segurança", "seguranca", "integridade"],
            "sqlite3": ["banco", "sqlite", "sql", "tabela", "salvar", "gravar"],
            "datetime": ["data", "hora", "timestamp", "tempo", "relógio", "relogio"],
            "json": ["json", "relatório", "relatorio", "exportar", "api"],
            "csv": ["csv", "planilha", "excel", "sensor", "sensores", "leitura"],
            "statistics": ["média", "media", "estatística", "estatistica", "desvio", "calcular"],
            "zlib": ["compactar", "comprimir", "zip", "reduzir"],
            "base64": ["base64", "codificar", "transmitir"],
        }

        for mod, gatilhos in regras_diretas.items():
            if any(g in prompt_limpo for g in gatilhos) and mod not in modulos_detectados:
                modulos_detectados.append(mod)

        # Garante dependências lógicas (ex: csv e statistics precisam de io/leituras)
        if "csv" in modulos_detectados and "io" not in modulos_detectados:
            modulos_detectados.insert(0, "io")
        if ("zlib" in modulos_detectados or "base64" in modulos_detectados) and "zlib" not in modulos_detectados:
            modulos_detectados.append("zlib")

        return modulos_detectados

    def _buscar_import_qrag(self, modulo: str) -> str:
        hits = self.ia.qrag.recall(f"exemplo de {modulo}", top_k=8)
        for h in hits:
            c = h.get("content", "")
            if _REGEX_CODE_LINE.search(c):
                snip = limpar_snippet_copiavel(c)
                for ln in snip.splitlines():
                    if ln.strip().startswith((f"import {modulo}", f"from {modulo}")):
                        return ln.strip()
        return f"import {modulo}"

    def sintetizar_codigo(self, prompt_usuario: str, modulos: list) -> dict:
        t0 = time.perf_counter()
        imports = sorted({self._buscar_import_qrag(m) for m in modulos})

        linhas = [
            "# -*- coding: utf-8 -*-",
            "# ==============================================================================",
            "# SCRIPT SINTETIZADO VIA CHAT MEA AST (ZERO-LLM)",
            f"# Pedido Original: {prompt_usuario}",
            f"# Módulos Ativados: {modulos}",
            "# ==============================================================================",
            *imports,
            "\n\ndef executar_solucao():",
            '    print("[*] Executando programa gerado sob demanda...")',
            '    dados_entrada = "Telemetria MEA - Payload de Producao 2026"',
            '    contexto_saida = {"pedido": ' + repr(prompt_usuario) + ', "resultados": {}}',
        ]

        # --- BLOCO DADOS / CSV / ESTATÍSTICA ---
        if "csv" in modulos or "statistics" in modulos:
            linhas.extend([
                '\n    # Processamento de Leituras e Estatística',
                '    leituras = [21.5, 22.8, 23.4, 22.9, 24.1, 23.0]',
            ])
            if "csv" in modulos:
                linhas.extend([
                    '    buffer_csv = io.StringIO()',
                    '    writer = csv.writer(buffer_csv)',
                    '    writer.writerow(["id", "valor"])',
                    '    for i, v in enumerate(leituras, 1): writer.writerow([i, v])',
                    '    dados_entrada = buffer_csv.getvalue()',
                    '    print(f"[+] Tabela CSV gerada ({len(dados_entrada)} bytes)")',
                ])
            if "statistics" in modulos:
                linhas.extend([
                    '    media = round(statistics.mean(leituras), 2)',
                    '    desvio = round(statistics.stdev(leituras), 2)',
                    '    contexto_saida["resultados"]["estatistica"] = {"media": media, "desvio": desvio}',
                    '    print(f"[+] Estatística calculada -> Média: {media} | Desvio: {desvio}")',
                ])

        # --- BLOCO CRIPTOGRAFIA ---
        if "hashlib" in modulos:
            linhas.extend([
                '\n    # Integridade Criptográfica (SHA-256)',
                '    hash_sha256 = hashlib.sha256(dados_entrada.encode("utf-8")).hexdigest()',
                '    contexto_saida["resultados"]["sha256"] = hash_sha256',
                '    print(f"[+] Assinatura SHA-256: {hash_sha256}")',
            ])

        # --- BLOCO COMPACTAÇÃO / BASE64 ---
        if "zlib" in modulos or "base64" in modulos:
            linhas.extend([
                '\n    # Compactação e Codificação Segura',
                '    dados_bytes = dados_entrada.encode("utf-8")',
            ])
            if "zlib" in modulos:
                linhas.append('    dados_bytes = zlib.compress(dados_bytes)')
                linhas.append('    print(f"[+] Dados comprimidos para {len(dados_bytes)} bytes")')
            if "base64" in modulos:
                linhas.append('    payload_b64 = base64.b64encode(dados_bytes).decode("ascii")')
                linhas.append('    contexto_saida["resultados"]["base64"] = payload_b64')
                linhas.append('    print(f"[+] Payload Base64: {payload_b64[:45]}...")')

        # --- BLOCO BANCO DE DADOS ---
        if "sqlite3" in modulos:
            ts_expr = 'datetime.datetime.now().isoformat()' if "datetime" in modulos else '"2026-11-22T09:30:00"'
            linhas.extend([
                '\n    # Persistência em Banco SQLite',
                '    conn = sqlite3.connect(":memory:")',
                '    cur = conn.cursor()',
                '    cur.execute("CREATE TABLE registros (id INTEGER PRIMARY KEY, timestamp TEXT, resumo TEXT)")',
                f'    ts_atual = {ts_expr}',
                '    cur.execute("INSERT INTO registros (timestamp, resumo) VALUES (?, ?)", (ts_atual, str(contexto_saida["resultados"])))',
                '    conn.commit()',
                '    cur.execute("SELECT * FROM registros")',
                '    print(f"[+] Salvo no SQLite: {cur.fetchone()}")',
                '    conn.close()',
            ])
        elif "datetime" in modulos:
            linhas.extend([
                '\n    # Registro Temporal',
                '    ts_atual = datetime.datetime.now().isoformat()',
                '    contexto_saida["timestamp"] = ts_atual',
                '    print(f"[+] Timestamp gerado: {ts_atual}")',
            ])

        # --- BLOCO JSON ---
        if "json" in modulos:
            linhas.extend([
                '\n    # Exportação Estruturada JSON',
                '    relatorio_json = json.dumps(contexto_saida, indent=2, ensure_ascii=False)',
                '    print(f"[+] Saída JSON:\\n{relatorio_json}")',
            ])

        linhas.extend([
            '\n    print("[OK] Execução concluída com sucesso!")',
            "\n\nif __name__ == '__main__':",
            "    executar_solucao()"
        ])

        codigo = "\n".join(linhas)

        try:
            ast.parse(codigo)
            valido, erro = True, ""
        except SyntaxError as e:
            valido, erro = False, f"Linha {e.lineno}: {e.msg}"

        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"codigo": codigo, "valido": valido, "erro": erro, "ms": ms}


def main():
    print("=" * 90)
    print("🤖 MEA CODE CHAT (ZERO-LLM) — DESCREVA O PROGRAMA EM PORTUGUÊS")
    print("=" * 90)
    print("⏳ Inicializando motor Q-RAG e documentação Python...")

    t_boot = time.perf_counter()
    ia = HybridEdgeAI()
    carregar_pydoc(ia, Path("meu_cofre_mea/pythonDoc"), max_arquivos=600)
    chat = ChatASTZeroLLM(ia)

    print(f"✅ Sistema pronto em {(time.perf_counter() - t_boot)*1000:.0f} ms!")
    print("\n💡 Exemplos do que você pode pedir:")
    print('   • "Crie um sistema que gere um hash sha256 e salve no banco sqlite com hora atual"')
    print('   • "Leia dados de sensores em csv, calcule a média estatística e compacte em base64"')
    print('   • "Gere um relatório json com criptografia de segurança"')
    print("   • Digite 'sair' para encerrar.\n")
    print("-" * 90)

    contador_scripts = 1
    while True:
        try:
            pedido = input("\n🗣️  Você: ").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if not pedido:
            continue
        if pedido.lower() in ("sair", "exit", "quit"):
            print("👋 Encerrando MEA Code Chat.")
            break

        t_req = time.perf_counter()
        modulos = chat.interpretar_pedido(pedido)
        if not modulos:
            print("🤖 MEA: Não identifiquei módulos específicos no seu pedido. Tente mencionar palavras como: banco, hash, csv, média, json, compactar ou data.")
            continue

        res = chat.sintetizar_codigo(pedido, modulos)
        ms_total = round((time.perf_counter() - t_req) * 1000, 2)
        print(f"\n🤖 MEA: Entendi! Ativei os módulos {modulos} e validei a sintaxe AST em {ms_total} ms.\n")
        print("```python")
        print(res["codigo"])
        print("```\n")

        if res["valido"]:
            # Salva o arquivo .py automaticamente
            nome_arquivo = chat.pasta_saida / f"programa_gerado_{contador_scripts:02d}.py"
            nome_arquivo.write_text(res["codigo"], encoding="utf-8")
            contador_scripts += 1
            print(f"💾 Arquivo salvo em: {nome_arquivo}")

            # Executa ao vivo
            print("\n⚡ [TESTE DE EXECUÇÃO AO VIVO]:")
            escopo = {}
            exec(res["codigo"], escopo)
            escopo["executar_solucao"]()
        else:
            print(f"❌ Erro de sintaxe detectado pelo AST: {res['erro']}")

        print("-" * 90)


if __name__ == "__main__":
    main()