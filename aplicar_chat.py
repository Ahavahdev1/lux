# -*- coding: utf-8 -*-
"""
Atualização Cirúrgica do Chat_MEA.py (com tratamento automático de BOM UTF-8)
"""

import ast
from pathlib import Path

ARQ_TARGET = Path("Chat_MEA.py")
# utf-8-sig remove o caractere \ufeff (BOM) automaticamente
conteudo = ARQ_TARGET.read_text(encoding="utf-8-sig")

# 1. Atualização do Detector com Ontologia
antigo_detectar = """    def _detectar_modulos_solicitados(self, prompt: str) -> list:
        low = prompt.lower()
        candidatos = [
            "hashlib", "sqlite3", "json", "csv", "datetime", "statistics",
            "asyncio", "threading", "pathlib", "collections", "itertools",
            "zlib", "base64", "re", "tempfile", "hmac", "secrets", "math"
        ]
        return [m for m in candidatos if re.search(r"\\b" + m + r"\\b", low)]"""

novo_detectar = """    def _detectar_modulos_solicitados(self, prompt: str) -> list:
        low = prompt.lower()
        candidatos = [
            "hashlib", "sqlite3", "json", "csv", "datetime", "statistics",
            "asyncio", "threading", "pathlib", "collections", "itertools",
            "zlib", "base64", "re", "tempfile", "hmac", "secrets", "math"
        ]
        mods = [m for m in candidatos if re.search(r"\\b" + m + r"\\b", low)]
        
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
        return mods"""

# 2. Adição do método montar_projeto_multimodulo no Chat_MEA.py
metodo_multiprojeto = '''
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
(pasta_proj / "storage.py").write_text(\'\'\'# -*- coding: utf-8 -*-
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
\'\'\', encoding="utf-8")

# 2. Emissão física: service.py
(pasta_proj / "service.py").write_text(\'\'\'# -*- coding: utf-8 -*-
import json

def processar_regras_negocio(payload_bruto: dict) -> dict:
    return {
        "status_processamento": "APROVADO_MEA_ZERO_LLM",
        "total_chaves": len(payload_bruto),
        "dados_consolidados": {k.upper(): str(v).strip() for k, v in payload_bruto.items()}
    }

def exportar_para_json(dados: dict) -> str:
    return json.dumps(dados, indent=2, ensure_ascii=False)
\'\'\', encoding="utf-8")

# 3. Emissão física: main.py
(pasta_proj / "main.py").write_text(\'\'\'# -*- coding: utf-8 -*-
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
\'\'\', encoding="utf-8")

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
'''

# 3. Atualização no processar_pedido do Chat_MEA.py
antigo_chamada = """        modulos_detectados = self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 2:
            codigo = self.montar_pipeline_multimodulo(prompt, modulos_detectados)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            self._consolidar_engrama(prompt, codigo, f"Pipeline Assembler ({modulos_detectados})")
            return {
                "tipo": "codigo",
                "codigo": codigo,
                "origem": f"Pipeline Assembler ({modulos_detectados})",
                "score": 99.0,
                "ms": ms,
            }"""

nova_chamada = """        modulos_detectados = self._detectar_modulos_solicitados(prompt)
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
            }"""

# 4. Expansão dos gatilhos do Chat (incluindo projeto, pacote, modular)
antigo_gatilhos = """        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "pipeline", "monte"
        ))"""

novo_gatilhos = """        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar",
            "como fazer", "crie", "gere", "programa", "pipeline", "monte",
            "projeto", "pacote", "modular", "modulo", "módulo"
        ))"""

conteudo = conteudo.replace(antigo_detectar, novo_detectar)
conteudo = conteudo.replace("    def processar_pedido(self, prompt: str) -> dict:", metodo_multiprojeto + "\n    def processar_pedido(self, prompt: str) -> dict:")
conteudo = conteudo.replace(antigo_chamada, nova_chamada)
conteudo = conteudo.replace(antigo_gatilhos, novo_gatilhos)

# Remove qualquer caractere BOM residual caso ainda exista
conteudo = conteudo.lstrip("\ufeff")

try:
    ast.parse(conteudo)
    ARQ_TARGET.write_text(conteudo, encoding="utf-8")
    print("✅ Chat_MEA.py ATUALIZADO E SINCRONIZADO COM SUCESSO!")
except SyntaxError as e:
    print(f"❌ ERRO DE AST: {e}")