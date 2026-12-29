from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Implementa COPY ... REPLACING ==OLD== BY ==NEW== real (suporta multiplos pares e multi-linha)
old_exp = '''    def expand_copies(self, text: str) -> str:
        def _repl(m):
            name = m.group(1).upper().strip()
            raw = self.copy_cache.get(name) or self.copy_cache.get(name + ".CPY", "")
            return self.expand_copies(self.strip_comments(raw))
        return re.sub(r"(?im)^\\s*COPY\\s+([A-Za-z0-9_-]+)(?:\\s+REPLACING\\s+[^.]+)?\\s*\\.", _repl, text)'''

new_exp = '''    def expand_copies(self, text: str) -> str:
        def _repl(m):
            name = m.group(1).upper().strip()
            repl_clause = m.group(2) or ""
            raw = self.copy_cache.get(name) or self.copy_cache.get(name + ".CPY", "")
            expanded = self.strip_comments(raw)
            if repl_clause:
                for old_t, new_t in re.findall(r"==([^=]+)==\\s+BY\\s+==([^=]+)==", repl_clause, re.I):
                    expanded = expanded.replace(old_t.strip(), new_t.strip())
                for old_t, new_t in re.findall(r"\\b([A-Za-z0-9_-]+)\\s+BY\\s+([A-Za-z0-9_-]+)\\b", repl_clause, re.I):
                    if old_t.upper() not in ("LEADING", "TRAILING"):
                        expanded = re.sub(rf"\\b{re.escape(old_t)}\\b", new_t, expanded, flags=re.I)
            return self.expand_copies(expanded)
        return re.sub(r"(?ims)^\\s*COPY\\s+([A-Za-z0-9_-]+)(?:\\s+REPLACING\\s+([^.]+))?\\s*\\.", _repl, text)'''

assert old_exp in txt, "bloco expand_copies nao encontrado"
txt = txt.replace(old_exp, new_exp, 1)

# 2) Fix TEST-FILEIO: cobolSetSubstr recebe string (converte int com fmt.Sprint)
old_ss = '''                                    val_go = self._val_expr(src_raw, sym_map, "string")
                                    out.append(f"{pad}cobolSetSubstr(&{p_ss[0]}, {p_ss[1]}, {p_ss[2]}, {val_go})")'''
new_ss = '''                                    val_go = self._val_expr(src_raw, sym_map, "string")
                                    if not val_go.startswith('"'):
                                        val_go = f"fmt.Sprint({val_go})"
                                    out.append(f"{pad}cobolSetSubstr(&{p_ss[0]}, {p_ss[1]}, {p_ss[2]}, {val_go})")'''
assert old_ss in txt, "bloco cobolSetSubstr nao encontrado"
txt = txt.replace(old_ss, new_ss, 1)

# 3) Nunca deslocar argumentos em CALL: se nao resolver, passa nil
old_call_arg = '''                            if ref:
                                args.append(ref[2:-1] if ref.startswith("(*") else f"&{ref}")'''
new_call_arg = '''                            if ref:
                                args.append(ref[2:-1] if ref.startswith("(*") else f"&{ref}")
                            else:
                                args.append("nil")'''
assert old_call_arg in txt, "bloco call_arg nao encontrado"
txt = txt.replace(old_call_arg, new_call_arg, 1)

p.write_text(txt, encoding="utf-8")
print("[+] COPY REPLACING + cobolSetSubstr + CALL posicional aplicados!")
