# -*- coding: utf-8 -*-
path = "mea/qrag.py"

with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# O trecho final do seu auditar_resposta atual
target = """        if ent_intrusas:
            return {
                "status": "VETO_ENTIDADE_ALUCINADA",
                "motivo": f"A LLM introduziu entidades nao auditadas: {ent_intrusas}",
                "resposta_segura": fallback,
            }

        return {"status": "SUCESSO_AUDITADO_TOTAL", "resposta_segura": texto_gerado}"""

# O novo trecho com a regra T13 embutida
replacement = """        if ent_intrusas:
            return {
                "status": "VETO_ENTIDADE_ALUCINADA",
                "motivo": f"A LLM introduziu entidades nao auditadas: {ent_intrusas}",
                "resposta_segura": fallback,
            }

        # 4. Auditoria de Extrapolação Condicional (Bloqueio de Condicionais / Brecha T13)
        termos_absolutos = ["semprorrogáveis", "improrrogável", "impreterível", "vedado", "proibido", "exclusivamente", "irrevogável"]
        gatilhos_condicionais = [
            r"\\bse\\b", r"\\bcaso\\b", r"\\bsalvo\\b", r"\\bexceto\\b", 
            r"\\bmediante\\b", r"\\bdependendo\\b", r"\\bse houver\\b", r"\\bdesde que\\b",
            r"\\bpode ser estendido\\b", r"\\bpode ser alterado\\b"
        ]
        
        tem_regra_absoluta = any(termo in conteudo_oficial.lower() for termo in termos_absolutos) or "prazo limite" in conteudo_oficial.lower()
        if tem_regra_absoluta:
            resposta_lower = texto_gerado.lower()
            for padrao in gatilhos_condicionais:
                if re.search(padrao, resposta_lower):
                    return {
                        "status": "VETO_EXTRAPOLACAO_CONDICIONAL",
                        "motivo": "A LLM introduziu condição/exceção externa não autorizada em regra absoluta.",
                        "resposta_segura": fallback,
                    }

        return {"status": "SUCESSO_AUDITADO_TOTAL", "resposta_segura": texto_gerado}"""

if target in content:
    new_content = content.replace(target, replacement)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print("[SUCESSO] O arquivo mea/qrag.py foi atualizado com a regra T13!")
else:
    print("[FALHA] O trecho exato não foi encontrado. Vamos checar o final de auditar_resposta.")