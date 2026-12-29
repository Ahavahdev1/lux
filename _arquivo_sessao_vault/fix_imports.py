from pathlib import Path

p = Path("mea_batch_suite.py")
txt = p.read_text(encoding="utf-8")

helper = '''def _with_imports(body: str) -> str:
    imps = []
    for pkg in ("fmt", "strings", "strconv", "math", "time"):
        if f"{pkg}." in body:
            imps.append(f'    "{pkg}"')
    if "big." in body:
        imps.append('    "math/big"')
    imp_blk = "import (\\n" + "\\n".join(imps) + "\\n)\\n\\n" if imps else ""
    return "package main\\n\\n" + imp_blk + body + "\\n"

'''
txt = txt.replace("def executar_todas_30_suites():", helper + "def executar_todas_30_suites():", 1)
txt = txt.replace(
    'mod_file = "package main\\n\\n" + "\\n\\n".join(info["structs"]) + "\\n\\n" + info["func_src"] + "\\n"',
    'mod_file = _with_imports("\\n\\n".join(info["structs"]) + "\\n\\n" + info["func_src"])',
)
txt = txt.replace(
    '''        src_test = (
            "package main\\n\\n"
            + "\\n\\n".join(info["structs"]) + "\\n\\n"
            + info["func_src"] + "\\n\\n"
            + f"func main() {{\\n    cobolIsamReset()\\n    {info['fn_name']}()\\n}}\\n"
        )''',
    '''        src_test = _with_imports(
            "\\n\\n".join(info["structs"]) + "\\n\\n"
            + info["func_src"] + "\\n\\n"
            + f"func main() {{\\n    cobolIsamReset()\\n    {info['fn_name']}()\\n}}"
        )''',
)
p.write_text(txt, encoding="utf-8")
print("[+] Imports dinamicos adicionados!")
