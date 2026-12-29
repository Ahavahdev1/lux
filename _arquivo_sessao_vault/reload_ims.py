import importlib
import mea_vault_cobol
importlib.reload(mea_vault_cobol)
from pathlib import Path
import subprocess

(Path("_experimento_ims/go_pkg/runtime_cobol.go")).write_text(mea_vault_cobol.RUNTIME_GO, encoding="utf-8")
r = subprocess.run(["go", "run", "."], cwd="_experimento_ims/go_pkg", capture_output=True, text=True, timeout=15)
out = r.stdout + r.stderr
print(out)
Path("AUDIT_IMS_REPORT.md").write_text("# Validacao Empirica COBOL + IMS DL/I -> Go (MEA)\n\n```\n" + out + "\n```\n", encoding="utf-8")
