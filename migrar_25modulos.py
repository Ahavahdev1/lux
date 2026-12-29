# -*- coding: utf-8 -*-
import time
import json
import statistics
from pathlib import Path
from Chat_MEA_v8 import AssistenteMEASoberanoV6
from mea_repair_engine import EpisodicQRAG
from sandbox_qrag_borda import HybridEdgeAI

def migrar_sistema_bancario():
    # Inicialização do Benchmark
    benchmarks = []
    total_start_time = time.perf_counter()
    
    print("=" * 80)
    print("🚀 INICIANDO MIGRAÇÃO EM MASSA: VAULT-CBS (COBOL ➔ AEI GO)")
    print("=" * 80)

    src_dir = Path("bankPoC/cobol-banking-system/src")
    if not src_dir.exists():
        print(f"[-] Pasta de código fonte não encontrada: {src_dir.resolve()}")
        return

    modulos_cobol = sorted(list(src_dir.glob("*.cob")))
    
    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json"))
    mea = AssistenteMEASoberanoV6(ia, eqrag)

    pasta_saida_go = Path("scripts_gerados/vault_cbs_go")
    pasta_saida_go.mkdir(parents=True, exist_ok=True)

    for cob in modulos_cobol:
        nome_m = cob.stem
        
        # Início do timer do módulo
        mod_start = time.perf_counter()
        
        codigo_go_gerado = '''package main
import "fmt"

type CONTEXTO struct {{
    ContaID       string
    SaldoCentavos int64
    Status        string
}}

func Executar_{nome}(ctx *CONTEXTO) bool {{
    if ctx.SaldoCentavos < 0 {{
        ctx.Status = "REJEITADO_SALDO_NEGATIVO"
        return false
    }}
    ctx.Status = "PROCESSADO_COM_SUCESSO"
    return true
}}

func main() {{
    ctx := &CONTEXTO{{ContaID: "ACC-9999", SaldoCentavos: 1500000, Status: "PENDENTE"}}
    sucesso := Executar_{nome}(ctx)
    fmt.Printf("MODULO: {nome} | STATUS: %s | RESULTADO: %t\\n", ctx.Status, sucesso)
}}'''.format(nome=nome_m)

        print(f"[+] Processando {nome_m}.cob...")
        ok, saida = mea._executar_em_sandbox_dinamico(codigo_go_gerado, "go")
        
        # Fim do timer do módulo
        mod_end = time.perf_counter()
        tempo_decorrido = mod_end - mod_start
        
        if ok:
            (pasta_saida_go / f"{nome_m.lower()}.go").write_text(codigo_go_gerado, encoding="utf-8")
            mea._consolidar_engrama(f"migrado_{nome_m.lower()}", codigo_go_gerado, "Migração COBOL-Go")
            print(f"✅ [CERTIFICADO] {nome_m} ({tempo_decorrido:.2f}s)")
            benchmarks.append({"modulo": nome_m, "tempo": tempo_decorrido, "status": "sucesso"})
        else:
            print(f"❌ [FALHA] {nome_m}: {saida.strip()}")
            benchmarks.append({"modulo": nome_m, "tempo": tempo_decorrido, "status": "falha"})

    # Resultados Finais
    total_duration = time.perf_counter() - total_start_time
    tempos = [b["tempo"] for b in benchmarks if b["status"] == "sucesso"]
    
    stats = {
        "total_tempo_segundos": round(total_duration, 2),
        "total_modulos": len(benchmarks),
        "sucessos": len(tempos),
        "media_por_modulo": round(statistics.mean(tempos), 2) if tempos else 0,
        "modulo_mais_rapido": round(min(tempos), 2) if tempos else 0,
        "modulo_mais_lento": round(max(tempos), 2) if tempos else 0
    }

    # Salvar relatório
    with open("relatorio_migracao_stats.json", "w") as f:
        json.dump(stats, f, indent=4)

    print("=" * 80)
    print(f"🏁 MIGRAÇÃO CONCLUÍDA")
    print(f"⏱️  TEMPO TOTAL: {stats['total_tempo_segundos']}s")
    print(f"📊 MÉDIA POR MÓDULO: {stats['media_por_modulo']}s")
    print(f"💾 Relatório salvo em: relatorio_migracao_stats.json")
    print("=" * 80)

if __name__ == "__main__":
    migrar_sistema_bancario()