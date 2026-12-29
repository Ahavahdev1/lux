from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Permite ponto decimal em VALUE (ex: VALUE 0.05 -> 5 com scale=2)
old_val_m = r'''val_m = re.search(r"\bVALUE\s+(?:IS\s+)?(\"[^\"]*\"|'[^']*'|[A-Za-z0-9_+-]+)", rest, re.I)'''
new_val_m = r'''val_m = re.search(r"\bVALUE\s+(?:IS\s+)?(\"[^\"]*\"|'[^']*'|[A-Za-z0-9_+-]+(?:\.\d+)?)", rest, re.I)'''
assert old_val_m in txt, "old_val_m nao encontrado"
txt = txt.replace(old_val_m, new_val_m, 1)

# 2) Normaliza tgt_tok com _normalize_qualified em COMPUTE (corrige IE-F04 -> 13/13!)
old_comp_tgt = '''                        tgt_tok = m.group(1).strip()
                        is_round = bool(m.group(2))
                        tgt, gtype = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))'''
new_comp_tgt = '''                        tgt_tok = self._normalize_qualified(m.group(1).strip())
                        is_round = bool(m.group(2))
                        tgt, gtype = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))'''
assert old_comp_tgt in txt, "old_comp_tgt nao encontrado"
txt = txt.replace(old_comp_tgt, new_comp_tgt, 1)

p.write_text(txt, encoding="utf-8")
print("[+] 2 fixes finais aplicados (VALUE decimal + COMPUTE qualificado)!")
