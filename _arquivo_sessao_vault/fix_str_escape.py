from pathlib import Path
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")
bad = 're.split(r"\\bDELIMITED\\s+BY\\s+(?:SIZE|SPACES?|"[^"]*"|\'[^\']*\'|\\S+)", m_st.group(1), flags=re.I)'
good = r"""re.split(r'\bDELIMITED\s+BY\s+(?:SIZE|SPACES?|"[^"]*"|\'[^\']*\'|\S+)', m_st.group(1), flags=re.I)"""
txt = txt.replace(bad, good, 1)
p.write_text(txt, encoding="utf-8")
print("[+] Escape corrigido na linha 1468!")
