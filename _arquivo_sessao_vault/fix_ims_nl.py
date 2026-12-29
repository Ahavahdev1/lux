import importlib, subprocess
from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")
bad = 'sb.WriteString(fmt.Sprintf("%s[%s key=%s] %v\n",'
good = 'sb.WriteString(fmt.Sprintf("%s[%s key=%s] %v\\\\n",'
assert bad in txt, "linha nao encontrada"
p.write_text(txt.replace(bad, good, 1), encoding="utf-8")

import mea_vault_cobol
importlib.reload(mea_vault_cobol)
Path("_experimento_ims/go_pkg/runtime_cobol.go").write_text(mea_vault_cobol.RUNTIME_GO, encoding="utf-8")

r = subprocess.run(["go", "run", "."], cwd="_experimento_ims/go_pkg", capture_output=True, text=True, timeout=15)
out = r.stdout + r.stderr
print(out)
Path("AUDIT_IMS_REPORT.md").write_text("# Validacao Empirica COBOL + IMS DL/I -> Go (MEA)\n\n```\n" + out + "\n```\n", encoding="utf-8")
