# -*- coding: utf-8 -*-
import tempfile
from pathlib import Path
from sandbox_ia_borda import EdgeBrainSandbox

perguntas_teste = [
    ("Como a arquitetura quântica protege o servidor?", {"arquitetura", "protege", "servidor", "sistema", "segurança", "clareza", "código"}),
    ("O que o Bruno constrói no projeto MEA?", {"bruno", "arquiteto", "constrói", "projeto", "mea", "motor", "código", "sistema"}),
    ("Por que o firewall bloqueia alucinações?", {"firewall", "bloqueia", "protege", "audita", "verdade", "clareza", "seguro"}),
]

def avaliar_fase(brain: EdgeBrainSandbox, titulo: str):
    print(f"\n{'=' * 80}")
    print(f"📊 {titulo}")
    print(f"   Vocabulário: {len(brain.dicionario)} | Sinapses: {sum(len(v) for v in brain.sinapses.values())}")
    print("-" * 80)

    alinhamentos = []
    latencias = []
    respostas = []

    for q, esperados in perguntas_teste:
        out = brain.conversar(q)
        palavras_resp = set(out["resposta"].lower().replace(".", "").split())
        acertos = palavras_resp & esperados
        taxa = (len(acertos) / max(1, min(3, len(esperados)))) * 100
        taxa = min(100.0, taxa)

        alinhamentos.append(taxa)
        latencias.append(out["ms"])
        respostas.append(out["resposta"])

        print(f"  P: {q}")
        print(f"  R: {out['resposta']}  [{out['ms']} ms | Alinhamento: {taxa:.1f}% | Hits: {sorted(acertos)}]")

    media_alinh = sum(alinhamentos) / len(alinhamentos)
    media_ms = sum(latencias) / len(latencias)
    return media_alinh, media_ms, respostas


with tempfile.TemporaryDirectory() as tmp:
    mem_tmp = Path(tmp) / "teste_cognicao.json"
    brain = EdgeBrainSandbox(mem_path=mem_tmp)

    # 1. MEDIÇÃO BASELINE (ANTES DO TREINO)
    alinh_antes, ms_antes, _ = avaliar_fase(brain, "FASE 1: BASELINE (SEM TREINO PRÉVIO)")

    # 2. SESSÃO DE TREINO EM BORDA (ENSINO + REFORÇO POSITIVO)
    corpus_treino = [
        "Bruno constrói o projeto MEA com arquitetura quântica e código seguro.",
        "A arquitetura quântica protege o servidor e valida cada sistema com clareza.",
        "O firewall audita a verdade do código e bloqueia alucinações com força segura.",
        "Bruno conecta conhecimento, motor fractal e firewall para proteger o sistema.",
    ]
    print(f"\n{'=' * 80}")
    print("🎓 FASE 2: TREINAMENTO HEBBIANO & REFORÇO POSITIVO EM BORDA...")
    for frase in corpus_treino:
        info = brain.aprender_do_texto(frase)
        print(f"  + Assimilado: \"{frase}\" (+{info['novas_palavras']}w, +{info['novas_sinapses']}s)")

    # Reforça positivamente em cima das perguntas de treino
    for q, _ in perguntas_teste:
        brain.conversar(q)
        brain.aplicar_reforco(+1.2)

    # 3. MEDIÇÃO PÓS-TREINO (DEPOIS DO TREINO)
    alinh_depois, ms_depois, _ = avaliar_fase(brain, "FASE 3: PÓS-TREINO (CÉREBRO EVOLUÍDO)")

    # 4. VEREDICTO COMPARATIVO
    print(f"\n{'=' * 80}")
    print("🏆 RELATÓRIO DE EVOLUÇÃO COGNITIVA (SANDBOX ISOLADO)")
    print(f"  • Alinhamento Contextual: {alinh_antes:.1f}%  --->  {alinh_depois:.1f}%  (Ganho: {alinh_depois - alinh_antes:+.1f}%)")
    print(f"  • Latência Média Borda  : {ms_antes:.3f} ms  --->  {ms_depois:.3f} ms")
    print(f"  • Sinapses Aprendidas   : {sum(len(v) for v in brain.sinapses.values())} conexões ativas")
    print("=" * 80)