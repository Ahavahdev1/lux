from pathlib import Path
import re

# --- 1) Fixes em mea_vault_cobol.py ---
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# Fix A: NOT = (remove \b apos =)
old_not = 's_clean = re.sub(r"\\bNOT\\s+(?:=|EQUAL)\\b", "!=", s_clean, flags=re.I)'
new_not = 's_clean = re.sub(r"\\bNOT\\s*(?:=|\\bEQUAL\\b)", "!=", s_clean, flags=re.I)'
assert old_not in txt, "Fix A nao encontrado"
txt = txt.replace(old_not, new_not, 1)

# Fix B: FUNCTION CURRENT-DATE(start:len) antes de FUNCTION CURRENT-DATE
old_cd = 's = re.sub(r"\\bFUNCTION\\s+CURRENT-DATE\\b", "cobolCurrentDate()", text, flags=re.I)'
new_cd = (
    's = re.sub(r"\\bFUNCTION\\s+CURRENT-DATE\\s*\\(\\s*([^:)]+)\\s*:\\s*([^)]+)\\s*\\)", '
    'r"cobolSubstr(cobolCurrentDate(), \\1, \\2)", text, flags=re.I)\n'
    '        s = re.sub(r"\\bFUNCTION\\s+CURRENT-DATE\\b", "cobolCurrentDate()", s, flags=re.I)'
)
assert old_cd in txt, "Fix B nao encontrado"
txt = txt.replace(old_cd, new_cd, 1)

# Fix C: _val_expr coerces string<->int64 (ex: cobolSubstr / cobolCurrentDate -> int64, ou int64 -> string)
old_res = '''        resolved, _ = self._resolve_ref(t, sym_map)
        if resolved:
            return resolved'''
new_res = '''        resolved, rtype = self._resolve_ref(t, sym_map)
        if resolved:
            if target_type == "int64" and rtype == "string":
                return f"cobolNumval({resolved})"
            if target_type == "string" and rtype == "int64":
                return f"fmt.Sprint({resolved})"
            return resolved'''
assert old_res in txt, "Fix C1 nao encontrado"
txt = txt.replace(old_res, new_res, 1)

old_fn_ret = '''        if up.startswith("FUNCTION "):
            return self._expand_functions(t, sym_map)'''
new_fn_ret = '''        if up.startswith("FUNCTION "):
            fres = self._expand_functions(t, sym_map)
            if target_type == "int64" and ("cobolSubstr(" in fres or "cobolCurrentDate(" in fres or "strings." in fres):
                return f"cobolNumval({fres})"
            return fres'''
assert old_fn_ret in txt, "Fix C2 nao encontrado"
txt = txt.replace(old_fn_ret, new_fn_ret, 1)

# Fix D: STRING INTO tgt quando tgt eh int64
old_str = '''                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\\s+(.+?)\\s+INTO\\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_st:
                        tgt, _ = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt:
                            out.append(f'{pad}{tgt} = strings.TrimSpace({tgt}) // STRING')'''
new_str = '''                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\\s+(.+?)\\s+INTO\\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_st:
                        tgt, tgt_type = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt:
                            if tgt_type == "int64":
                                out.append(f'{pad}{tgt} = cobolNumval(fmt.Sprint({tgt})) // STRING')
                            else:
                                out.append(f'{pad}{tgt} = strings.TrimSpace({tgt}) // STRING')'''
assert old_str in txt, "Fix D nao encontrado"
txt = txt.replace(old_str, new_str, 1)

p.write_text(txt, encoding="utf-8")

# --- 2) Conecta busca web real ao _auto_reparar_go_mea em Chat_MEA_v9.py ---
p9 = Path("Chat_MEA_v9.py")
t9 = p9.read_text(encoding="utf-8")
if "_erros_web_pesquisados" not in t9:
    t9 = t9.replace(
        "        self.auto_web = True",
        "        self.auto_web = True\n        self._erros_web_pesquisados = set()",
    )
    old_rep_end = '''        if reparos_aplicados:
            self.ia.reforcar(1.5)
        return "\\n".join(lines), reparos_aplicados'''
    new_rep_end = '''        if not reparos_aplicados and self.auto_web:
            # Pesquisa o erro desconhecido na web e indexa no WebDoc da MEA v9
            for err_line in erro_go.splitlines():
                m_msg = re.search(r":\\d+:\\d+:\\s*(.+)$", err_line)
                if m_msg:
                    err_key = re.sub(r"[^a-zA-Z ]+", " ", m_msg.group(1)).strip()[:55]
                    if err_key and err_key not in self._erros_web_pesquisados:
                        self._erros_web_pesquisados.add(err_key)
                        print(f"    [WEB-REPAIR] Pesquisando erro Go: {err_key}...")
                        docs = buscar_stackoverflow(f"golang compile error {err_key}", lang_hint="go")
                        if docs:
                            salvar_conhecimento_web(self.ia, self.webdoc_dir, f"go_err_{err_key}", docs, lang="go")
                    break
        if reparos_aplicados:
            self.ia.reforcar(1.5)
        return "\\n".join(lines), reparos_aplicados'''
    assert old_rep_end in t9, "bloco _auto_reparar_go_mea nao encontrado"
    t9 = t9.replace(old_rep_end, new_rep_end, 1)
    p9.write_text(t9, encoding="utf-8")

print("[+] Fixes aplicados + Web-Repair conectado na MEA v9!")
