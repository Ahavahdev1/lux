import importlib, re, subprocess
from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")
new_dump = '''func imsDumpTree(dbName string) string {
    st := imsGetState(dbName)
    var sb strings.Builder
    var walk func(n *imsNode, depth int)
    walk = func(n *imsNode, depth int) {
        for _, ch := range n.children {
            sb.WriteString(fmt.Sprintln(fmt.Sprintf("%s[%s key=%s]", strings.Repeat("  ", depth), ch.segName, ch.key), ch.fields))
            walk(ch, depth+1)
        }
    }
    walk(st.root, 0)
    return sb.String()
}'''
txt, n = re.subn(r"func imsDumpTree\(dbName string\) string \{.*?\n\}", new_dump, txt, flags=re.S)
assert n == 1, f"esperado 1, achou {n}"
p.write_text(txt, encoding="utf-8")

import mea_vault_cobol
importlib.reload(mea_vault_cobol)
Path("_experimento_ims/go_pkg/runtime_cobol.go").write_text(mea_vault_cobol.RUNTIME_GO, encoding="utf-8")

r = subprocess.run(["go", "run", "."], cwd="_experimento_ims/go_pkg", capture_output=True, text=True, timeout=15)
out = r.stdout + r.stderr
print(out)
Path("AUDIT_IMS_REPORT.md").write_text("# Validacao Empirica COBOL + IMS DL/I -> Go (MEA)\n\n```\n" + out + "\n```\n", encoding="utf-8")
