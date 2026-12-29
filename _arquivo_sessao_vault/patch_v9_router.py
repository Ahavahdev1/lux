from pathlib import Path

p = Path("Chat_MEA_v9.py")
txt = p.read_text(encoding="utf-8")

old = """    def processar_pedido(self, prompt: str) -> dict:
        res = super().processar_pedido(prompt)
        if res.get("tipo") == "ood" and self.auto_web:
            return self.aprender_na_web(prompt)
        return res"""

new = """    def processar_pedido(self, prompt: str) -> dict:
        low = prompt.lower()
        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar", "como fazer",
            "crie", "gere", "programa", "pipeline", "monte", "funcao", "função",
            "code", "example", "snippet",
        ))
        lang_alvo = self._detectar_lang_alvo(prompt)

        # Se pediu codigo explicitamente em Go/COBOL/Ruby, nao deixa cair no pythonDoc da v8!
        if quer_codigo and lang_alvo in ("go", "cobol", "ruby"):
            p_chave = self._normalizar_prompt(prompt)
            engrama, sim = self._buscar_engrama_similar(p_chave)
            if engrama is not None and engrama.get("linguagem") == lang_alvo:
                return {
                    "tipo": "codigo",
                    "codigo": engrama["codigo"],
                    "linguagem": lang_alvo,
                    "origem": f"Memoria Episodica O(1) ({engrama['origem']})",
                    "score": round(sim * 100.0, 1),
                    "ms": 0.1,
                    "o1": True,
                }
            # Tenta primeiro nos webDocs ja aprendidos no Q-RAG
            for h in self.ia.qrag.recall(prompt, top_k=15):
                chave = h.get("key", "")
                if not chave.startswith("webdoc/"):
                    continue
                c_txt = h.get("content", "")
                if f"[CODE {lang_alvo.upper()}" not in c_txt:
                    continue
                cand = c_txt.split("\\n", 1)[1] if "\\n" in c_txt else c_txt
                cand = embrulhar_se_parcial(cand, lang_alvo)
                ok, _ = self._executar_em_sandbox_dinamico(cand, lang_alvo)
                if ok:
                    self._consolidar_engrama(prompt, cand, chave, linguagem=lang_alvo)
                    return {
                        "tipo": "codigo",
                        "codigo": cand,
                        "linguagem": lang_alvo,
                        "origem": chave,
                        "score": h.get("quantum_resonance", 90.0),
                        "ms": 5.0,
                    }
            if self.auto_web:
                return self.aprender_na_web(prompt, forcar_codigo=True)
            return {"tipo": "ood", "texto": f"Sem snippet {lang_alvo.upper()} no cofre local.", "score": 0.0, "ms": 0.0}

        res = super().processar_pedido(prompt)
        if res.get("tipo") == "ood" and self.auto_web:
            return self.aprender_na_web(prompt)
        return res"""

assert old in txt, "Bloco processar_pedido nao encontrado"
p.write_text(txt.replace(old, new, 1), encoding="utf-8")
print("[+] Chat_MEA_v9.py atualizado com roteamento poliglota + WebDoc!")
