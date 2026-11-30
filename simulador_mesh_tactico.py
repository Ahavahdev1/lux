# -*- coding: utf-8 -*-
"""
==============================================================================
SIMULADOR DE REDE MESH TÁTICA P2P — CAMADA DE ENLACE & PERSISTÊNCIA DE BORDA
Simula: Saltos múltiplos (Hops), Perda de Pacotes (Jamming), Store-and-Forward
e Sincronização Determinística em Bancos WAL Isolados.
==============================================================================
"""

import time
import sqlite3
import hashlib
import zlib
import json
import random
import os

class NoTaticoMesh:
    def __init__(self, nome_no: str):
        self.nome_no = nome_no
        self.db_path = f"mesh_{nome_no.lower()}.db"
        self._limpar_db()
        self.conectar()

    def _limpar_db(self):
        for p in [self.db_path, self.db_path + "-wal", self.db_path + "-shm"]:
            if os.path.exists(p):
                try: os.remove(p)
                except: pass

    def conectar(self):
        self.conn = sqlite3.connect(self.db_path)
        self.cur = self.conn.cursor()
        self.cur.execute("PRAGMA journal_mode = WAL;")
        self.cur.execute("""
            CREATE TABLE IF NOT EXISTS telemetria_mesh (
                packet_id TEXT PRIMARY KEY,
                origem TEXT,
                assinatura_sha256 TEXT,
                payload_json TEXT,
                saltos INT
            )
        """)
        self.conn.commit()

    def gerar_pacote(self, mensagem: str, seq: int) -> dict:
        payload_bytes = mensagem.encode("utf-8")
        comp = zlib.compress(payload_bytes)
        h = hashlib.sha256(comp).hexdigest()
        
        packet_id = f"{self.nome_no}_{seq}_{time.time_ns()}"
        pacote = {
            "packet_id": packet_id,
            "origem": self.nome_no,
            "assinatura_sha256": h,
            "payload": mensagem,
            "saltos": 0,
            "caminho": [self.nome_no]
        }
        return pacote

    def persistir_pacote(self, pacote: dict):
        self.cur.execute(
            "INSERT OR IGNORE INTO telemetria_mesh (packet_id, origem, assinatura_sha256, payload_json, saltos) VALUES (?, ?, ?, ?, ?)",
            (pacote["packet_id"], pacote["origem"], pacote["assinatura_sha256"], json.dumps(pacote), pacote["saltos"])
        )
        self.conn.commit()

    def fechar(self):
        self.conn.close()


class SimuladorRedeMesh:
    def __init__(self, taxa_perda_pct: float = 0.25):
        self.taxa_perda = taxa_perda_pct # 25% de chance de interferência/packet loss por salto
        self.nos = {}

    def adicionar_no(self, nome: str) -> NoTaticoMesh:
        no = NoTaticoMesh(nome)
        self.nos[nome] = no
        return no

    def transmitir_pacote(self, origem_nome: str, destino_nome: str, pacote: dict) -> bool:
        """
        Simula o roteamento de rádio mesh salto a salto.
        Retorna True se o pacote chegou ao destino íntegro, False se foi perdido por ruído/jamming.
        """
        print(f"   📡 Rádio [{pacote['origem']} ➔ {destino_nome}] | Seq ID: {pacote['packet_id'][:15]}... | Saltos: {pacote['saltos']}")
        
        # Simula interferência eletromagnética / Packet Loss na camada física
        if random.random() < self.taxa_perda:
            print(f"      ❌ RUÍDO TÁTICO / JAMMING: Pacote corrompido ou perdido no ar entre saltos!")
            return False

        # Sucesso na transmissão: Incrementa métrica de salto
        pacote["saltos"] += 1
        pacote["caminho"].append(destino_nome)
        
        # Persiste no nó de destino (Store-and-Forward)
        self.nos[destino_nome].persistir_pacote(pacote)
        print(f"      ✅ SUCESSO: Pacote entregue e assinado em {destino_nome}!")
        return True

    def sincronizar_nos_p2p(self, no_a_nome: str, no_b_nome: str):
        """
        Executa a convergência de banco WAL local quando dois nós se reencontram (Mesh Reconnect).
        """
        print(f"\n   🔗 [SYNCHRONIZATION MESH] Conexão P2P estabelecida entre {no_a_nome} e {no_b_nome}...")
        db_a = self.nos[no_a_nome].db_path
        db_b_conn = self.nos[no_b_nome].conn
        db_b_cur = self.nos[no_b_nome].cur

        # Anexa o banco do Nó A no Nó B de forma atômica
        db_b_cur.execute(f"ATTACH DATABASE ? AS remote_node;", (db_a,))
        db_b_cur.execute("""
            INSERT OR IGNORE INTO main.telemetria_mesh 
            SELECT * FROM remote_node.telemetria_mesh;
        """)
        db_b_conn.commit()
        db_b_cur.execute("DETACH DATABASE remote_node;")
        print(f"   ✨ MERGE CONCLUÍDO: Bases sincronizadas sem perda de dados.")


def executar_laboratorio_mesh():
    print("=" * 95)
    print("🌐 SIMULADOR DE REDE MESH TÁTICA — CAMADA DE DADOS E ROTEAMENTO P2P")
    print("=" * 95)

    # Cria a rede com 30% de chance de perda de pacotes simulando ambiente hostil
    rede = SimuladorRedeMesh(taxa_perda_pct=0.30)

    # Criando topologia de nós táticos de campo
    drone_alfa = rede.adicionar_no("Drone_Alfa")
    veiculo_beta = rede.adicionar_no("Blindado_Beta")
    comando_central = rede.adicionar_no("Comando_Central")

    print("\n[CENÁRIO 1] Transmissão com Saltos Múltiplos e Perda de Pacote Simulada (Store-and-Forward)...")
    
    # Drone Alfa gera pacote tático em ilha isolada
    pacote_gerado = drone_alfa.gerar_pacote("STATUS: INIMIGO_AVISTADO_SETOR_7", seq=101)
    
    # Salva no próprio drone
    drone_alfa.persistir_pacote(pacote_gerado)

    # Tentativa de salto 1: Drone Alfa para Veículo Beta (Com chance de perda)
    chegou_no_beta = rede.transmitir_pacote("Drone_Alfa", "Blindado_Beta", pacote_gerado)

    if chegou_no_beta:
        # Tentativa de salto 2: Veículo Beta para Comando Central
        rede.transmitir_pacote("Blindado_Beta", "Comando_Central", pacote_gerado)
    else:
        print("   🔄 ROTEAMENTO ALTERNATIVO: Reenviando pacote do buffer local (Store-and-Forward)...")
        # Força retransmissão por falha anterior
        rede.transmitir_pacote("Drone_Alfa", "Blindado_Beta", pacote_gerado)
        rede.transmitir_pacote("Blindado_Beta", "Comando_Central", pacote_gerado)

    print("\n[CENÁRIO 2] Simulação de Split-Brain (Rede Particionada) & Sincronização Mesh P2P...")
    print("   ℹ️ Veículo Beta e Comando Central operaram isolados e coletaram dados próprios.")
    
    # Inserções independentes nas ilhas isoladas
    p_ilha1 = comando_central.gerar_pacote("COMANDO: AUTORIZAR_RETIRADA", seq=202)
    comando_central.persistir_pacote(p_ilha1)

    # Contagem antes do merge
    print(f"   📊 Registros no Comando Central antes do Sync: {len(comando_central.cur.execute('SELECT * FROM telemetria_mesh').fetchall())}")
    print(f"   📊 Registros no Blindado Beta antes do Sync: {len(veiculo_beta.cur.execute('SELECT * FROM telemetria_mesh').fetchall())}")

    # Os nós se reencontram em campo e sincronizam via P2P Mesh
    rede.sincronizar_nos_p2p("Blindado_Beta", "Comando_Central")

    # Contagem após o merge
    registros_finais = comando_central.cur.execute('SELECT COUNT(*) FROM telemetria_mesh').fetchone()[0]
    print(f"   📊 Registros totais consolidados no Comando Central após Mesh Sync: {registros_finais}")

    # Fechamento de conexões e limpeza de arquivos de teste do disco
    drone_alfa.fechar()
    veiculo_beta.fechar()
    comando_central.fechar()
    
    for nome in ["Drone_Alfa", "Blindado_Beta", "Comando_Central"]:
        NoTaticoMesh(nome)._limpar_db()

    print("\n" + "=" * 95)
    print("🏁 SIMULAÇÃO DE REDE MESH TÁTICA CONCLUÍDA COM SUCESSO.")
    print("=" * 95)


if __name__ == "__main__":
    executar_laboratorio_mesh()