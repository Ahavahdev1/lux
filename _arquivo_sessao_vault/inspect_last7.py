from pathlib import Path
d = Path("scripts_gerados/vault_cbs_go_v9")
targets = [
    ("achrecv0.draft.go", 324),
    ("bsactro.draft.go", 187),
    ("eodproc0.draft.go", 732),
    ("holdcalc0.draft.go", 367),
    ("loanpmt0.draft.go", 345),
    ("ofacchk0.draft.go", 169),
    ("sarfil0.draft.go", 186),
]
for name, ln in targets:
    lines = (d / name).read_text(encoding="utf-8").splitlines()
    print(f"=== {name}:{ln} ===")
    for i in range(max(0, ln-3), min(len(lines), ln+2)):
        print(f"  {i+1:4d}: {lines[i]}")
