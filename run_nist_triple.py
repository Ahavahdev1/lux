import time
import subprocess
from pathlib import Path
import mea_vault_cobol

base = Path("nist-ccvs85-modernization-benchmark")
targets = [
    ("ix101a", base / "02_INDEXED_VSAM" / "cobol"),
    ("ic101a", base / "03_INTER_PROGRAM" / "cobol"),
]

for label, folder in targets:
    print("\n" + "=" * 65)
    print(f"[*] MODULO: {label.upper()} ({folder})")
    files = sorted(folder.rglob("*"))
    cbls = [f for f in files if f.is_file() and f.suffix.lower() in (".cbl", ".cob")]
    print("Arquivos encontrados:", [f.name for f in files if f.is_file()])

    out_dir = Path(f"nist_{label}_sandbox")
    out_dir.mkdir(exist_ok=True)
    (out_dir / "go.mod").write_text(f"module nist_{label}\n\ngo 1.21\n", encoding="utf-8")

    motor = mea_vault_cobol.CobolToGoMotorMEA(copybooks_dir=folder)
    for cbl in cbls:
        t0 = time.perf_counter()
        try:
            prog_id, go_code = motor.transpile_module(cbl)
            dt = (time.perf_counter() - t0) * 1000
            out_file = out_dir / f"{cbl.stem.lower()}.go"
            out_file.write_text(go_code, encoding="utf-8")
            print(f"  [+] Transpilado {cbl.name} -> {out_file.name} ({len(go_code)} bytes) em {dt:.2f} ms")
        except Exception as e:
            print(f"  [!] ERRO transpilando {cbl.name}: {e}")

    if cbls:
        proc = subprocess.run(["go", "build", "."], cwd=out_dir, capture_output=True, text=True)
        if proc.returncode == 0:
            print(f"  [OK] go build . PASSOU em {out_dir}!")
        else:
            print(f"  [FAIL] go build . FALHOU em {out_dir}:")
            print(proc.stderr[:2000])
