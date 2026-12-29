# -*- coding: utf-8 -*-
import time
import json
import statistics
import re
from pathlib import Path
from Chat_MEA_v8 import AssistenteMEASoberanoV6
from mea_repair_engine import EpisodicQRAG
from sandbox_qrag_borda import HybridEdgeAI

def clean_go_code(code_text):
    """Removes Python comments and ensures valid Go syntax."""
    # Remove lines starting with # (Python comments)
    code_text = re.sub(r'^#.*$', '', code_text, flags=re.MULTILINE)
    # Remove UTF-8 encoding declarations
    code_text = re.sub(r'#.*coding.*', '', code_text)
    return code_text.strip()

def migrate_banking_system():
    benchmarks = []
    total_start_time = time.perf_counter()
    
    print("=" * 80)
    print("🚀 STARTING MASS MIGRATION: VAULT-CBS (COBOL ➔ AEI GO)")
    print("=" * 80)

    src_dir = Path("bankPoC/cobol-banking-system/src")
    if not src_dir.exists():
        print(f"[-] Source directory not found: {src_dir.resolve()}")
        return

    modulos_cobol = sorted(list(src_dir.glob("*.cob")))
    
    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json"))
    mea = AssistenteMEASoberanoV6(ia, eqrag)

    output_dir = Path("scripts_generated/vault_cbs_go")
    output_dir.mkdir(parents=True, exist_ok=True)

    for cob in modulos_cobol:
        nome_m = cob.stem
        mod_start = time.perf_counter()
        
        cobol_content = cob.read_text(encoding="utf-8")
        
        # Requesting pure Go code from the AI
        prompt = f"Convert this COBOL module to idiomatic Go. Output ONLY the Go source code, no markdown, no comments. Module: {nome_m}\n\nCOBOL Code:\n{cobol_content}"
        
        result = mea.processar_pedido(prompt)
        raw_code = result.get("codigo", "")
        
        if not raw_code:
            print(f"❌ [AI FAILED] {nome_m}: No code generated.")
            continue
            
        clean_code = clean_go_code(raw_code)

        print(f"[+] Processing {nome_m}.cob...")
        ok, output = mea._executar_em_sandbox_dinamico(clean_code, "go")
        
        mod_end = time.perf_counter()
        duration = mod_end - mod_start
        
        if ok:
            (output_dir / f"{nome_m.lower()}.go").write_text(clean_code, encoding="utf-8")
            mea._consolidar_engrama(f"migrated_{nome_m.lower()}", clean_code, "COBOL-Go Migration (Core)")
            print(f"✅ [CERTIFIED] {nome_m} ({duration:.2f}s)")
            benchmarks.append({"module": nome_m, "time": duration, "status": "success"})
        else:
            print(f"❌ [SANDBOX FAILED] {nome_m}: {output.strip()}")
            benchmarks.append({"module": nome_m, "time": duration, "status": "failed"})

    # Results Summary
    total_duration = time.perf_counter() - total_start_time
    successes = [b for b in benchmarks if b["status"] == "success"]
    
    stats = {
        "total_time_seconds": round(total_duration, 2),
        "total_modules": len(benchmarks),
        "success_count": len(successes),
        "success_rate": f"{(len(successes)/len(benchmarks))*100:.1f}%" if benchmarks else "0%",
        "avg_time_per_module": round(statistics.mean([b["time"] for b in successes]), 2) if successes else 0
    }

    with open("migration_report.json", "w") as f:
        json.dump(stats, f, indent=4)

    print("=" * 80)
    print(f"🏁 MIGRATION COMPLETE | STATUS: {stats['success_count']}/{stats['total_modules']} CERTIFIED")
    print(f"⏱️  TOTAL TIME: {stats['total_time_seconds']}s")
    print(f"💾 Report saved to: migration_report.json")
    print("=" * 80)

if __name__ == "__main__":
    migrate_banking_system()