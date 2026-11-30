# -*- coding: utf-8 -*-
import os

caminho = "mea/github_sentry.py"
if not os.path.exists(caminho):
    caminho = "github_sentry.py"

print(f"Lendo o arquivo: {caminho}")

with open(caminho, "r", encoding="utf-8") as f:
    conteudo = f.read()

# Trecho exato do CoderAgent no seu github_sentry.py
alvo = 'codigo_limpo = self.coder._extrair_codigo(raw_code)'

if alvo not in conteudo:
    print("❌ Erro: O trecho alvo não foi encontrado no arquivo.")
else:
    # Bloco do Gatekeeper que vamos injetar logo após extrair o código limpo
    bloco_gatekeeper = '''codigo_limpo = self.coder._extrair_codigo(raw_code)

            # 🛡️ GATEKEEPER DETERMINÍSTICO MEA (AST + SANDBOX)
            import ast
            _ast_ok = False
            try:
                ast.parse(codigo_limpo)
                _ast_ok = True
            except Exception as _e:
                logger.warning(f"🛡️ [GATEKEEPER] Rejeitado por erro de sintaxe AST: {_e}")

            _sandbox_ok = False
            if _ast_ok:
                try:
                    _escopo = {"__name__": "__main__"}
                    exec(codigo_limpo, _escopo)
                    _sandbox_ok = True
                except Exception as _ex:
                    logger.warning(f"🛡️ [GATEKEEPER] Rejeitado por exceção no Sandbox: {_ex}")

            if not (_ast_ok and _sandbox_ok):
                logger.error("❌ [GATEKEEPER VETO] Patch barrado pelas barreiras determinísticas.")
                if comments_url:
                    await self._postar_comentario_github(
                        comments_url, 
                        "### 🛡️ MEA Gatekeeper — Patch Interceptado\\nO código gerado falhou na validação estática (AST) ou dinâmica (Sandbox). Nenhum commit foi aplicado para proteger a integridade do repositório."
                    )
                return'''

    # Substitui a primeira ocorrência
    novo_conteudo = conteudo.replace(alvo, bloco_gatekeeper, 1)

    with open(caminho, "w", encoding="utf-8") as f:
        f.write(novo_conteudo)

    print("✅ SUCESSO! O Gatekeeper da MEA foi injetado com sucesso em", caminho)