import re
from pathlib import Path

# 1. Patch no MOVE struct -> struct usando cobolPackFixed/cobolUnpackFixed quando layouts diferem
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_cp = '''                            elif ref and gtype == "struct" and src_info and src_info[1] == "struct":
                                out.append(f"{pad}cobolCopyStruct(&{src_info[0]}, &{ref})")'''

new_cp = '''                            elif ref and gtype == "struct" and src_info and src_info[1] == "struct":
                                _sbase_k = re.sub(r"\\([^)]*\\)$", "", src_raw).upper()
                                _tbase_k = re.sub(r"\\([^)]*\\)$", "", t).upper()
                                _sl = self._layout_map.get(_sbase_k)
                                _tl = self._layout_map.get(_tbase_k)
                                if _sl and _tl and _sl[0] and _tl[0] and _sl[0] != _tl[0]:
                                    _sw = "[]int{" + ", ".join(str(x) for x in _sl[0]) + "}"
                                    _ss = "[]bool{" + ", ".join("true" if b else "false" for b in _sl[1]) + "}"
                                    _tw = "[]int{" + ", ".join(str(x) for x in _tl[0]) + "}"
                                    _ts = "[]bool{" + ", ".join("true" if b else "false" for b in _tl[1]) + "}"
                                    out.append(f"{pad}cobolUnpackFixed(cobolPackFixed(&{src_info[0]}, {_sw}, {_ss}), &{ref}, {_tw}, {_ts})")
                                else:
                                    out.append(f"{pad}cobolCopyStruct(&{src_info[0]}, &{ref})")'''

assert old_cp in txt, "old_cp nao encontrado"
txt = txt.replace(old_cp, new_cp, 1)
p.write_text(txt, encoding="utf-8")
print("[+] MOVE struct->struct com copia plana de bytes (cobolPackFixed/cobolUnpackFixed) aplicado!")
