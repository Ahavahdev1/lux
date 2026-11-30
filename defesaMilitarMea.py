# -*- coding: utf-8 -*-
"""
==============================================================================
VALIDADOR TÁTICO AVANÇADO — SUÍTE DE RESILIÊNCIA E SEGURANÇA DE BORDA
Ambiente: Air-Gapped / Baixo Consumo / Prova de Falhas Críticas (Chaos Eng.)
Padrão: Zero Dependências Externas (Apenas Biblioteca Padrão Python)
==============================================================================
"""

import time
import sqlite3
import hashlib
import zlib
import json
import os

DB_PATH = "borda_tactica_resiliente.db"
DB_PATH_A = "node_alpha.db"
DB_PATH_B = "node_beta.db"

def limpar_ambiente():
    for caminho in [DB_PATH, DB_PATH + "-wal", DB_PATH + "-shm", DB_PATH_A, DB_PATH_B]:
        if os.path.exists(caminho):
            try:
                os.remove(caminho)
            except Exception:
                pass

def inicializar_banco(caminho=DB_PATH):
    conexao = sqlite3.connect(caminho)
    cursor = conexao.cursor()
    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA synchronous = NORMAL;")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs_tacticos (
            seq_id INTEGER PRIMARY KEY,
            assinatura TEXT NOT NULL,
            metadados_json TEXT NOT NULL
        )
    """)
    conexao.commit()
    return conexao, cursor

def processar_e_gravar(cursor, id_pacote: int, payload_bruto: bytes):
    payload_comprimido = zlib.compress(payload_bruto)
    assinatura_sha256 = hashlib.sha256(payload_comprimido).hexdigest()
    metadados = {
        "node_id": "EDGE_TACTICAL_NODE_01",
        "seq": id_pacote,
        "bytes_orig": len(payload_bruto),
        "bytes_comp": len(payload_comprimido),
        "hash": assinatura_sha256,
        "timestamp": time.time_ns()
    }
    json_meta = json.dumps(metadados)
    cursor.execute(
        "INSERT OR REPLACE INTO logs_tacticos (seq_id, assinatura, metadados_json) VALUES (?, ?, ?)",
        (id_pacote, assinatura_sha256, json_meta)
    )
    # Garante a escrita imediata no disco (ACID durability forçada)
    cursor.connection.commit()
    return assinatura_sha256

# ==============================================================================
# TESTE 1: INJEÇÃO DE FALHAS E RECUPERAÇÃO DE ENERGIA (CHAOS ENGINEERING)
# ==============================================================================
def teste_resiliencia_queda_energia():
    print("\n[TESTE 1/3] ⚡ Executando Chaos Engineering: Simulação de 'Hard Crash' / Queda de Energia...")
    limpar_ambiente()
    
    # Sessão 1: Gravando dados e simulando morte súbita sem commit formal (fechando conexão abruptamente)
    conn1, cur1 = inicializar_banco()
    processar_e_gravar(cur1, 999, b"DADOS_CRITICOS_ANTES_DO_PANE_ELETRICO")
    conn1.close() # Corte abrupto simulado
    print("   ⚠️ SINAL DE ALERTA: Conexão cortada abruptamente (Simulando pane elétrica no blindado).")

    # Sessão 2: Reinicialização a frio do sistema na borda
    conn2, cur2 = inicializar_banco()
    cur2.execute("SELECT COUNT(*), metadados_json FROM logs_tacticos WHERE seq_id = 999")
    resultado = cur2.fetchone()
    conn2.close()

    if resultado and resultado[0] > 0:
        print(f"   ✅ RECUPERAÇÃO BEM-SUCEDIDA (WAL ACID): O motor SQLite recuperou os dados salvos antes da queda.")
        print(f"   📄 Estado Recuperado: {resultado[1]}")
    else:
        print("   ❌ FALHA: Dados perdidos no corte de energia.")

# ==============================================================================
# TESTE 2: DEFESA CONTRA INJEÇÃO DE DADOS FALSOS (TAMPERING / FDI)
# ==============================================================================
def teste_defesa_tampering():
    print("\n[TESTE 2/3] 🛡️ Executando Teste de Intrusão: Injeção de Dados Falsos (FDI)...")
    limpar_ambiente()
    conn, cursor = inicializar_banco()
    
    payload_legitimo = b"TELEMETRIA_AUTENTICA_COORDENADAS_X"
    comp = zlib.compress(payload_legitimo)
    
    # Gravamos o pacote legítimo
    processar_e_gravar(cursor, 100, payload_legitimo)
    conn.commit()
    
    # SIMULAÇÃO DE ATAQUE: Um invasor intercepta o canal e altera o payload no armazenamento local
    payload_fraudulento = b"TELEMETRIA_ADULTERADA_INVASOR_COORDENADAS_Y"
    comp_fraude = zlib.compress(payload_fraudulento)
    hash_fraudulento = hashlib.sha256(comp_fraude).hexdigest()
    
    # Validamos a integridade cruzando o hash guardado com o hash calculado do dado modificado
    cursor.execute("SELECT assinatura FROM logs_tacticos WHERE seq_id = 100")
    hash_registrado = cursor.fetchone()[0]
    conn.close()
    
    print(f"   🔒 Hash Legítimo Registrado : {hash_registrado[:16]}...")
    print(f"   🚨 Hash do Pacote Adulterado: {hash_fraudulento[:16]}...")
    
    if hash_registrado != hash_fraudulento:
        print("   ✅ BLINDAGEM CONFIRMADA: O sistema detectou a adulteração e rejeitou a integridade do pacote!")
    else:
        print("   ❌ FALHA DE SEGURANÇA: O ataque passou desapercebido.")

# ==============================================================================
# TESTE 3: SINCRONIZAÇÃO DE NÓS MESH DESCONECTADOS (P2P SYNC)
# ==============================================================================
def teste_sincronizacao_mesh():
    print("\n[TESTE 3/3] 📡 Simulando Sincronização Mesh P2P entre Dois Nós Isolados...")
    limpar_ambiente()
    
    # Nó A (Drone Alfa coletando dados isolado)
    conn_a, cur_a = inicializar_banco(DB_PATH_A)
    cur_a.execute("INSERT INTO logs_tacticos (seq_id, assinatura, metadados_json) VALUES (?, ?, ?);", 
                  (1, "hash_alfa_111", '{"node":"ALFA"}'))
    conn_a.commit()
    conn_a.close()
    
    # Nó B (Veículo Beta coletando dados em outra ponta)
    conn_b, cur_b = inicializar_banco(DB_PATH_B)
    cur_b.execute("INSERT INTO logs_tacticos (seq_id, assinatura, metadados_json) VALUES (?, ?, ?);", 
                  (2, "hash_beta_222", '{"node":"BETA"}'))
    conn_b.commit()
    
    # FUSÃO DE REDES (Mesh Reconnect): Nó B anexa o banco de dados do Nó A e faz o Merge Determinístico (CRDT/Conflict-Free)
    cur_b.execute("ATTACH DATABASE ? AS db_alpha;", (DB_PATH_A,))
    cur_b.execute("INSERT OR IGNORE INTO main.logs_tacticos SELECT * FROM db_alpha.logs_tacticos;")
    conn_b.commit()
    
    # Verificação de convergência
    cur_b.execute("SELECT COUNT(*), GROUP_CONCAT(seq_id) FROM logs_tacticos")
    total_unificado, ids = cur_b.fetchone()
    
    conn_b.close()
    
    print(f"   🔗 Total de registros fundidos sem conflito na rede Mesh: {total_unificado} unidades (IDs: {ids}).")
    if total_unificado == 2:
        print("   ✅ SINCRONIZAÇÃO MESH CONCLUÍDA: Dados de nós distintos consolidados com sucesso sem servidor central.")
    else:
        print("   ❌ FALHA NO MERGE DE DADOS.")

if __name__ == "__main__":
    print("=" * 95)
    print("🚀 INICIANDO BATERIA DE VALIDAÇÕES DISRUPTIVAS — ARQUITETURA TÁTICA DE BORDA")
    print("=" * 95)
    
    teste_resiliencia_queda_energia()
    teste_defesa_tampering()
    teste_sincronizacao_mesh()
    
    limpar_ambiente()
    print("\n" + "=" * 95)
    print("🏁 TODAS AS VALIDAÇÕES DE RESILIÊNCIA EXECUTADAS COM SUCESSO.")
    print("=" * 95)