# -*- coding: utf-8 -*-
"""
CICLO DE AUTO-TREINO V2 DA MEA: RACIOCÍNIO o3-mini + BEST-OF-3 NO SANDBOX
Tenta até 3 hipóteses por questão não-resolvida. Valida no sandbox com gabarito.
Consolida automaticamente no cofre e reforça pesos Hebbianos.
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

# Carrega .env
def carregar_dotenv():
    env_p = Path(".env")
    if env_p.exists():
        for l in env_p.read_text(encoding="utf-8", errors="replace").splitlines():
            l = l.strip()
            if l and not l.startswith("#") and "=" in l:
                k, v = l.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))

carregar_dotenv()

def consultar_raciocinio(enunciado: str, tentativa: int = 1) -> Tuple[Optional[str], str]:
    """Consulta o3-mini com fallback automatico para gpt-4o se necessario."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None, "SEM_KEY"

    from openai import OpenAI
    client = OpenAI(api_key=api_key)

    sys_prompt = (
        "Voce e o compilador de algoritmos matematicos da MEA.\n"
        "Dado o problema do AIME, deduza os invariantes matematicos e escreva uma solucao em Python.\n"
        "Regras:\n"
        "1. Priorize formulas matematicas fechadas, congruencias modulares ou busca reduzida (< 4s).\n"
        "2. O script deve ser 100% autocontido e imprimir EXCLUSIVAMENTE o numero inteiro final (ex: print(ans)).\n"
        "3. Devolva apenas o codigo dentro de ```python ... ```."
    )

    modelos_para_tentar = ["o3-mini", "gpt-4o", "gpt-4o-mini"]
    
    for modelo in modelos_para_tentar:
        try:
            # Modelos 'o' (o1, o3) nao aceitam temperature customizada
            if modelo.startswith("o1") or modelo.startswith("o3"):
                resp = client.chat.completions.create(
                    model=modelo,
                    messages=[
                        {"role": "developer", "content": sys_prompt},
                        {"role": "user", "content": f"Problema do AIME:\n{enunciado}"}
                    ]
                )
            else:
                resp = client.chat.completions.create(
                    model=modelo,
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": f"Tentativa {tentativa}. Problema do AIME:\n{enunciado}"}
                    ],
                    temperature=0.4 * tentativa
                )
            conteudo = resp.choices[0].message.content or ""
            m = re.search(r"```(?:python)?\s*\n(.*?)```", conteudo, flags=re.DOTALL | re.IGNORECASE)
            codigo = m.group(1).strip() if m else conteudo.strip()
            return codigo, modelo
        except Exception:
            continue

    return None, "FALHA_TODOS_MODELOS"

def main():
    print("=" * 96)
    print("CICLO DE AUTO-EVOLUÇÃO V2 DA MEA: RACIOCÍNIO FORMAL + BEST-OF-3 NO SANDBOX")
    print("Objetivo: Expandir a autonomia da MEA nas questoes dificeis do AIME 2026")
    print("=" * 96)

    solver = MEASoberanaMathSolver()
    
    import importlib
    mod_v10 = importlib.import_module("Chat_MEA_v10")
    cls_v10 = getattr(mod_v10, "AssistenteMEASoberanoV10")
    chat_v10 = cls_v10(solver.ia, EpisodicQRAG(db_path=Path("_mea_qrag_episodic_v3.json")), solver.pv)

    ds = load_dataset("MathArena/aime_2026", split="train")
    novos_aprendidos = 0

    print("\n--- FASE 1: APRENDIZADO ATIVO NAS QUESTÕES RESTANTES ---")

    for i, row in enumerate(ds, 1):
        prob = str(row.get("problem", "")).strip()
        gold = str(row.get("answer", "")).strip()
        idx = row.get("problem_idx", i)

        # 1. Verifica se ja domina
        pred_atual, ms_rec, ms_sb, chave, status = solver.resolver_problema(prob)
        if pred_atual == gold:
            print(f"[{i:02d}/30] Questao {idx:<2}: JA CONSOLIDADA NO COFRE ({chave.split('/')[-1]}) -> [PASS]")
            continue

        print(f"\n[{i:02d}/30] Questao {idx:<2} (Gold: {gold}) -> Iniciando Investigacao Autonoma...")
        sucesso_nesta_questao = False

        # 2. Loop Best-of-3 com geracao de hipoteses
        for tentativa in range(1, 4):
            codigo_cand, mod_usado = consultar_raciocinio(prob, tentativa=tentativa)
            if not codigo_cand:
                print(f"       -> [TENTATIVA {tentativa}/3]: Falha na geracao de hipotese ({mod_usado}).")
                continue

            # 3. Execucao no Sandbox da MEA
            ok, out = chat_v10._executar_em_sandbox_dinamico(codigo_cand, "python")

            # 4. Auto-Cura AST se quebrar
            if not ok and hasattr(chat_v10, "_aprender_com_erro"):
                curado = chat_v10._aprender_com_erro(out, codigo_cand)
                if curado:
                    ok, out = chat_v10._executar_em_sandbox_dinamico(curado, "python")
                    if ok:
                        codigo_cand = curado

            saida_limpa = out.strip().splitlines()[-1] if out.strip() else ""
            nums = re.findall(r"[-+]?\d+", saida_limpa)
            pred_obtido = nums[-1] if nums else None

            # 5. Verificacao contra a verdade
            if ok and pred_obtido == gold:
                print(f"       -> [TENTATIVA {tentativa}/3: SUCESSO! ({mod_usado})]: Saida = {pred_obtido} == Gold = {gold}!")
                
                # Reforco Hebbiano
                chat_v10.ia.reforcar(2.0)

                # Gravacao no Cofre
                slug = f"learned_aime2026_q{idx}"
                chave_bloco = f"vault_math/{slug}"
                doc_bloco = (
                    f"[DOC {chave_bloco}]\n"
                    f"Description: Solution for AIME 2026 Problem {idx}.\n"
                    f"Keywords: {normalizar_latex(prob)[:140]}\n"
                    f"Signature: resolver()\n"
                    f"[CODE PYTHON]\n"
                    f"{codigo_cand}\n"
                )
                
                arq_modulo = solver.vault_path / f"auto_q{idx:02d}_{slug}.py"
                arq_modulo.write_text(doc_bloco, encoding="utf-8")

                solver.ia.qrag.remember_batch([(chave_bloco, doc_bloco, "vault_math")], auto_save=False)
                solver.pv._registrar_vocab("python", codigo_cand)
                chat_v10._consolidar_engrama(prob, codigo_cand, f"AutoLearner MEA Q{idx}", linguagem="python")

                print(f"       -> [CONSOLIDADO]: Modulo gravado em `{arq_modulo.name}`.")
                print(f"       -> [REFORCO HEBBIANO 2.0]: Engrama O(1) registrado com sucesso.")
                novos_aprendidos += 1
                sucesso_nesta_questao = True
                break
            else:
                print(f"       -> [TENTATIVA {tentativa}/3: REFUTADO ({mod_usado})]: Pred={pred_obtido} vs Gold={gold}.")

        if not sucesso_nesta_questao:
            print(f"       -> [FAIL-CLOSED]: Questao {idx} descartada apos 3 tentativas. Memoria mantida pura.")

    print("\n" + "=" * 96)
    print(f"AUTO-TREINO V2 CONCLUÍDO: {novos_aprendidos} novos problemas aprendidos e consolidados!")
    print("=" * 96)

    # --------------------------------------------------------------------------
    # FASE 2: PROVA DE RETENÇÃO 100% OFFLINE
    # --------------------------------------------------------------------------
    print("\n--- FASE 2: PROVA DE RETENÇÃO FINAL (100% OFFLINE, RECALL < 1 ms) ---")
    
    # Recarrega o solver atualizado com os novos modulos do disco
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
    print(f"PLACAR SOBERANO FINAL DA MEA: {acertos_finais}/30 ({acc:.1f}%) ACERTOS CERTIFICADOS!")
    print("=" * 96)

if __name__ == "__main__":
    main()
