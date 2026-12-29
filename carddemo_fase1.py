# -*- coding: utf-8 -*-
import re
import shutil
import subprocess
import time
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA, RUNTIME_GO
from mea_batch_suite import _with_imports

base = Path("bankPoC/carddemo/app")
out_dir = Path("scripts_gerados/carddemo_fase1")
out_dir.mkdir(parents=True, exist_ok=True)
cpy_flat = out_dir / "_all_cpy"
if cpy_flat.exists():
    shutil.rmtree(cpy_flat)
cpy_flat.mkdir(parents=True, exist_ok=True)

# 1) Deduplica copybooks (case-insensitive no Windows)
seen_cpy = {}
for f in base.rglob("*"):
    if f.is_file() and f.suffix.lower() == ".cpy":
        key = str(f.resolve()).lower()
        if key not in seen_cpy:
            seen_cpy[key] = f
            # Converte fixed-format cols 7-72 ao copiar pro cache temporario
            out_lines = []
            for raw in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                if len(raw) >= 7:
                    ind = raw[6]
                    body = raw[7:72]
                    if ind in ("*", "/"):
                        out_lines.append("*> " + body)
                    elif ind == "-":
                        out_lines.append(" " + body)
                    else:
                        out_lines.append(body)
                else:
                    out_lines.append(raw)
            (cpy_flat / f.name).write_text("\n".join(out_lines), encoding="utf-8")

# 2) Deduplica programas .cbl/.CBL e seleciona 15 Batch puros + 3 IMS
seen_cbl = {}
for f in base.rglob("*"):
    if f.is_file() and f.suffix.lower() == ".cbl":
        key = str(f.resolve()).lower()
        if key not in seen_cbl:
            seen_cbl[key] = f

targets = []
for f in sorted(seen_cbl.values(), key=lambda x: x.name.upper()):
    up = f.read_text(encoding="utf-8", errors="ignore").upper()
    has_cics = "EXEC CICS" in up
    has_sql = "EXEC SQL" in up
    has_mq = "MQOPEN" in up or "MQPUT" in up or "MQGET" in up
    has_dli = "CBLTDLI" in up
    if has_dli and not (has_cics or has_sql or has_mq):
        targets.append(("IMS", f))
    elif not (has_cics or has_sql or has_dli or has_mq):
        targets.append(("BATCH", f))

def fix_to_free(raw_text: str) -> str:
    out_lines = []
    for raw in raw_text.splitlines():
        if len(raw) >= 7:
            ind = raw[6]
            body = raw[7:72]
            if ind in ("*", "/"):
                out_lines.append("*> " + body)
            elif ind == "-":
                # Continuacao IBM: cola na linha anterior
                if out_lines:
                    out_lines[-1] = out_lines[-1].rstrip() + body.lstrip().lstrip("'\"")
                else:
                    out_lines.append(body)
            else:
                out_lines.append(body)
        else:
            out_lines.append(raw)
    return "\n".join(out_lines)

# Prepara pasta scratch com go.mod + runtime
scratch = out_dir / "_go_check"
scratch.mkdir(parents=True, exist_ok=True)
(scratch / "go.mod").write_text("module carddemof1\n\ngo 1.21\n", encoding="utf-8")
(scratch / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")

motor = CobolToGoMotorMEA(cpy_flat)
print("=" * 92)
print(f"CARDDEMO FASE 1 BASELINE — {len(targets)} PROGRAMAS (Copybooks unicos: {len(seen_cpy)})")
print("=" * 92)

ok_cnt = 0
t_all = time.perf_counter()
for kind, f in targets:
    t0 = time.perf_counter()
    free_src = fix_to_free(f.read_text(encoding="utf-8", errors="ignore"))
    tmp_dir = out_dir / "_tmp_cob"; tmp_dir.mkdir(exist_ok=True)
    tmp_cob = tmp_dir / f"{f.stem.upper()}.cob"
    tmp_cob.write_text(free_src, encoding="utf-8")
    try:
        mod_name, go_code = motor.transpile_module(tmp_cob)
        # Remove runtime duplicado se ja estiver em runtime_cobol.go -> testa arquivo unico
        solo_go = scratch / "solo.go"
        # Em modo solo, usa go build apenas no arquivo com RUNTIME_GO incluso
        solo_dir = out_dir / f"solo_{mod_name.lower()}"
        solo_dir.mkdir(exist_ok=True)
        (solo_dir / "go.mod").write_text("module cdsolo\n\ngo 1.21\n", encoding="utf-8")
        solo_file = solo_dir / f"{mod_name.lower()}.go"
        solo_file.write_text(go_code, encoding="utf-8")
        r = subprocess.run(["go", "build", "-o", "_chk.exe", "."], cwd=str(solo_dir), capture_output=True, text=True, timeout=15)
        dt = time.perf_counter() - t0
        loc = len(go_code.splitlines())
        unh = sum(1 for l in go_code.splitlines() if "// UNHANDLED:" in l)
        if r.returncode == 0:
            ok_cnt += 1
            (out_dir / f"{mod_name.lower()}.go").write_text(go_code, encoding="utf-8")
            print(f"✅ [{kind:<5}] {f.name:<15} ({dt:.2f}s | {loc:4d} Go LOC | UNH:{unh:2d})")
        else:
            errs = [l for l in (r.stdout + r.stderr).splitlines() if l.strip() and not l.startswith("#")]
            e1 = errs[0] if errs else "compile error"
            print(f"❌ [{kind:<5}] {f.name:<15} ({dt:.2f}s | {loc:4d} Go LOC | UNH:{unh:2d}) | {e1[:85]}")
        shutil.rmtree(solo_dir, ignore_errors=True)
    except Exception as ex:
        print(f"💥 [{kind:<5}] {f.name:<15} | EXC: {ex}")
    finally:
        tmp_cob.unlink(missing_ok=True)

print("=" * 92)
print(f"RESULTADO FASE 1 BASELINE: {ok_cnt}/{len(targets)} COMPILAM EM GO PURO ({time.perf_counter()-t_all:.2f}s)")
print("=" * 92)
