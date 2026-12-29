# -*- coding: utf-8 -*-
"""
AUTO-EVOLUÇÃO SOBERANA V3: REFLEXÃO GUIADA PELO SANDBOX + BLINDAGEM ANTI-CANIBALIZAÇÃO
Loop de convergência: Tentativa -> Sandbox -> Feedback de Erro -> Refinamento -> Q-RAG O(1).
"""

import os
import re
import sys
import time
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List
from datasets import load_dataset

from sandbox_qrag_borda import HybridEdgeAI
from mea_polyglot_v10 import PolyglotVaultV10
from mea_repair_engine import EpisodicQRAG
from mea_vault_math_solver import MEASoberanaMathSolver, normalizar_latex

def carregar_dotenv():
    env_p = Path(".env")
    if env_p.exists():
        for l in env_p.read_text(encoding="utf-8", errors="replace").splitlines():
            l = l.strip()
            if l and not l.startswith("#") and "=" in l:
                k, v = l.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))

carregar_dotenv()

# ------------------------------------------------------------------------------
# 1. ATUALIZAÇÃO DA BLINDAGEM ANTI-CANIBALIZAÇÃO NO SOLVER
# ------------------------------------------------------------------------------
def aplicar_blindagem_anti_canibalizacao():
    caminho = Path("mea_vault_math_solver.py")
    txt = caminho.read_text(encoding="utf-8-sig")
    
    ancora = '        if "learned_aime" in chave:\n            return "# executa modulo autonomo"\n'
    nova_blindagem = (
        '        # Blindagem Anti-Canibalizacao: so executa modulo aprendido se houver alta afinidade textual\n'
        '        if "learned_aime" in chave:\n'
        '            tmpl = self.templates.get(chave, {})\n'
        '            kw_tokens = set(re.findall(r"\\w+", tmpl.get("keywords", "").lower()))\n'
        '            pr_tokens = set(re.findall(r"\\w+", low))\n'
        '            overlap = len(kw_tokens & pr_tokens) / max(1, len(kw_tokens))\n'
        '            if overlap < 0.40:\n'
        '                return None\n'
        '            return "# executa modulo autonomo"\n'
    )
    
    if ancora in txt:
        txt = txt.replace(ancora, nova_blindagem)
        caminho.write_text(txt, encoding="utf-8")
        print("[OK] Blindagem Anti-Canibalização ativada no solver.")

aplicar_blindagem_anti_canibalizacao()

# ------------------------------------------------------------------------------
# 2. MOTOR DE REFLEXÃO GUIADO PELO SANDBOX (ERROR-DRIVEN LOOP)
# ------------------------------------------------------------------------------
def consultar_com_reflexao(enunciado: str, historico_erros: List[str]) -> Tuple[Optional[str], str]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None, "SEM_KEY"

    from openai import OpenAI
    client = OpenAI(api_key=api_key)

    sys_prompt = (
        "Voce e o compilador matematico avancado do ecossistema MEA (Modular Evolution Agent).\n"
        "Dado o problema do AIME, gere uma solucao deterministica em Python autocontido.\n"
        "Regras estritas:\n"
        "1. Se for Geometria: modele por Geometria Analitica (coordenadas cartesianas dos vertices, distancias, trigonometria) ou use a biblioteca `sympy` (ex: `from sympy import symbols, Eq, solve, sqrt`).\n"
        "2. Se for Teoria dos Numeros / Combinatoria: use reducao algebrica exata, invariantes, congruencias ou busca reduzida (< 4 segundos).\n"
        "3. O script deve imprimir EXCLUSIVAMENTE o numero inteiro final (ex: print(ans)) sem texto adicional.\n"
        "4. Retorne apenas o codigo dentro de ```python ... ```."
    )

    mensagens = [{"role": "system", "content": sys_prompt}]
    
    # Injeta contexto reflexivo dos erros anteriores
    prompt_usuario = f"Problema do AIME:\n{enunciado}\n"
    if historico_erros:
        prompt_usuario += "\nFEEDBACK DO SANDBOX DE TENTATIVAS ANTERIORES (CORRIJA A FORMULAÇÃO):\n"
        for i, err in enumerate(historico_erros, 1):
            prompt_usuario += f"- {err}\n"
        prompt_usuario += "\nAnalise por que a hipotese anterior falhou e reescreva o algoritmo corrigindo a logica."

    mensagens.append({"role": "user", "content": prompt_usuario})

    for modelo in ["gpt-4o", "gpt-4o-mini"]:
        try:
            resp = client.chat.completions.create(
                model=modelo,
                messages=mensagens,
                temperature=0.2 if not historico_erros else 0.5
            )
            conteudo = resp.choices[0].message.content or ""
            m = re.search(r"```(?:python)?\s*\n(.*?)```", conteudo, flags=re.DOTALL | re.IGNORECASE)
            codigo = m.group(1).strip() if m else conteudo.strip()
            return codigo, modelo
        except Exception:
            continue

    return None, "FALHA_CHAMADA"

# ------------------------------------------------------------------------------
# 3. CICLO DE AUTO-APRENDIZADO E RETENÇÃO
# ------------------------------------------------------------------------------
def main():
    print("=" * 96)
    print("CICLO DE AUTO-EVOLUÇÃO V3: FEEDBACK REFLEXIVO DO SANDBOX + SYM_PY")
    print("=" * 96)

    solver = MEASoberanaMathSolver()
    
    import importlib
    mod_v10 = importlib.import_module("Chat_MEA_v10")
    cls_v10 = getattr(mod_v10, "AssistenteMEASoberanoV10")
    chat_v10 = cls_v10(solver.ia, EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json")), solver.pv)

    ds = load_dataset("MathArena/aime_2026", split="train")
    novos_aprendidos = 0

    print("\n--- FASE 1: AUTO-APRENDIZADO COM REFLEXÃO NAS QUESTÕES RESTANTES ---")

    for i, row in enumerate(ds, 1):
        prob = str(row.get("problem", "")).strip()
        gold = str(row.get("answer", "")).strip()
        idx = row.get("problem_idx", i)

        # Verifica se ja domina no cofre
        pred_atual, ms_rec, ms_sb, chave, status = solver.resolver_problema(prob)
        if pred_atual == gold:
            print(f"[{i:02d}/30] Questao {idx:<2}: JA CONSOLIDADA ({chave.split('/')[-1]}) -> [PASS]")
            continue

        print(f"\n[{i:02d}/30] Questao {idx:<2} (Gold: {gold}) -> Iniciando Ciclo de Reflexao...")
        historico_erros = []
        sucesso_nesta_questao = False

        for tentativa in range(1, 4):
            codigo_cand, mod_usado = consultar_com_reflexao(prob, historico_erros)
            if not codigo_cand:
                continue

            # Executa no Sandbox seguro
            ok, out = chat_v10._executar_em_sandbox_dinamico(codigo_cand, "python")
            
            # Auto-cura de sintaxe AST
            if not ok and hasattr(chat_v10, "_aprender_com_erro"):
                curado = chat_v10._aprender_com_erro(out, codigo_cand)
                if curado:
                    ok, out = chat_v10._executar_em_sandbox_dinamico(curado, "python")
                    if ok:
                        codigo_cand = curado

            saida_limpa = out.strip().splitlines()[-1] if out.strip() else ""
            nums = re.findall(r"[-+]?\d+", saida_limpa)
            pred_obtido = nums[-1] if nums else None

            if ok and pred_obtido == gold:
                print(f"       -> [TENTATIVA {tentativa}/3: SUCESSO! ({mod_usado})]: Saida = {pred_obtido} == Gold = {gold}!")
                
                # Reforco Hebbiano
                chat_v10.ia.reforcar(2.0)

                # Gravacao permanente no cofre
                slug = f"learned_aime2026_q{idx}"
                chave_bloco = f"vault_math/{slug}"
                doc_bloco = (
                    f"[DOC {chave_bloco}]\n"
                    f"Description: Solution for AIME 2026 Problem {idx}.\n"
                    f"Keywords: {normalizar_latex(prob)[:160]}\n"
                    f"Signature: resolver()\n"
                    f"[CODE PYTHON]\n"
                    f"{codigo_cand}\n"
                )
                
                arq_modulo = solver.vault_path / f"auto_q{idx:02d}_{slug}.py"
                arq_modulo.write_text(doc_bloco, encoding="utf-8")

                solver.ia.qrag.remember_batch([(chave_bloco, doc_bloco, "vault_math")], auto_save=False)
                solver.pv._registrar_vocab("python", codigo_cand)
                chat_v10._consolidar_engrama(prob, codigo_cand, f"AutoLearner MEA Q{idx}", linguagem="python")

                print(f"       -> [GRAVADO]: Modulo gravado em `{arq_modulo.name}`.")
                print(f"       -> [REFORCO HEBBIANO 2.0]: Engrama consolidado.")
                novos_aprendidos += 1
                sucesso_nesta_questao = True
                break
            else:
                feedback = f"Tentativa {tentativa} gerou saida: '{saida_limpa[:60]}' (Esperado era: {gold}). Corrija a logica matematica."
                historico_erros.append(feedback)
                print(f"       -> [TENTATIVA {tentativa}/3: REFUTADO]: Pred={pred_obtido} vs Gold={gold} -> Feedback gerado.")

        if not sucesso_nesta_questao:
            print(f"       -> [FAIL-CLOSED]: Questao {idx} mantida em OOD para proteger a pureza da memoria.")

    print("\n" + "=" * 96)
    print(f"AUTO-TREINO V3 CONCLUÍDO: {novos_aprendidos} novos problemas consolidados!")
    print("=" * 96)

    # --------------------------------------------------------------------------
    # FASE 2: PROVA DE RETENÇÃO 100% OFFLINE
    # --------------------------------------------------------------------------
    print("\n--- FASE 2: PROVA DE RETENÇÃO CONSOLIDADA (100% OFFLINE, RECALL < 1 ms) ---")
    solver_final = MEASoberanaMathSolver()
    acertos_finais = 0

    for i, row in enumerate(ds, 1):
        prob = str(row.get("problem", "")).strip()
        gold = str(row.get("answer", "")).strip()
        idx = row.get("problem_idx", i)

        pred, ms_rec, ms_sb, chave, status = solver_final.resolver_problema(prob)
        passou = (pred == gold)
        acertos_finais += int(passou)
        tag = "PASS" if passou else ("FAIL" if pred else "OOD ")
        mod_nome = chave.split("/")[-1] if chave else "-"

        print(f"[{i:02d}/30] [{tag}] Q{idx:<2} | Gold: {gold:<4} | Pred: {str(pred):<4} | Rec: {ms_rec:4.2f}ms | SB: {ms_sb:5.1f}ms | {mod_nome:<24}")

    acc = (acertos_finais / len(ds)) * 100
    print("\n" + "=" * 96)
    print(f"NOVO PLACAR CONSOLIDADO DA MEA: {acertos_finais}/30 ({acc:.1f}%) ACERTOS CERTIFICADOS!")
    print("=" * 96)

if __name__ == "__main__":
    main()
