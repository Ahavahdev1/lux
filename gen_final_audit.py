from pathlib import Path

# Injeta a funcao de log no runtime compartilhado
runtime_p = Path("scripts_gerados/vault_cbs_pkg/runtime_cobol.go")
rt_txt = runtime_p.read_text(encoding="utf-8")
new_runtime = rt_txt.replace(
    'func cobolCall(mod string, args ...interface{}) {}',
    'func cobolCall(mod string, args ...interface{}) { fmt.Printf("[TRACE] CALL: %s\\n", mod) }'
)
runtime_p.write_text(new_runtime, encoding="utf-8")

# Agora executa o runner que ja esta validado e funcional
print("[*] Executando suíte com auditoria ativada...")
import subprocess
# Ajustamos o timeout e usamos o executor que ja compila tudo corretamente
proc = subprocess.run(["go", "run", "."], cwd=Path("scripts_gerados/vault_cbs_pkg"), capture_output=True, text=True)
log = proc.stdout + proc.stderr
Path("AUDIT_REPORT.md").write_text(f"# Auditoria de Rastro - TEST-ACCTMGMT\n\n```\n{log}\n```", encoding="utf-8")

print("[+] Auditoria gerada: AUDIT_REPORT.md")
# Filtra o log para mostrar apenas as chamadas do teste que voce quer
traces = [l for l in log.splitlines() if "[TRACE]" in l]
print("\n=== RASTRO DE EXECUÇÃO (CALLS) ===")
for t in traces[:20]:
    print(t)
