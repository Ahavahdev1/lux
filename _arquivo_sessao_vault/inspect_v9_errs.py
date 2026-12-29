from pathlib import Path
d = Path("scripts_gerados/vault_cbs_go_v9")
for name, ln in [("feecalc0.draft.go", 235), ("ofacchk0.draft.go", 165), ("audtlog0.draft.go", 138), ("fileio0.draft.go", 276)]:
    lines = (d / name).read_text(encoding="utf-8").splitlines()
    print(f"=== {name} (around {ln}) ===")
    for i in range(max(0, ln-4), min(len(lines), ln+3)):
        print(f"  {i+1:4d}: {lines[i]}")
