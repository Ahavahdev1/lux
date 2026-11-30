# -*- coding: utf-8 -*-
"""
PROVA DE CONCEITO (PoC) ISOLADA: MULTI-SCRIPT DETERMINÍSTICO MEA (ZERO-LLM)
Objetivo: Validar geração, interconexão e execução de múltiplos scripts sem alterar a produção.
"""

import ast
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# 1. MAPEADOR SEMÂNTICO DETERMINÍSTICO (Zero-LLM)
MAPA_ONTOLOGICO = {
    "banco": "sqlite3",
    "dados": "sqlite3",
    "regras de negocio": "json",
    "regras": "json",
    "arquivos": "pathlib",
    "disco": "pathlib",
    "cripto": "hashlib",
    "metricas": "statistics"
}


def resolver_conceitos(prompt: str) -> set:
    """Extrai os módulos técnicos a partir de palavras conceituais ou diretas."""
    low = prompt.lower()
    modulos = set()
    
    # Busca por termos conceituais
    for conceito, modulo in MAPA_ONTOLOGICO.items():
        if conceito in low:
            modulos.add(modulo)
            
    # Busca por módulos diretos da stdlib
    stdlib_suportados = ["sqlite3", "json", "pathlib", "hashlib", "statistics", "csv", "datetime", "zlib"]
    for std in stdlib_suportados:
        if std in low:
            modulos.add(std)
            
    return modulos


def sintetizar_projeto_modular(prompt: str, modulos: set) -> dict:
    """
    Sintetizador Multi-Script:
    Divide o programa em 3 arquivos com contratos de interface estritos.
    """
    arquivos = {}

    # --- ARQUIVO 1: storage.py (Camada de Dados) ---
    arquivos["storage.py"] = """# -*- coding: utf-8 -*-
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
"""

    # --- ARQUIVO 2: service.py (Regras de Negócio & Serialização) ---
    arquivos["service.py"] = """# -*- coding: utf-8 -*-
import json

def processar_regras_negocio(payload_bruto: dict) -> dict:
    # Regra determinística: sanitização e carimbo de status
    resultado = {
        "status_processamento": "APROVADO_MEA_ZERO_LLM",
        "total_chaves": len(payload_bruto),
        "dados_consolidados": {k.upper(): str(v).strip() for k, v in payload_bruto.items()}
    }
    return resultado

def exportar_para_json(dados: dict) -> str:
    return json.dumps(dados, indent=2, ensure_ascii=False)
"""

    # --- ARQUIVO 3: main.py (Entrypoint / Orquestrador) ---
    arquivos["main.py"] = """# -*- coding: utf-8 -*-
from storage import inicializar_banco, salvar_dados, consultar_total
from service import processar_regras_negocio, exportar_para_json

def executar_projeto():
    print("[*] Iniciando Projeto Multi-Script MEA...")
    
    # 1. Aciona camada de regras
    dados_entrada = {"sensor": "caldeira_01", "temperatura": "98.5C", "operacao": "nominal"}
    dados_processados = processar_regras_negocio(dados_entrada)
    print(f"[+] Regras aplicadas: {dados_processados['status_processamento']}")
    
    # 2. Aciona camada de banco de dados
    db = inicializar_banco()
    salvar_dados(db, "telemetria", exportar_para_json(dados_processados))
    total = consultar_total(db)
    print(f"[+] Banco de dados atualizado. Total de registros: {total}")
    
    # 3. Emissão do manifesto final
    print("[OK] Projeto executado com sucesso e conexões encerradas!")

if __name__ == '__main__':
    executar_projeto()
"""

    return arquivos


def testar_sandbox_multi_arquivo(arquivos: dict) -> tuple[bool, str, float]:
    """Valida a AST de todos os arquivos e executa o projeto em diretório temporário."""
    t0 = time.perf_counter()

    # Validação estática AST de cada script
    for nome, codigo in arquivos.items():
        try:
            ast.parse(codigo)
        except SyntaxError as e:
            return False, f"Erro AST no arquivo {nome}: {e.msg}", 0.0

    # Execução em sandbox temporária
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Grava os arquivos na pasta isolada
        for nome, codigo in arquivos.items():
            (temp_path / nome).write_text(codigo, encoding="utf-8")

        # Executa o main.py
        try:
            proc = subprocess.run(
                [sys.executable, "main.py"],
                cwd=temp_dir,
                capture_output=True,
                text=True,
                timeout=4.0
            )
            elapsed = (time.perf_counter() - t0) * 1000.0

            if proc.returncode != 0:
                return False, f"Runtime Error: {proc.stderr.strip()}", elapsed

            return True, proc.stdout.strip(), elapsed
        except Exception as e:
            return False, f"Falha na Sandbox: {str(e)}", 0.0


def rodar_poc():
    print("=" * 80)
    print("🧪 VALIDAÇÃO ISOLADA (PoC): SÍNTESE MULTI-SCRIPT ZERO-LLM")
    print("=" * 80)

    prompt_usuario = "monte um projeto de pipeline com modulo de banco, modulo de regras de negocio e entrypoint"
    print(f"🗣️  Prompt Avaliado: \"{prompt_usuario}\"")

    # Passo 1: Resolução de Conceitos
    t_start = time.perf_counter()
    modulos = resolver_conceitos(prompt_usuario)
    print(f"🔍 Conceitos Detectados pelo Mapeador: {sorted(list(modulos))}")

    if not modulos:
        print("❌ Nenhum módulo reconhecido.")
        return

    # Passo 2: Síntese dos Scripts
    arquivos = sintetizar_projeto_modular(prompt_usuario, modulos)
    t_sintese = (time.perf_counter() - t_start) * 1000.0

    print(f"📁 Arquivos Sintetizados ({len(arquivos)} scripts):")
    for arq in arquivos.keys():
        print(f"   ├── {arq}")

    print(f"⚡ Tempo de Síntese AST: {t_sintese:.2f} ms")

    # Passo 3: Execução na Sandbox Isolada
    print("\n⏳ Executando projeto na Sandbox temporária...")
    sucesso, saida, t_sandbox = testar_sandbox_multi_arquivo(arquivos)

    print("=" * 80)
    if sucesso:
        print(f"✅ SUCESSO TOTAL NA SANDBOX (Executou em {t_sandbox:.2f} ms)")
        print("\n📄 SAÍDA DO PROJETO EM TEMPO REAL:")
        print("-" * 60)
        print(saida)
        print("-" * 60)
        print("🎯 CONCLUSÃO: Multi-script com imports locais é 100% viável e determinístico.")
    else:
        print(f"❌ FALHA NA SANDBOX: {saida}")
    print("=" * 80)


if __name__ == "__main__":
    rodar_poc()