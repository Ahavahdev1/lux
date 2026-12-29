from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
ach = (base / "tests/TEST-ACHRECV.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
print("=== TEST-ACHRECV.cob (668-680) ===")
for i in range(667, 682):
    print(f"  {i+1:4d}: {ach[i]}")

motor = CobolToGoMotorMEA(base / "copybooks")
shared = set()
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children: shared.add(it.go_name)

# Imprime exatamente como runner_test_main.go gera para TEST-CIFMGMT
info = motor._build_module_ast(base / "tests/TEST-CIFMGMT.cob", shared_struct_names=shared, mod_prefix="Tst_")
src_test = _with_imports(
    "\n\n".join(info["structs"]) + "\n\n"
    + info["func_src"] + "\n\n"
    + f"func main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}"
).splitlines()
print("\n=== runner_test_main.go TEST-CIFMGMT (125-136) ===")
for i in range(124, 138):
    print(f"  {i+1:4d}: {src_test[i]}")
