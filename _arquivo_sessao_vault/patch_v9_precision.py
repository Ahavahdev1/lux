from pathlib import Path

p = Path("mea_web_learner.py")
txt = p.read_text(encoding="utf-8")

# 1) StackOverflow: sort=votes + tagged quando houver lang_hint
old_so = (
    '        u = (\n'
    '            "https://api.stackexchange.com/2.3/search/advanced?"\n'
    '            f"order=desc&sort=relevance&pagesize=4&site=stackoverflow&filter=withbody&q={urllib.parse.quote_plus(q_so)}"\n'
    '        )'
)
new_so = (
    '        tag_param = f"&tagged={urllib.parse.quote_plus(lang_hint)}" if lang_hint in ("go", "python", "cobol", "javascript", "typescript") else ""\n'
    '        u = (\n'
    '            "https://api.stackexchange.com/2.3/search/advanced?"\n'
    '            f"order=desc&sort=votes&pagesize=4&site=stackoverflow&filter=withbody{tag_param}&q={urllib.parse.quote_plus(q_so)}"\n'
    '        )'
)
assert old_so in txt, "bloco SO nao encontrado"
txt = txt.replace(old_so, new_so, 1)

# 2) Wikipedia: exige relevancia minima das palavras-chave no titulo/resumo antes de aceitar
old_wiki = (
    '                    if ext:\n'
    '                        resultados.append({'
)
new_wiki = (
    '                    kws = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", cand_q)]\n'
    '                    blob = (title + " " + ext[:400]).lower()\n'
    '                    if ext and (not kws or any(k in blob for k in kws[:2])):\n'
    '                        resultados.append({'
)
assert old_wiki in txt, "bloco Wiki nao encontrado"
txt = txt.replace(old_wiki, new_wiki, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Ajuste de precisao (SO sort=votes+tagged / Wiki relevancia) aplicado!")
