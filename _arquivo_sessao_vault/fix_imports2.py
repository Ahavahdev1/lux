from pathlib import Path

p = Path("mea_batch_suite.py")
txt = p.read_text(encoding="utf-8")

old_fn = '''def _with_imports(body: str) -> str:
    imps = []
    for pkg in ("fmt", "strings", "strconv", "math", "time"):
        if f"{pkg}." in body:
            imps.append(f'    "{pkg}"')
    if "big." in body:
        imps.append('    "math/big"')
    imp_blk = "import (\\n" + "\\n".join(imps) + "\\n)\\n\\n" if imps else ""
    return "package main\\n\\n" + imp_blk + body + "\\n"'''

new_fn = '''def _with_imports(body: str) -> str:
    syms = {"fmt": "fmt.Sprint", "strings": "strings.TrimSpace", "strconv": "strconv.Atoi", "math": "math.Abs", "time": "time.Now"}
    imps, guards = [], []
    for pkg, sym in syms.items():
        if f"{pkg}." in body:
            imps.append(f'    "{pkg}"')
            guards.append(f"var _ = {sym}")
    if "big." in body:
        imps.append('    "math/big"')
        guards.append("var _ = big.NewRat")
    imp_blk = "import (\\n" + "\\n".join(imps) + "\\n)\\n\\n" + "\\n".join(guards) + "\\n\\n" if imps else ""
    return "package main\\n\\n" + imp_blk + body + "\\n"'''

assert old_fn in txt, "bloco _with_imports nao encontrado"
p.write_text(txt.replace(old_fn, new_fn, 1), encoding="utf-8")
print("[+] Import guards adicionados!")
