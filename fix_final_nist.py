import re
from pathlib import Path

f = Path("mea_vault_cobol.py")
txt = f.read_text(encoding="utf-8")

# 1. Substituir parse_pic com lambda (sem erro de escape)
pat_pic = re.compile(r"def parse_pic\(pic_str: str\) -> tuple\[str, int\]:.*?return \"int64\", 0", re.DOTALL)
new_pic_func = '''def parse_pic(pic_str: str) -> tuple[str, int]:
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASVP])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    if "X" in expanded or "A" in expanded:
        return "string", 0
    if "P" in expanded:
        idx_9 = expanded.find("9")
        idx_p = expanded.find("P")
        if idx_9 == -1 or idx_p < idx_9:
            return "int64", expanded.count("P") + expanded.count("9")
        return "int64", -expanded.count("P")
    if "V" in expanded:
        frac = expanded.split("V", 1)[1]
        return "int64", frac.count("9")
    return "int64", 0'''

txt = pat_pic.sub(lambda _: new_pic_func, txt, count=1)
print("[+] parse_pic atualizado com sucesso!")

# 2. Suporte a P em [9XASV]
txt = txt.replace('([9XASV])', '([9XASVP])')
print("[+] P adicionado aos layouts de PIC!")

# 3. cRat no RUNTIME_GO com scale negativo (PIC P à direita)
old_crat = """func cRat(val int64, scale int) *big.Rat {
    if scale <= 0 { return new(big.Rat).SetInt64(val) }
    return new(big.Rat).SetFrac(big.NewInt(val), cPow10(scale))
}"""
new_crat = """func cRat(val int64, scale int) *big.Rat {
    if scale == 0 { return new(big.Rat).SetInt64(val) }
    if scale < 0 {
        return new(big.Rat).SetInt(new(big.Int).Mul(big.NewInt(val), cPow10(-scale)))
    }
    return new(big.Rat).SetFrac(big.NewInt(val), cPow10(scale))
}"""
if old_crat in txt:
    txt = txt.replace(old_crat, new_crat, 1)
    print("[+] cRat atualizado!")

# 4. cToInt no RUNTIME_GO com scale negativo
old_ctoint = """func cToInt(r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) int64 {
    scaled := new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))"""
new_ctoint = """func cToInt(r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) int64 {
    var scaled *big.Rat
    if targetScale >= 0 {
        scaled = new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))
    } else {
        scaled = new(big.Rat).Quo(r, new(big.Rat).SetInt(cPow10(-targetScale)))
    }"""
if old_ctoint in txt:
    txt = txt.replace(old_ctoint, new_ctoint, 1)
    print("[+] cToInt atualizado!")

# 5. Sincronização automática de REDEFINES entre escalares
if "self._scalar_alias_sync = {}" not in txt:
    txt = txt.replace(
        "self._scalar_redef_sync = {}",
        "self._scalar_redef_sync = {}\n        self._scalar_alias_sync = {}"
    )

anchor_redef = "dst_base = sym_map[dst_n.cobol_name][0]\n                src_base = sym_map[src_n.cobol_name][0]"
redef_code = anchor_redef + """\n                if not src_n.children and not dst_n.children and src_n.go_type == "int64" and dst_n.go_type == "int64":
                    self._scalar_alias_sync.setdefault(src_base, []).append(dst_base)
                    self._scalar_alias_sync.setdefault(dst_base, []).append(src_base)"""
if anchor_redef in txt and "self._scalar_alias_sync.setdefault" not in txt:
    txt = txt.replace(anchor_redef, redef_code, 1)
    print("[+] REDEFINES escalar mapeado!")

# 6. Sincronização nos assignments de MULTIPLY e MOVE
assign_mpy = 'out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")'
sync_mpy = assign_mpy + '\n                                for _al in self._scalar_alias_sync.get(c, []):\n                                    out.append(f"{pad}{_al} = {c}")'
if assign_mpy in txt and "_al in self._scalar_alias_sync.get(c" not in txt:
    txt = txt.replace(assign_mpy, sync_mpy)
    print("[+] Sincronização MULTIPLY injetada!")

assign_mov = 'out.append(f"{pad}{ref} = {val_go}")'
sync_mov = assign_mov + '\n                                for _al in self._scalar_alias_sync.get(ref, []):\n                                    out.append(f"{pad}{_al} = {ref}")'
if assign_mov in txt and "_al in self._scalar_alias_sync.get(ref" not in txt:
    txt = txt.replace(assign_mov, sync_mov, 1)
    print("[+] Sincronização MOVE injetada!")

f.write_text(txt, encoding="utf-8")
print("\n>>> MEA ATUALIZADA COM SUCESSO! <<<")
