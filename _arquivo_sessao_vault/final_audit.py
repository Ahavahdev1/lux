import subprocess
from pathlib import Path

pkg = Path("scripts_gerados/vault_cbs_pkg")

# Build limpo: apenas o main_test.go e os outros modulos
subprocess.run(["go", "build", "-o", "audit.exe", "main_test.go", "registry.go", "runtime_cobol.go", "types_shared.go"], cwd=str(pkg), check=True)

proc = subprocess.run([str(pkg / "audit.exe")], capture_output=True, text=True)
audit_log = proc.stdout + proc.stderr
Path("AUDIT_REPORT.md").write_text(f"# Auditoria de Rastro - TEST-ACCTMGMT\n\n```\n{audit_log}\n```", encoding="utf-8")

print("[+] Auditoria gerada: AUDIT_REPORT.md")
print(audit_log[:500])
