import os, re, subprocess, time
from pathlib import Path
import mea_vault_cobol

# 1. Corrige _extract_layout (elemento unico na raiz) e .strip() no MOVE struct->struct
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_lay = '''    def _extract_layout(self, node: FieldDef) -> tuple[list[int], list[bool]]:
        widths, signed = [], []
        def _walk(n: FieldDef):
            if n.level == 88: return
            if n.children and any(x.level != 88 for x in n.children):
                for _ in range(n.occurs):
                    for ch in n.children:
                        _walk(ch)
            else:
                for _ in range(n.occurs):
                    widths.append(n.pic_byte_len)
                    signed.append(n.is_signed)
        _walk(node)
        return widths, signed'''

new_lay = '''    def _extract_layout(self, node: FieldDef) -> tuple[list[int], list[bool]]:
        widths, signed = [], []
        def _walk(n: FieldDef, is_root: bool = False):
            if n.level == 88: return
            reps = 1 if is_root else n.occurs
            if n.children and any(x.level != 88 for x in n.children):
                for _ in range(reps):
                    for ch in n.children:
                        _walk(ch, False)
            else:
                for _ in range(reps):
                    widths.append(n.pic_byte_len)
                    signed.append(n.is_signed)
        _walk(node, True)
        return widths, signed'''

assert old_lay in txt, "old_lay nao encontrado"
txt = txt.replace(old_lay, new_lay, 1)

old_strip = '''                                _sbase_k = re.sub(r"\\([^)]*\\)$", "", src_raw).upper()
                                _tbase_k = re.sub(r"\\([^)]*\\)$", "", t).upper()'''
new_strip = '''                                _sbase_k = re.sub(r"\\([^)]*\\)$", "", src_raw).strip().upper()
                                _tbase_k = re.sub(r"\\([^)]*\\)$", "", t).strip().upper()'''
assert old_strip in txt, "old_strip nao encontrado"
txt = txt.replace(old_strip, new_strip, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Patches _extract_layout e .strip() aplicados!")
