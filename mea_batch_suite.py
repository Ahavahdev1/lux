# -*- coding: utf-8 -*-
import re
import subprocess
import time
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA, RUNTIME_GO, to_go_ident


def _with_imports(body: str) -> str:
    syms = {"fmt": "fmt.Sprint", "strings": "strings.TrimSpace", "strconv": "strconv.Atoi", "math": "math.Abs", "time": "time.Now"}
    imps, guards = [], []
    for pkg, sym in syms.items():
        if f"{pkg}." in body:
            imps.append(f'    "{pkg}"')
            guards.append(f"var _ = {sym}")
    if "big." in body:
        imps.append('    "math/big"')
        guards.append("var _ = big.NewRat")
    imp_blk = "import (\n" + "\n".join(imps) + "\n)\n\n" + "\n".join(guards) + "\n\n" if imps else ""
    return "package main\n\n" + imp_blk + body + "\n"

def executar_todas_30_suites():
    t0_all = time.perf_counter()
    base = Path("bankPoC/cobol-banking-system")
    motor = CobolToGoMotorMEA(base / "copybooks")
    pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
    pkg_dir.mkdir(parents=True, exist_ok=True)

    # 1) Gera structs compartilhadas dos 18 copybooks
    shared_structs = []
    shared_names = set()
    dummy_sym = {}
    for cpy in sorted((base / "copybooks").glob("*.cpy")):
        txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8", errors="ignore")))
        items = motor.parse_data_items(txt)
        for it in items:
            if it.children and it.go_name not in shared_names:
                motor.emit_structs([it], shared_structs, dummy_sym, shared_names, root_var="tmp")

    (pkg_dir / "go.mod").write_text("module vaultcbs\n\ngo 1.21\n", encoding="utf-8")
    (pkg_dir / "go.mod").write_text("module vaultcbs\n\ngo 1.21\n", encoding="utf-8")
    (pkg_dir / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")
    (pkg_dir / "types_shared.go").write_text("package main\n\n" + "\n\n".join(shared_structs) + "\n", encoding="utf-8")

    # 2) Gera todos os 24 modulos bancarios com registro no cobolRegistry
    cobs = [c for c in sorted((base / "src").glob("*.cob")) if c.stem.upper() != "HELLO"]
    reg_lines = ["func init() {"]
    for cob in cobs:
        mod_u = cob.stem.upper()
        pref = to_go_ident(mod_u) + "_"
        info = motor._build_module_ast(cob, shared_struct_names=shared_names, mod_prefix=pref)

        # Wrapper que usa cobolCopyStruct para ligar WS-* do chamador ao LS-* do modulo
        p_types = info["param_types"]
        wrap_lines = [f'    cobolRegister("{mod_u}", func(args ...interface{{}}) {{']
        call_args = []
        for idx, pt in enumerate(p_types):
            wrap_lines.append(f"        var p{idx} {pt}")
            wrap_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(args[{idx}], &p{idx}) }}")
            call_args.append(f"&p{idx}")
        wrap_lines.append(f"        {info['fn_name']}({', '.join(call_args)})")
        for idx in range(len(p_types)):
            wrap_lines.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")
        wrap_lines.append("    })")
        reg_lines.extend(wrap_lines)

        mod_file = _with_imports("\n\n".join(info["structs"]) + "\n\n" + info["func_src"])
        (pkg_dir / f"mod_{mod_u.lower()}.go").write_text(mod_file, encoding="utf-8")

    reg_lines.append("}")
    (pkg_dir / "registry.go").write_text("package main\n\n" + "\n".join(reg_lines) + "\n", encoding="utf-8")

    # Compila o pacote core uma unica vez como verificacao
    core_files = [str(f) for f in sorted(pkg_dir.glob("*.go")) if not f.name.startswith("runner_")]
    # go build com todos os arquivos do pacote:
    for old_m in pkg_dir.glob("*.go"):
        if old_m.name.startswith(("runner_", "probe_", "main_")):
            old_m.unlink(missing_ok=True)
    (pkg_dir / "main_stub.go").write_text('package main\nfunc main() {}\n', encoding="utf-8")
    b_res = subprocess.run(["go", "build", "."], cwd=str(pkg_dir), capture_output=True, text=True)
    (pkg_dir / "main_stub.go").unlink(missing_ok=True)
    if (pkg_dir / "_core_check.exe").exists():
        (pkg_dir / "_core_check.exe").unlink(missing_ok=True)

    print("=" * 90)
    print("🧪 MEA v9 — EXECUCAO EM LOTE DAS 30 SUITES OFICIAIS VAULT-CBS (GO LINKED)")
    print("=" * 90)
    if b_res.returncode != 0:
        print("[-] Falha ao compilar pacote core unificado:")
        print((b_res.stdout + b_res.stderr)[:1500])
        return
    print(f"[+] Pacote core unificado (24 modulos + 18 copybooks + big.Rat + ISAM) compilado OK!")

    # 3) Roda cada uma das 30 suites TEST-*.cob contra o pacote core
    suites = sorted((base / "tests").glob("TEST-*.cob"))
    tot_suites_ok, tot_pass, tot_tests = 0, 0, 0
    runner_go = pkg_dir / "runner_test_main.go"

    for s in suites:
        t0 = time.perf_counter()
        info = motor._build_module_ast(s, shared_struct_names=shared_names, mod_prefix="Tst_")
        src_test = _with_imports(
            "\n\n".join(info["structs"]) + "\n\n"
            + info["func_src"] + "\n\n"
            + f"func main() {{\n    cobolIsamReset()\n    {info['fn_name']}()\n}}"
        )
        runner_go.write_text(src_test, encoding="utf-8")
        proc = subprocess.Popen(["go", "run", "."], cwd=str(pkg_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="ignore")
        try:
            out, _ = proc.communicate(timeout=8)
            dt = time.perf_counter() - t0
            class _R: pass
            r = _R(); r.returncode = proc.returncode
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            try: proc.communicate(timeout=2)
            except Exception: pass
            print(f"⏱️ [{s.stem:<16}] TIMEOUT (>8s - killed tree)")
            runner_go.unlink(missing_ok=True)
            continue
        m_res = re.search(r"RESULTS:\s*(\d+)\s*/\s*(\d+)\s*PASSED", out)
        if r.returncode == 0 and m_res:
            p_cnt, t_cnt = int(m_res.group(1)), int(m_res.group(2))
            tot_pass += p_cnt
            tot_tests += t_cnt
            if p_cnt == t_cnt and t_cnt > 0:
                tot_suites_ok += 1
                print(f"✅ [{s.stem:<16}] {p_cnt:3d}/{t_cnt:3d} PASSED ({dt:.2f}s)")
            else:
                print(f"⚠️ [{s.stem:<16}] {p_cnt:3d}/{t_cnt:3d} PASSED ({dt:.2f}s)")
        elif r.returncode == 0:
            print(f"✅ [{s.stem:<16}] EXECUTADO ({dt:.2f}s) | {out.strip().splitlines()[-1] if out.strip() else 'OK'}")
        else:
            errs = [l for l in out.splitlines() if l.strip() and not l.startswith("#")]
            print(f"❌ [{s.stem:<16}] COMPILE/RUN ERR ({dt:.2f}s) | {errs[0] if errs else out[:120]}")
        runner_go.unlink(missing_ok=True)

    print("=" * 90)
    print(f"🏁 PLACAR GERAL: {tot_suites_ok}/{len(suites)} SUITES 100% | {tot_pass}/{tot_tests} TESTES INDIVIDUAIS PASSED em {time.perf_counter()-t0_all:.2f}s")
    print("=" * 90)

if __name__ == "__main__":
    executar_todas_30_suites()
