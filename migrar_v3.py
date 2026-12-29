# -*- coding: utf-8 -*-
import time
import json
from pathlib import Path
from Chat_MEA_v8 import AssistenteMEASoberanoV6
from mea_repair_engine import EpisodicQRAG
from sandbox_qrag_borda import HybridEdgeAI
from cobol_transpiler_v3 import CobolToGoTranspilerV3

def run_v3():
    t_total = time.perf_counter()
    base = Path("bankPoC/cobol-banking-system")
    cobs = sorted((base / "src").glob("*.cob"))
    transpiler = CobolToGoTranspilerV3(base / "copybooks")

    ia = HybridEdgeAI()
    eqrag = EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json"))
    mea = AssistenteMEASoberanoV6(ia, eqrag)

    out_dir = Path("scripts_gerados/vault_cbs_go_v3")
    out_dir.mkdir(parents=True, exist_ok=True)

    ok_cnt = 0
    print("=" * 85)
    print("🚀 ZERO-LLM TRANSPILER v3 (FULL PROCEDURE DIVISION) -> vault_cbs_go_v3")
    print("=" * 85)
    for cob in cobs:
        t0 = time.perf_counter()
        mod_name, go_code = transpiler.transpile_module(cob)
        ok, saida = mea._executar_em_sandbox_dinamico(go_code, "go")
        dt = time.perf_counter() - t0
        loc = len(go_code.splitlines())
        todos = sum(1 for l in go_code.splitlines() if l.strip().startswith("// TODO"))
        if ok:
            ok_cnt += 1
            (out_dir / f"{mod_name.lower()}.go").write_text(go_code, encoding="utf-8")
            mea._consolidar_engrama(f"cobol_go_v3_{mod_name.lower()}", go_code, "Zero-LLM COBOL Transpiler v3", linguagem="go")
            print(f"✅ [CERTIFIED] {mod_name:<10} ({dt:.2f}s | {loc:4d} Go LOC | TODOs:{todos:2d})")
        else:
            errs = [l for l in saida.splitlines() if l.strip() and not l.startswith("#")]
            err1 = errs[0] if errs else saida.splitlines()[0]
            (out_dir / f"{mod_name.lower()}.draft.go").write_text(go_code, encoding="utf-8")
            print(f"❌ [FAIL]      {mod_name:<10} ({dt:.2f}s | {loc:4d} Go LOC | TODOs:{todos:2d}) | {err1}")
    print("=" * 85)
    print(f"🏁 v3 FULL LOGIC RESULT: {ok_cnt}/{len(cobs)} CERTIFIED in {time.perf_counter()-t_total:.2f}s")
    print("=" * 85)

if __name__ == "__main__":
    run_v3()
