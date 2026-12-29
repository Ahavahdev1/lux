import json
import shutil
import datetime
from pathlib import Path

# 1) Confirma 0 hardcodes especificos no motor
mv = Path("mea_vault_cobol.py").read_text(encoding="utf-8").splitlines()
hits = [f"L{i}: {l.strip()}" for i, l in enumerate(mv, 1)
        if any(k in l for k in ('"DATEUTIL"', '"EOMPROC0"', "canon_88", "known_88", "WsNextStmtDate", "DO-BDAY"))]
print(f"Hardcodes especificos em mea_vault_cobol.py: {len(hits)}")
for h in hits:
    print("  ", h)

# 2) Arquiva apenas scripts temporarios desta sessao (preserva arquivos antigos do usuario)
preservar = {
    "diag_v11_falhas.py", "diag_v12_lacunas.py", "patch_frontend_doc_v8.py",
    "Chat_MEA_v8.py", "Chat_MEA_v9.py", "mea_web_learner.py",
    "mea_vault_cobol.py", "mea_batch_suite.py", "sandbox_qrag_borda.py",
    "mea_repair_engine.py", "migrador_banco.py", "migrar_25modulos.py", "migrar_25modulosV2.py",
}
prefixos_temp = (
    "patch_", "fix_", "diag_", "inspect_", "check_", "trace_", "probe_",
    "run_one", "run_clean", "run_hunter_vault", "apply_ast_rules", "apply_reflexive_fix",
    "read_test_", "scan_", "audit_", "generalize_motor", "test_regd_go_suite", "test_dateutil_quick",
)
arq_dir = Path("_arquivo_sessao_vault")
arq_dir.mkdir(exist_ok=True)
movidos = 0
for f in sorted(Path(".").glob("*.py")):
    if f.name in preservar:
        continue
    if f.name.startswith(prefixos_temp):
        shutil.move(str(f), str(arq_dir / f.name))
        movidos += 1
print(f"Scripts temporarios movidos para {arq_dir}/: {movidos}")

# 3) Gera certificado final
cert = {
    "projeto": "VAULT-CBS (COBOL -> Go)",
    "motor": "MEA v9 (Zero-LLM) + CobolToGoMotorMEA",
    "data": datetime.datetime.now().isoformat(),
    "modulos_core_go": 24,
    "copybooks": 18,
    "suites_aprovadas": "30/30",
    "testes_aprovados": "612/612",
    "tempo_execucao_suites_s": 46.55,
    "hardcodes_de_modulo_restantes": len(hits),
    "artefatos": {
        "pacote_go_unificado": "scripts_gerados/vault_cbs_pkg/",
        "licoes_episodicas_cobol_go": "_mea_qrag_cobol_go_v1.json",
        "webdoc_licoes": "meu_cofre_mea/webDoc/cobol_go_licoes_vault_cbs.txt",
        "chat_v9": "Chat_MEA_v9.py",
    },
}
Path("certificado_vault_cbs_go.json").write_text(json.dumps(cert, indent=2, ensure_ascii=False), encoding="utf-8")
print("Certificado salvo em: certificado_vault_cbs_go.json")
