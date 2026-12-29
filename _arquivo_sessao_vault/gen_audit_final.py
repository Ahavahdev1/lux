from pathlib import Path
import subprocess

pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
# 1. Injeta o Log de Rastro no runtime
runtime = (pkg_dir / "runtime_cobol.go").read_text(encoding="utf-8")
new_runtime = runtime.replace(
    'func cobolCall(mod string, args ...interface{}) {}',
    'func cobolCall(mod string, args ...interface{}) { fmt.Printf("[TRACE] CALL: %s\\n", mod) }'
)
(pkg_dir / "runtime_cobol.go").write_text(new_runtime, encoding="utf-8")

# 2. Corrige o registry para ter um main único e limpo
(pkg_dir / "main_test.go").write_text('package main\nfunc main() {\n    cobolIsamReset()\n    Executar_TestAcctmgmt()\n}\n', encoding="utf-8")

# 3. Build único (agora o main esta isolado no main_test.go)
print("[*] Compilando suite de auditoria...")
subprocess.run(["go", "build", "-o", "audit.exe", "."], cwd=str(pkg_dir), check=True)

# 4. Roda e captura o rastro (log)
proc = subprocess.run([str(pkg_dir / "audit.exe")], capture_output=True, text=True)
audit_log = proc.stdout + proc.stderr
Path("AUDIT_REPORT.md").write_text(f"# Auditoria de Rastro - TEST-ACCTMGMT\n\n```\n{audit_log}\n```", encoding="utf-8")

print("[+] Auditoria gerada: AUDIT_REPORT.md")
print(audit_log[:500]) # Mostra o comeco do rastro
