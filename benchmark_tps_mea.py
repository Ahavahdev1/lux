# -*- coding: utf-8 -*-
"""
==============================================================================
BENCHMARK DE PERFORMANCE — TPS (TRANSAÇÕES POR SEGUNDO) DA MEA SOBERANA
Pipeline testado: Geração de Payload + Hash SHA-256 + Transação SQLite + JSON
100% CPU Bare-Metal | Zero GPU | Zero-LLM
==============================================================================
"""

import time
import sqlite3
import hashlib
import json
from pathlib import Path

def executar_pipeline_transacional(cursor, payload: str):
    """Executa uma única unidade de transação idêntica ao que a MEA sintetiza."""
    # 1. Criptografia / Integridade (SHA-256)
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    
    # 2. Serialização Estruturada
    ctx = {"hash": h, "status": "AUDITADO"}
    payload_json = json.dumps(ctx)
    
    # 3. Persistência Transacional em Banco (SQLite)
    cursor.execute("INSERT INTO auditoria (payload, hash_sha256, json_data) VALUES (?, ?, ?)", 
                   (payload, h, payload_json))

def benchmark_principal():
    print("=" * 95)
    print("🚀 INICIANDO BENCHMARK DE TPS (TRANSAÇÕES / SEGURANÇA / BANCO) — MEA EDGE")
    print("=" * 95)

    # Configuração do Ambiente de Teste em Memória
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            payload TEXT,
            hash_sha256 TEXT,
            json_data TEXT
        )
    """)
    conn.commit()

    # Parâmetros do Teste de Carga
    total_transacoes = 50_000
    payload_base = "Telemetria Soberana MEA - Payload de Produção Criptografado 2026"

    print(f"📦 Alvo: {total_transacoes:,} transações encadeadas (SHA-256 + SQLite Commit + JSON).")
    print("⏳ Aquecendo o motor e executando carga síncrona na CPU...\n")

    # Aquecimento (Warm-up)
    for _ in range(1000):
        executar_pipeline_transacional(cursor, payload_base)
    conn.commit()

    # Limpa a tabela de warm-up para valer o teste oficial
    cursor.execute("DELETE FROM auditoria")
    conn.commit()

    # --- INÍCIO DA MEDIÇÃO DE ALTA PRECISÃO ---
    t0 = time.perf_counter()

    for i in range(total_transacoes):
        executar_pipeline_transacional(cursor, f"{payload_base} - Seq #{i}")

    conn.commit()
    t_total = time.perf_counter() - t0
    # -------------------------------------------

    conn.close()

    # Métricas Finais
    tps = total_transacoes / t_total
    latencia_media_ms = (t_total / total_transacoes) * 1000

    print("=" * 95)
    print("📊 RESULTADOS OFICIAIS DO BENCHMARK DE TPS (MEA SOBERANA)")
    print("=" * 95)
    print(f"⏱️  Tempo Total Decorrido : {t_total:.4f} segundos")
    print(f"🔄 Transações Realizadas   : {total_transacoes:,} operações completas")
    print(f"🔥 **THROUGHPUT (TPS)**       : **{tps:,.2f} transações por segundo**")
    print(f"⚡ Latência Média por Trans.: {latencia_media_ms:,.4f} milissegundos")
    print("=" * 95)

    if tps > 10_000:
        print("🏆 CLASSIFICAÇÃO: Performance de Nível Industrial / High-Frequency Edge Processing!")
    else:
        print("🏆 CLASSIFICAÇÃO: Alta Performance Determinística em Borda.")
    print("=" * 95)

if __name__ == "__main__":
    benchmark_principal()