# -*- coding: utf-8 -*-
import json
import os
import random
import tempfile
import time
import urllib.request
from pathlib import Path
from mea import QuantumFractalMemory1M

def parse_markdown_sections(vault_dir: Path):
    """Fatia arquivos .md reais por cabeçalhos (# / ##) preservando arquivo e seção."""
    chunks = []
    for md_path in sorted(vault_dir.rglob("*.md")):
        rel = md_path.relative_to(vault_dir).as_posix()
        texto = md_path.read_text(encoding="utf-8")
        # Remove frontmatter YAML se houver
        if texto.startswith("---"):
            partes = texto.split("---", 2)
            if len(partes) == 3:
                texto = partes[2]

        secao_atual = "Resumo"
        linhas_sec = []
        for linha in texto.splitlines():
            s = linha.strip()
            if s.startswith("#"):
                corpo = "\n".join(linhas_sec).strip()
                if len(corpo) >= 15:
                    chunks.append((f"{rel} :: {secao_atual}", corpo, rel.split("/")[0].lower(), rel, secao_atual))
                secao_atual = s.lstrip("#").strip()
                linhas_sec = []
            else:
                linhas_sec.append(linha)
        corpo = "\n".join(linhas_sec).strip()
        if len(corpo) >= 15:
            chunks.append((f"{rel} :: {secao_atual}", corpo, rel.split("/")[0].lower(), rel, secao_atual))
    return chunks

def consultar_ollama_se_ativo(pergunta: str, nota_oficial: str):
    try:
        req_tags = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        with urllib.request.urlopen(req_tags, timeout=1.2) as r:
            modelos = [m["name"] for m in json.loads(r.read().decode()).get("models", [])]
        if not modelos:
            return None, None
        modelo = "qwen2.5-coder:1.5b" if "qwen2.5-coder:1.5b" in modelos else modelos[0]
        prompt = (
            f"Responda em 1 frase curta em português usando APENAS a nota abaixo. "
            f"Não invente números.\nNota: {nota_oficial}\nPergunta: {pergunta}"
        )
        payload = json.dumps({"model": modelo, "prompt": prompt, "stream": False, "options": {"temperature": 0.1}}).encode("utf-8")
        req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            return modelo, json.loads(resp.read().decode()).get("response", "").strip()
    except Exception:
        return None, None

with tempfile.TemporaryDirectory() as tmpdir:
    vault = Path(tmpdir)
    notas_principais = {
        "RH/Politica_Beneficios.md": """---
tags: [rh, clt, beneficios]
---
# Benefícios Corporativos

## Vale-Refeição
O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.

## Home Office
O regime de home office exige no mínimo 6 meses de empresa e aprovação prévia do gestor direto.
""",
        "Juridico/Contrato_Alpha.md": """# Fornecedor Alpha

## Preços e Lotes
O fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.
""",
        "Juridico/Contrato_Beta.md": """# Contrato Beta

## Rescisão
A rescisão do contrato Beta exige aviso prévio exato de 30 dias, sob pena de multa equivalente a 1 fatura mensal.
""",
        "Seguranca/Normas_Fabrica.md": """# Segurança Industrial

## Setor de Caldeiraria
O acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo (capacete, óculos e bota com biqueira de aço). Visitantes são proibidos.

## Operação de Drones
O teto operacional do drone Sentinel é de 1000 metros sob vento de até 45 km/h.
""",
        "Projetos/Expansao_Sentinel.md": """# Projeto Expansão 2026

## Arquitetura e Compra
O projeto do drone Sentinel utilizará lotes acima de 50 unidades de insumos de TI fornecidos pelo parceiro Alpha, respeitando o teto operacional de 1000 metros.
""",
    }

    for rel, conteudo in notas_principais.items():
        arq = vault / rel
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(conteudo, encoding="utf-8")

    # Gera +495 arquivos .md realistas (total = 500 arquivos .md, ~1.500 seções)
    random.seed(42)
    temas = ["auditoria", "logistica", "faturamento", "infraestrutura", "qualidade", "suporte", "compras", "fiscal"]
    arq_dir = vault / "Arquivo"
    arq_dir.mkdir(exist_ok=True)
    for i in range(495):
        t1, t2 = random.sample(temas, 2)
        md_txt = (
            f"# Ata Operacional {i:04d}\n\n"
            f"## Contexto\nRegistro interno de {t1} referente ao ciclo mensal {i % 12 + 1}.\n\n"
            f"## Ações\nRevisão de procedimento padrão de {t2} para a unidade regional {i % 8}.\n\n"
            f"## Métricas\nIndicador de conformidade código nota_{i:04d} sem pendências críticas.\n"
        )
        (arq_dir / f"ata_{i:04d}.md").write_text(md_txt, encoding="utf-8")

    # 1. Parsing de disco + Indexação na MEA
    t0 = time.perf_counter()
    secoes = parse_markdown_sections(vault)
    t_parse = (time.perf_counter() - t0) * 1000

    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    t1 = time.perf_counter()
    qrag.remember_batch([(k, c, cat) for k, c, cat, _, _ in secoes], auto_save=False)
    t_idx = (time.perf_counter() - t1) * 1000

    print("=" * 92)
    print("MEA OBSIDIAN (MEA VAULT) — VALIDACAO REAL EM COFRE DE 500 ARQUIVOS .MD")
    print("=" * 92)
    print(f"Arquivos .md lidos : 500 | Seções fatiadas: {len(secoes)}")
    print(f"Tempo Parse Disco  : {t_parse:.2f} ms | Indexação MEA 1M: {t_idx:.2f} ms\n")

    # 2. Busca por Seção (Sinônimos + Armadilhas)
    print("-" * 92)
    print("TESTE 1: BUSCA INSTANTANEA COM CITACAO EXATA (ARQUIVO :: SECAO)")
    print("-" * 92)
    queries = [
        ("Quem faz estágio ganha vale-alimentação?", "RH/Politica_Beneficios.md :: Vale-Refeição", True),
        ("Qual calçado de proteção preciso usar perto das caldeiras?", "Seguranca/Normas_Fabrica.md :: Setor de Caldeiraria", True),
        ("Quanto tempo antes preciso avisar para cancelar o acordo Beta?", "Juridico/Contrato_Beta.md :: Rescisão", True),
        ("Qual o valor máximo por item que a Alpha pode cobrar?", "Juridico/Contrato_Alpha.md :: Preços e Lotes", True),
        ("Qual a cor do capacete exigida no home office?", "ABSTENCAO", False),
        ("O fornecedor Beta entrega insumos de TI para estagiários?", "ABSTENCAO", False),
        ("Qual a senha do Wi-Fi da diretoria?", "ABSTENCAO", False),
    ]
    acertos = 0
    for perg, esp, deve_achar in queries:
        ts = time.perf_counter()
        res = qrag.recall(perg, top_k=1)
        ms = (time.perf_counter() - ts) * 1000
        score = res[0]["quantum_resonance"] if res else 0.0
        key = res[0]["key"] if res else "NENHUM"
        ok = (score >= 65.0 and key == esp) if deve_achar else (score < 65.0)
        acertos += int(ok)
        tag = "APROVADO" if score >= 65.0 else "ABSTENCAO"
        print(f"  [{'OK' if ok else 'ERRO'}] {tag:<9} ({score:5.1f}% | {ms:5.2f} ms) -> {key}")
    print(f"  Placar Busca Vault: {acertos}/{len(queries)}\n")

    # 3. Grafo Associativo Automático estilo Obsidian (Zero [[links]] manuais)
    print("-" * 92)
    print("TESTE 2: GRAFO AUTOMATICO ENTRE NOTAS .MD (DESCOBERTO PELA MEA SEM [[LINKS]])")
    print("-" * 92)
    t_g = time.perf_counter()
    nota_origem = "Projetos/Expansao_Sentinel.md"
    texto_origem = "O projeto do drone Sentinel utilizará lotes acima de 50 unidades de insumos de TI fornecidos pelo parceiro Alpha, respeitando o teto operacional de 1000 metros."
    vizinhos = qrag.recall(texto_origem, top_k=5)
    t_grafo = (time.perf_counter() - t_g) * 1000
    print(f"  Nó Origem: [{nota_origem}] (Tempo descoberta: {t_grafo:.2f} ms)")
    conexoes = 0
    for v in vizinhos:
        if not v["key"].startswith(nota_origem) and v["quantum_resonance"] >= 25.0:
            print(f"    └── 🔗 Ligado automaticamente a: [{v['key']}] (Força: {v['quantum_resonance']}%)")
            conexoes += 1
    print(f"  Conexões automáticas encontradas: {conexoes}\n")

    # 4. Auditoria Pós-LLM (Claim Grounding + Ollama real se disponível)
    print("-" * 92)
    print("TESTE 3: SINTESE AUDITADA SOBRE NOTA .MD (CLAIM GROUNDING + OLLAMA)")
    print("-" * 92)
    ev_alpha = qrag.recall("Qual o teto de preço para o fornecedor Alpha?", top_k=1)[0]["content"]
    audit_aluc = qrag.auditar_claims_detalhado(
        "Qual o teto do fornecedor Alpha?",
        ev_alpha,
        "O fornecedor Alpha entrega insumos de TI com teto de R$ 150,00. O frete custa R$ 200,00 extras."
    )
    print(f"  Veto de alucinação (Claim-Level): status={audit_aluc['status']} | motivo={audit_aluc['motivo']}")

    modelo, resp_ollama = consultar_ollama_se_ativo("Qual o teto de preço e condição de frete do fornecedor Alpha?", ev_alpha)
    if resp_ollama:
        audit_real = qrag.auditar_resposta("Qual o teto do fornecedor Alpha?", ev_alpha, resp_ollama)
        print(f"  Ollama ({modelo}) cru : \"{resp_ollama}\"")
        print(f"  Veredito Auditor MEA : {audit_real['status']} -> \"{audit_real['resposta_segura']}\"")
    else:
        print("  (Ollama offline no momento — auditoria determinística validada localmente!)")
    print("=" * 92)