from pathlib import Path
import re

# Remove o cache antigo errado da rodada anterior para re-aprender certo
old_cache = Path("meu_cofre_mea/webDoc/conceito_o_que_e_regulation_d_banking.txt")
if old_cache.exists():
    old_cache.unlink()

# 1) Ajuste no mea_web_learner.py
p_wl = Path("mea_web_learner.py")
txt = p_wl.read_text(encoding="utf-8")

old_qso = '''    if lang_hint and lang_hint not in q_en.lower().split():
        q_so = f"{lang_hint} {q_en}"
    else:
        q_so = q_en'''
new_qso = '''    q_tokens = [w for w in q_en.lower().split() if w not in ("golang", "python", "cobol", "javascript", "typescript") or w != lang_hint]
    if lang_hint == "go":
        q_tokens = [w for w in q_tokens if w not in ("go", "golang")]
    q_so = " ".join(q_tokens) or q_en'''
assert old_qso in txt, "bloco q_so nao encontrado"
txt = txt.replace(old_qso, new_qso, 1)

# Wiki: verifica se titulo/texto tem o termo principal (ex: 'regulation') em EN/PT e prefere o melhor
old_wiki_loop = '''                    kws = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", cand_q)]
                    blob = (title + " " + ext[:400]).lower()
                    if ext and (not kws or any(k in blob for k in kws[:2])):'''
new_wiki_loop = '''                    kws = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", cand_q)]
                    blob = (title + " " + ext[:400]).lower()
                    hits_kw = sum(1 for k in kws if k in blob)
                    if ext and (not kws or (hits_kw >= 1 and (kws[0] in title.lower() or lang == "en" or hits_kw >= len(kws)))):'''
assert old_wiki_loop in txt, "bloco wiki_loop nao encontrado"
txt = txt.replace(old_wiki_loop, new_wiki_loop, 1)

p_wl.write_text(txt, encoding="utf-8")

# 2) Ajuste no Chat_MEA_v9.py para exibir a evidencia Q-RAG nas respostas conceituais
p_v9 = Path("Chat_MEA_v9.py")
t9 = p_v9.read_text(encoding="utf-8")
marker = "        res = super().processar_pedido(prompt)"
if "evidencia_qrag" not in t9:
    novo_bloco = """        res = super().processar_pedido(prompt)
        if res.get("tipo") == "conceito":
            resp_ia = self.ia.responder(prompt)
            ev = resp_ia.get("evidencia_qrag", "").strip()
            if ev:
                res["texto"] = f"{res['texto']}\\n\\n[EVIDENCIA Q-RAG]:\\n{ev[:900]}" """
    assert marker in t9, "marker nao encontrado"
    t9 = t9.replace(marker, novo_bloco, 1)
    p_v9.write_text(t9, encoding="utf-8")

print("[+] v9 atualizada: Evidencia Q-RAG visivel + busca Go/Wiki precisa!")
