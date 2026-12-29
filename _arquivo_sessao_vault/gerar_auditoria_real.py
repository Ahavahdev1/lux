import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA, RUNTIME_GO, to_go_ident
from mea_batch_suite import _with_imports

base = Path("bankPoC/cobol-banking-system")
pkg = Path("scripts_gerados/vault_cbs_pkg")
pkg.mkdir(parents=True, exist_ok=True)

# Remove qualquer *_test.go antigo que atrapalhe
for f in pkg.glob("*_test.go"):
    f.unlink(missing_ok=True)

motor = CobolToGoMotorMEA(base / "copybooks")
shared_structs, shared_names, dummy = [], set(), {}
for cpy in sorted((base / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
    for it in motor.parse_data_items(txt):
        if it.children and it.go_name not in shared_names:
            motor.emit_structs([it], shared_structs, dummy, shared_names, root_var="tmp")

# Garante pacote core intacto + RUNTIME instrumentado com [TRACE CALL] e [TRACE ISAM]
rt_traced = RUNTIME_GO.replace(
    'func cobolCall(mod string, args ...interface{}) {\n    fn, ok := cobolRegistry[strings.ToUpper(mod)]',
    'func cobolCall(mod string, args ...interface{}) {\n    fmt.Printf("  [TRACE CALL] -> %s\\n", strings.ToUpper(mod))\n    fn, ok := cobolRegistry[strings.ToUpper(mod)]',
    1,
).replace(
    'func cobolIsamOp(op, table, key string, data *string, status *string, ioErr *bool, keyOut ...*string) {',
    'func cobolIsamOp(op, table, key string, data *string, status *string, ioErr *bool, keyOut ...*string) {\n    defer func() { fmt.Printf("  [TRACE ISAM] %-9s table=%-5s key=%-14s status=%s\\n", op, table, key, *status) }()',
    1,
)
(pkg / "runtime_cobol.go").write_text(rt_traced, encoding="utf-8")
(pkg / "types_shared.go").write_text("package main\n\n" + "\n\n".join(shared_structs) + "\n", encoding="utf-8")

# Reemite mod_*.go e registry.go se necessario
cobs = [c for c in sorted((base / "src").glob("*.cob")) if c.stem.upper() != "HELLO"]
reg_lines = ["func init() {"]
for cob in cobs:
    mod_u = cob.stem.upper()
    pref = to_go_ident(mod_u) + "_"
    info = motor._build_module_ast(cob, shared_struct_names=shared_names, mod_prefix=pref)
    p_types = info["param_types"]
    reg_lines.append(f'    cobolRegister("{mod_u}", func(args ...interface{{}}) {{')
    call_args = []
    for idx, pt in enumerate(p_types):
        reg_lines.append(f"        var p{idx} {pt}")
        reg_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(args[{idx}], &p{idx}) }}")
        call_args.append(f"&p{idx}")
    reg_lines.append(f"        {info['fn_name']}({', '.join(call_args)})")
    for idx in range(len(p_types)):
        reg_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")
    reg_lines.append("    })")
    (pkg / f"mod_{mod_u.lower()}.go").write_text(_with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"]), encoding="utf-8")
reg_lines.append("}")
(pkg / "registry.go").write_text("package main\n\n" + "\n".join(reg_lines) + "\n", encoding="utf-8")

runner = pkg / "audit_runner.go"  # NAO termina com _test.go!
sections = []
try:
    for sname in ["TEST-ACCTMGMT.cob", "TEST-FILEIO.cob", "TEST-BATCH-EOD.cob"]:
        info = motor._build_module_ast(base / "tests" / sname, shared_struct_names=shared_names, mod_prefix="Tst_")
        src = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"] + f"\n\nfunc main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}")
        runner.write_text(src, encoding="utf-8")
        r = subprocess.run(["go", "run", "."], cwd=str(pkg), capture_output=True, text=True, timeout=20)
        assert r.returncode == 0, f"Falha em {sname}: {r.stdout + r.stderr}"
        out = r.stdout.strip()
        sections.append(f"## {sname}\n\n```\n" + "\n".join(out.splitlines()[:45]) + "\n...\n" + "\n".join(out.splitlines()[-8:]) + "\n```\n")
        print(f"[+] {sname} auditado OK | " + (out.splitlines()[-2] if len(out.splitlines()) >= 2 else ""))
finally:
    runner.unlink(missing_ok=True)
    # Restaura runtime_cobol.go limpo (sem spam de print nos testes normais)
    (pkg / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")

Path("AUDIT_REPORT.md").write_text("# Auditoria de Rastro (CALL + ISAM) — VAULT-CBS Go\n\n" + "\n".join(sections), encoding="utf-8")
print("\n[+] AUDIT_REPORT.md gerado com sucesso!")
print("\n--- PREVIEW AUDIT_REPORT.md ---")
print("\n".join(Path("AUDIT_REPORT.md").read_text(encoding="utf-8").splitlines()[:35]))
