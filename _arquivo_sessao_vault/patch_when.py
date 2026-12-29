from pathlib import Path
p = Path("cobol_transpiler.py")
lines = p.read_text(encoding="utf-8").splitlines()
out = []
skip = 0
for i, ln in enumerate(lines):
    if skip > 0:
        skip -= 1
        continue
    if 'elif up.startswith("WHEN "):' in ln and i + 3 < len(lines) and "in_eval" in lines[i+1]:
        out.append(ln)
        skip = 3
        continue
    out.append(ln)
p.write_text("\n".join(out) + "\n", encoding="utf-8")
print("Patch WHEN aplicado!")
