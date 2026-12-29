# -*- coding: utf-8 -*-
import time
import json
import statistics
from pathlib import Path
from Chat_MEA_v8 import AssistenteMEASoberanoV6
from mea_repair_engine import EpisodicQRAG
from sandbox_qrag_borda import HybridEdgeAI
from cobol_transpiler import CobolToGoTranspiler

def migrar_vault_cbs():
    t_total = time.perf_counter()
    base = Path("bankPoC/cobol-banking-system")
    cobs = sorted((base / "src").glob("*.cob"))
    transpiler = CobolToGoTranspiler(base / "copybooks")

    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json"))
    mea = AssistenteMEASoberanoV6(ia, eqrag)

    out_dir = Path("scripts_gerados/vault_cbs_go")
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    print("=" * 80)
    print("🚀 ZERO-LLM TRANSPILER + MEA SANDBOX CERTIFICATION (VAULT-CBS 25 MODULES)")
    print("=" * 80)

    for cob in cobs:
        t0 = time.perf_counter()
        mod_name, go_code = transpiler.transpile_module(cob)
        ok, saida = mea._executar_em_sandbox_dinamico(go_code, "go")
        dt = time.perf_counter() - t0

        if ok:
            (out_dir / f"{mod_name.lower()}.go").write_text(go_code, encoding="utf-8")
            mea._consolidar_engrama(f"cobol_go_{mod_name.lower()}", go_code, "Zero-LLM COBOL Transpiler v1", linguagem="go")
            print(f"✅ [CERTIFIED] {mod_name:<10} ({dt:.2f}s) | {saida.splitlines()[-1] if saida else 'OK'}")
            results.append({"module": mod_name, "status": "ok", "time": dt})
        else:
            first_err = saida.splitlines()[0] if saida else "error"
            print(f"❌ [RETRY NEEDED] {mod_name:<10} ({dt:.2f}s) | {first_err}")
            (out_dir / f"{mod_name.lower()}.draft.go").write_text(go_code, encoding="utf-8")
            results.append({"module": mod_name, "status": "fail", "time": dt, "err": first_err})

    ok_list = [r for r in results if r["status"] == "ok"]
    total_s = time.perf_counter() - t_total
    print("=" * 80)
    print(f"🏁 PASS 1 RESULT: {len(ok_list)}/{len(results)} CERTIFIED in {total_s:.2f}s")
    print("=" * 80)
    Path("relatorio_transpilacao_v1.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

if __name__ == "__main__":
    migrar_vault_cbs()
