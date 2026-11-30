# -*- coding: utf-8 -*-
"""
==============================================================================
ENXAME TÁTICO DE BORDA — SIMULAÇÃO DISTRIBUÍDA DE MULTI-NÓS (MESH P2P)
Abordagem: Leitura em Memória / Zero File Locks / Totalmente Multiplataforma
Ambiente: Air-Gapped / Enxame Autônomo / Zero Dependências Externas
==============================================================================
"""

import time
import sqlite3
import hashlib
import hmac
import zlib
import json
import os

MASTER_DB = "teatro_operacoes_master.db"

def limpar_ambiente():
    if os.path.exists(MASTER_DB):
        try: os.remove(MASTER_DB)
        except: pass
    for i in range(1, 15):
        db_name = f"no_unidade_tack_{i:02d}.db"
        for f in [db_name, db_name + "-wal", db_name + "-shm"]:
            if os.path.exists(f):
                try: os.remove(f)
                except: pass

class NoEnxameTatico:
    def __init__(self, node_id: str):
        self.node_id = node_id
        self.db_path = f"no_{node_id.lower()}.db"
        self.__chave_privada = hashlib.sha256(f"SEED_{node_id}_MILITAR_KEY".encode()).digest()
        self.chave_publica = hashlib.sha256(self.__chave_privada).hexdigest()
        self.inicializar_banco_local()

    def inicializar_banco_local(self):
        if os.path.exists(self.db_path):
            try: os.remove(self.db_path)
            except: pass
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode = WAL;")
        cur.execute("PRAGMA synchronous = NORMAL;")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS logs_tacticos (
                node_origem TEXT NOT NULL,
                seq_id INTEGER NOT NULL,
                assinatura_digital TEXT NOT NULL,
                metadados_json TEXT NOT NULL,
                PRIMARY KEY (node_origem, seq_id)
            )
        """)
        conn.commit()
        conn.close()

    def gerar_telemetria_autonoma(self, quantidade_pacotes: int):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode = WAL;")
        
        payload_base = f"TELEMETRIA_ENXAME_UNIDADE_{self.node_id}_STATUS_OK_SECURE".encode()
        
        for i in range(1, quantidade_pacotes + 1):
            p_comp = zlib.compress(payload_base)
            assinatura = hmac.new(self.__chave_privada, p_comp, hashlib.sha256).hexdigest()
            
            metadados = {
                "node_id": self.node_id,
                "seq": i,
                "bytes_orig": len(payload_base),
                "bytes_comp": len(p_comp),
                "hash_sig": assinatura,
                "timestamp_ns": time.time_ns()
            }
            json_meta = json.dumps(metadados)
            
            cur.execute(
                "INSERT OR REPLACE INTO logs_tacticos (node_origem, seq_id, assinatura_digital, metadados_json) VALUES (?, ?, ?, ?)",
                (self.node_id, i, assinatura, json_meta)
            )
        conn.commit()
        conn.close()

def executar_simulacao_enxame():
    print("=" * 95)
    print("🐝 ENXAME TÁTICO — SIMULAÇÃO DE MULTI-NÓS DESCONECTADOS (MESH P2P)")
    print("=" * 95)
    limpar_ambiente()

    total_nos = 10                  
    pacotes_por_no = 2_000          
    total_geral_esperado = total_nos * pacotes_por_no

    print(f"📦 Configuração do Enxame : {total_nos} nós táticos ativos.")
    print(f"📊 Carga por Nó           : {pacotes_por_no:,} pacotes criptografados.")
    print(f"🎯 Carga Total Combinada  : {total_geral_esperado:,} pacotes no teatro de operações.\n")

    print("🔄 [FASE 1] Nós operando de forma isolada em campo (geração paralela)...")
    t_inicio = time.perf_counter()
    
    enxame_nos = []
    for i in range(1, total_nos + 1):
        node_id = f"UNIDADE_TACK_{i:02d}"
        no = NoEnxameTatico(node_id)
        no.gerar_telemetria_autonoma(pacotes_por_no)
        enxame_nos.append(no)
        
    t_geracao = time.perf_counter() - t_inicio
    print(f"⚡ Enxame gerou e assinou {total_geral_esperado:,} pacotes em {t_geracao:.4f} segundos.")

    print("\n📡 [FASE 2] Reconectando enxame: Fundindo bancos via leitura otimizada em lote...")
    
    if os.path.exists(MASTER_DB): 
        try: os.remove(MASTER_DB)
        except: pass

    conn_master = sqlite3.connect(MASTER_DB)
    cur_master = conn_master.cursor()
    cur_master.execute("PRAGMA journal_mode = WAL;")
    cur_master.execute("PRAGMA synchronous = NORMAL;")
    cur_master.execute("""
        CREATE TABLE logs_tacticos (
            node_origem TEXT NOT NULL,
            seq_id INTEGER NOT NULL,
            assinatura_digital TEXT NOT NULL,
            metadados_json TEXT NOT NULL,
            PRIMARY KEY (node_origem, seq_id)
        )
    """)
    conn_master.commit()

    t_merge_inicio = time.perf_counter()

    # Sincronização limpa: Lê os dados do arquivo do nó e injeta em lote no Master (Sem File Locks)
    for no in enxame_nos:
        conn_no = sqlite3.connect(no.db_path)
        cur_no = conn_no.cursor()
        cur_no.execute("SELECT node_origem, seq_id, assinatura_digital, metadados_json FROM logs_tacticos;")
        registros = cur_no.fetchall()
        conn_no.close() # Fecha imediatamente o banco do nó, liberando o disco do SO

        # Insere em transação única otimizada no Master
        cur_master.executemany("""
            INSERT OR IGNORE INTO logs_tacticos (node_origem, seq_id, assinatura_digital, metadados_json) 
            VALUES (?, ?, ?, ?);
        """, registros)
        conn_master.commit()

    t_merge_fim = time.perf_counter() - t_merge_inicio

    cur_master.execute("SELECT COUNT(DISTINCT node_origem) FROM logs_tacticos;")
    nos_validados = cur_master.fetchone()[0]

    cur_master.execute("SELECT COUNT(*) FROM logs_tacticos;")
    registros_totais = cur_master.fetchone()[0]

    conn_master.close()

    limpar_ambiente()

    print("=" * 95)
    print("📊 RELATÓRIO DE CONVERGÊNCIA DO ENXAME TÁTICO")
    print("=" * 95)
    print(f"🌐 Nós Distintos Sincronizados : {nos_validados} de {total_nos} esperados.")
    print(f"📦 Registros Totais no Enxame   : {registros_totais:,} pacotes unificados.")
    print(f"⏱️ Tempo de Fusão Mesh P2P      : {t_merge_fim:.4f} segundos.")
    print(f"🔥 Velocidade de Sincronização  : {(registros_totais / t_merge_fim):,.2f} registros/segundo.")
    print("=" * 95)
    
    if registros_totais == total_geral_esperado:
        print("✅ SUCESSO ABSOLUTO: O enxame convergiu perfeitamente sem perda de dados ou conflitos.")
    else:
        print("❌ ALERTA: Divergência na contagem de pacotes do enxame.")
    print("=" * 95)

if __name__ == "__main__":
    executar_simulacao_enxame()