    # -*- coding: utf-8 -*-
# mea/agente_tradutor.py

class AgenteTradutorMEA:
    """
    Middleware de Tradução de Intenção para Assinaturas AST.
    """
    def __init__(self):
        self.ontologia = {
            "fatorial": "ast_bin_mult -> ast_bin_div, loop_recursivo",
            "primo": "ast_mod, ast_cmp_eq, ast_if_branch",
            "media": "ast_bin_mult -> ast_bin_div, ast_call_sum",
            "ordem": "ast_cmp_gt -> ast_cmp_lt, swap_nodes",
            "busca": "ast_subscript, ast_cmp_eq, loop_while"
        }

    def traduzir(self, prompt: str) -> str:
        prompt_low = prompt.lower()
        for termo, assinatura in self.ontologia.items():
            if termo in prompt_low:
                return f"REPARO_DIRIGIDO: {assinatura} | Contexto: {prompt}"
        return prompt