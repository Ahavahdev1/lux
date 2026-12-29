from pathlib import Path

src = Path("mea_vault_cobol.py")
code = src.read_text(encoding="utf-8")

# ------------------------------------------------------------------
# 1. Suporte a PIC P em parse_pic, parse_pic_layout e parse_pic_max_abs
# ------------------------------------------------------------------
old_pic = '''def parse_pic(pic_str: str) -> tuple[str, int]:
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASV])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    if "X" in expanded or "A" in expanded:
        return "string", 0
    if "V" in expanded:
        frac = expanded.split("V", 1)[1]
        return "int64", frac.count("9")
    return "int64", 0


def parse_pic_layout(pic_str: str) -> tuple[int, bool]:
    if not pic_str:
        return 0, False
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASV])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    blen = expanded.count("9") + expanded.count("X") + expanded.count("A")
    return blen, ("S" in expanded)


def parse_pic_max_abs(pic_str: str) -> int:
    if not pic_str:
        return 0
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASV])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    digits = expanded.count("9")
    return (10 ** min(digits, 18)) - 1 if digits > 0 else 0'''

new_pic = '''def parse_pic(pic_str: str) -> tuple[str, int]:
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
    return "int64", 0


def parse_pic_layout(pic_str: str) -> tuple[int, bool]:
    if not pic_str:
        return 0, False
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASVP])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    blen = expanded.count("9") + expanded.count("X") + expanded.count("A")
    return blen, ("S" in expanded)


def parse_pic_max_abs(pic_str: str) -> int:
    if not pic_str:
        return 0
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASVP])\\((\\d+)\\)", lambda m: m.group(1) * int(m.group(2)), p)
    digits = expanded.count("9")
    return (10 ** min(digits, 18)) - 1 if digits > 0 else 0'''

assert old_pic in code, "old_pic nao encontrado"
code = code.replace(old_pic, new_pic, 1)

# ------------------------------------------------------------------
# 2. Suporte a scale < 0 (PIC P à direita) em cRat e cToInt no RUNTIME_GO
# ------------------------------------------------------------------
old_rat = '''func cRat(val int64, scale int) *big.Rat {
    if scale <= 0 { return new(big.Rat).SetInt64(val) }
    return new(big.Rat).SetFrac(big.NewInt(val), cPow10(scale))
}'''
new_rat = '''func cRat(val int64, scale int) *big.Rat {
    if scale == 0 { return new(big.Rat).SetInt64(val) }
    if scale < 0 {
        return new(big.Rat).SetInt(new(big.Int).Mul(big.NewInt(val), cPow10(-scale)))
    }
    return new(big.Rat).SetFrac(big.NewInt(val), cPow10(scale))
}'''
assert old_rat in code, "old_rat nao encontrado"
code = code.replace(old_rat, new_rat, 1)

old_to_int = '''func cToInt(r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) int64 {
    scaled := new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))'''
new_to_int = '''func cToInt(r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) int64 {
    var scaled *big.Rat
    if targetScale >= 0 {
        scaled = new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))
    } else {
        scaled = new(big.Rat).Quo(r, new(big.Rat).SetInt(cPow10(-targetScale)))
    }'''
assert old_to_int in code, "old_to_int nao encontrado"
code = code.replace(old_to_int, new_to_int, 1)

# ------------------------------------------------------------------
# 3. Sincronização de REDEFINES entre escalares (ex: 77 A REDEFINES B)
# ------------------------------------------------------------------
old_init_sync = "        self._scalar_redef_sync = {}"
new_init_sync = "        self._scalar_redef_sync = {}\n        self._scalar_alias_sync = {}"
assert old_init_sync in code, "old_init_sync nao encontrado"
if "_scalar_alias_sync" not in code:
    code = code.replace(old_init_sync, new_init_sync, 1)

old_build_sync = '''        # Popula tabelas REDEFINES estaticas e registra sync generico escalar <-> struct
        for dst_n, src_n in redef_pairs:
            if dst_n.cobol_name in sym_map and src_n.cobol_name in sym_map:
                dst_base = sym_map[dst_n.cobol_name][0]
                src_base = sym_map[src_n.cobol_name][0]'''
new_build_sync = '''        # Popula tabelas REDEFINES estaticas e registra sync generico escalar <-> struct e escalar <-> escalar
        self._scalar_alias_sync = {}
        for dst_n, src_n in redef_pairs:
            if dst_n.cobol_name in sym_map and src_n.cobol_name in sym_map:
                dst_base = sym_map[dst_n.cobol_name][0]
                src_base = sym_map[src_n.cobol_name][0]
                if not src_n.children and not dst_n.children and src_n.go_type == "int64" and dst_n.go_type == "int64":
                    if src_n.pic_digits == dst_n.pic_digits and src_n.pic_digits > 0:
                        self._scalar_alias_sync.setdefault(src_base, []).append(dst_base)
                        self._scalar_alias_sync.setdefault(dst_base, []).append(src_base)'''
assert old_build_sync in code, "old_build_sync nao encontrado"
code = code.replace(old_build_sync, new_build_sync, 1)

# Sincroniza aliases escalares sempre que MULTIPLY ou MOVE escreve neles
old_mpy_assign = '''                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")'''
new_mpy_assign = '''                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")
                                    for _al in self._scalar_alias_sync.get(c, []):
                                        out.append(f"{pad}{_al} = {c}")'''
assert old_mpy_assign in code, "old_mpy_assign nao encontrado"
code = code.replace(old_mpy_assign, new_mpy_assign)

old_move_assign = '''                                out.append(f"{pad}{ref} = {val_go}")'''
new_move_assign = '''                                out.append(f"{pad}{ref} = {val_go}")
                                for _al in self._scalar_alias_sync.get(ref, []):
                                    out.append(f"{pad}{_al} = {ref}")'''
assert old_move_assign in code, "old_move_assign nao encontrado"
code = code.replace(old_move_assign, new_move_assign, 1)

src.write_text(code, encoding="utf-8")
print("Patch 100% NIST aplicado com sucesso!")
