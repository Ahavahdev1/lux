from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1. Resolve subscrito na origem do MOVE (ex: MOVE FILE-RECORD-INFO (1) TO IX-FS1R1-F-G-240)
old_mov = '''                        src_info = sym_map.get(src_raw.upper())'''
new_mov = '''                        src_info = sym_map.get(src_raw.upper())
                        if src_info is None:
                            _sref, _stype = self._resolve_ref(src_raw, sym_map)
                            if _sref:
                                _sbase = re.sub(r"\\([^)]*\\)$", "", src_raw).upper()
                                _binfo = sym_map.get(_sbase, ("", _stype, 0, "", False, "", 0))
                                src_info = (_sref, _stype or _binfo[1], _binfo[2], _binfo[3], False, _binfo[5], _binfo[6])'''
assert old_mov in txt, "old_mov nao encontrado"
txt = txt.replace(old_mov, new_mov, 1)

# 2. Tambem usa cobolGroupStr em vez de fmt.Sprint se o src for struct (remove duplicata inalcancavel)
old_dup = '''                                elif gtype == "string" and src_info and src_info[1] == "struct":
                                    val_go = f"fmt.Sprint({src_info[0]})"
                                elif gtype == "string" and src_info and src_info[1] == "struct":
                                    val_go = f"cobolGroupStr({src_info[0]})"'''
new_dup = '''                                elif gtype == "string" and src_info and src_info[1] == "struct":
                                    val_go = f"cobolGroupStr({src_info[0]})"'''
if old_dup in txt:
    txt = txt.replace(old_dup, new_dup, 1)

p.write_text(txt, encoding="utf-8")
print("[+] MOVE de struct com subscrito corrigido!")

# Mostra assinatura de cobolCall/cobolRegister e o tipo de DN1/DN2 no ic101a.go
ic_txt = Path("nist_ic101a_sandbox/ic101a.go").read_text(encoding="utf-8")
print("\n--- cobolCall / cobolRegister ---")
for i, ln in enumerate(ic_txt.splitlines(), 1):
    if "cobolRegister(" in ln or "func cobolCall(" in ln or "cobolCall(\"IC102A\"" in ln or "Dn1 " in ln or "Dn2 " in ln:
        print(f"  {i}: {ln}")
