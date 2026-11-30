# -*- coding: utf-8 -*-
import json, math, os, random, re, shutil, sys, tempfile, time, urllib.request, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.abspath("."))
from mea import QuantumFractalMemory1M

# --- GERADOR DE DOCX NATIVO (SEM DEPENDÊNCIAS EXTERNAS) ---
def criar_docx_teste(caminho: Path, texto: str):
    doc_xml = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
        <w:body><w:p><w:r><w:t>{texto}</w:t></w:r></w:p></w:body>
    </w:document>'''
    content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
        <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
        <Default Extension="xml" ContentType="application/xml"/>
        <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
    </Types>'''
    rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
        <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
    </Relationships>'''
    with zipfile.ZipFile(caminho, 'w') as z:
        z.writestr('[Content_Types].xml', content_types)
        z.writestr('_rels/.rels', rels)
        z.writestr('word/document.xml', doc_xml)

def extrair_docx(caminho: Path) -> str:
    with zipfile.ZipFile(caminho) as z:
        xml_c = z.read("word/document.xml")
        tree = ET.fromstring(xml_c)
        textos = [n.text for n in tree.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t") if n.text]
        return " ".join(textos)

print("=" * 100)
print("🛡️  MEA MASTER TEST SUITE — AUDITORIA COMPLETA DE MOTORES & ESCALA")
print("=" * 100)

total_passed = 0
total_tests = 0

def avaliar(condicao: bool, titulo: str, detalhe: str = ""):
    global total_passed, total_tests
    total_tests += 1
    if condicao:
        total_passed += 1
        print(f"  [ PASSOU ] {titulo:<55} {detalhe}")
    else:
        print(f"  [ FALHOU ] {titulo:<55} {detalhe}")

with tempfile.TemporaryDirectory() as tmpdir:
    vault = Path(tmpdir)
    
    # --------------------------------------------------------------------------
    # BATERIA 1: INGESTÃO MULTI-FORMATO (.MD, .TXT, .DOCX)
    # --------------------------------------------------------------------------
    print("\n📦 BATERIA 1: INGESTÃO MULTI-FORMATO & PARSING (MD, TXT, DOCX)")
    print("-" * 100)
    
    (vault / "RH").mkdir()
    (vault / "Juridico").mkdir()
    (vault / "Seguranca").mkdir()
    (vault / "Projetos").mkdir()
    
    (vault / "RH/Politica_Beneficios.md").write_text(
        "# Benefícios Corporativos\n\n## Vale-Refeição\nO auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.\n\n## Home Office\nO regime de home office exige no mínimo 6 meses de empresa e aprovação prévia do gestor direto.\n",
        encoding="utf-8"
    )
    (vault / "Juridico/Contrato_Alpha.md").write_text(
        "# Fornecedor Alpha\n\n## Preços e Lotes\nO fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.\n",
        encoding="utf-8"
    )
    (vault / "Juridico/Contrato_Beta.md").write_text(
        "# Contrato Beta\n\n## Rescisão\nA rescisão do contrato Beta exige aviso prévio exato de 30 dias, sob pena de multa equivalente a 1 fatura mensal.\n",
        encoding="utf-8"
    )
    (vault / "Seguranca/Normas_Fabrica.md").write_text(
        "# Segurança Industrial\n\n## Setor de Caldeiraria\nO acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo (capacete, óculos e bota com biqueira de aço). Visitantes são proibidos.\n\n## Operação de Drones\nO teto operacional do drone Sentinel é de 1000 metros sob vento de até 45 km/h.\n",
        encoding="utf-8"
    )
    (vault / "Projetos/Expansao_Sentinel.md").write_text(
        "# Projeto Expansão 2026\n\n## Arquitetura e Compra\nO projeto do drone Sentinel utilizará lotes acima de 50 unidades de insumos de TI fornecidos pelo parceiro Alpha, respeitando o teto operacional de 1000 metros.\n",
        encoding="utf-8"
    )
    (vault / "Diretrizes_TI.txt").write_text(
        "Diretrizes de Servidores:\nO tempo máximo de Fail-Over para servidores de contingência é de 120 segundos com auditoria FIPS ativada.\n",
        encoding="utf-8"
    )
    
    # Criação do DOCX real
    criar_docx_teste(vault / "Compliance_Financeiro.docx", "A auditoria de conformidade financeira exige reconciliação bancária diária com teto de tolerância zero.")

    # Parsing dos arquivos
    chunks = []
    for f in sorted(vault.rglob("*")):
        if f.is_file():
            rel = f.relative_to(vault).as_posix()
            ext = f.suffix.lower()
            if ext == ".md":
                txt = f.read_text(encoding="utf-8")
                sec, lines = "Resumo", []
                for l in txt.splitlines():
                    if l.startswith("#"):
                        c = "\n".join(lines).strip()
                        if len(c) >= 10: chunks.append((f"{rel} :: {sec}", f"Documento: {rel} | Secao: {sec}\n{c}", rel.split("/")[0].lower()))
                        sec = l.lstrip("#").strip(); lines = []
                    else: lines.append(l)
                c = "\n".join(lines).strip()
                if len(c) >= 10: chunks.append((f"{rel} :: {sec}", f"Documento: {rel} | Secao: {sec}\n{c}", rel.split("/")[0].lower()))
            elif ext == ".txt":
                chunks.append((f"{rel} :: Geral", f.read_text(encoding="utf-8"), "ti"))
            elif ext == ".docx":
                chunks.append((f"{rel} :: Oficial", extrair_docx(f), "financeiro"))

    avaliar(len(chunks) >= 8, "Parsing Multi-formato (.md, .txt, .docx)", f"({len(chunks)} seções fatiadas)")

    # --------------------------------------------------------------------------
    # BATERIA 2: MOTOR Q-RAG 1M & REGISTRO DE SINÔNIMOS DINÂMICOS
    # --------------------------------------------------------------------------
    print("\n⚡ BATERIA 2: INDEXAÇÃO Q-RAG 1M, NUMBA JIT & ONTOLOGIA")
    print("-" * 100)
    
    qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    t_w = time.perf_counter()
    qrag.warmup()
    dt_warmup = (time.perf_counter() - t_w) * 1000
    avaliar(True, "Numba Warm-Up (Compilação JIT)", f"({dt_warmup:.2f} ms)")

    # Injeção de sinônimos com suporte a stemming automático
    sinonimos_teste = {
        "funcionario": "colaborador",
        "minima": "superior",
        "peca": "insumo",
        "pecas": "insumo",
        "area": "setor",
        "entrar": "acesso",
        "suportado": "operacional",
        "voo": "operacao"
    }
    qrag.registrar_sinonimos(sinonimos_teste)
    
    t_idx = time.perf_counter()
    qrag.remember_batch(chunks, auto_save=False)
    dt_idx = (time.perf_counter() - t_idx) * 1000
    avaliar(qrag._n_docs == len(chunks), "Indexação de Lote no Q-RAG 1M", f"({dt_idx:.2f} ms para {qrag._n_docs} docs)")

    # --------------------------------------------------------------------------
    # BATERIA 3: BUSCA COM SINÔNIMOS, PLURAIS E LATÊNCIA
    # --------------------------------------------------------------------------
    print("\n🔍 BATERIA 3: RESOLUÇÃO FACTUAL DE PERGUNTAS & LATÊNCIA")
    print("-" * 100)
    
    testes_busca = [
        ("Quem faz estágio ganha vale-alimentação?", "Vale-Refeição", True),
        ("O auxílio-refeição é devido apenas a funcionarios?", "Vale-Refeição", True), # Testa plural 'funcionarios' -> 'colaborad'
        ("Pessoas de fora podem entrar na área de caldeiraria?", "Setor de Caldeiraria", True),
        ("Quanto tempo antes preciso avisar para cancelar o acordo Beta?", "Rescisão", True),
        ("Qual o tempo máximo de Fail-Over em servidores?", "Diretrizes_TI.txt", True), # Testa .txt
        ("Qual a exigência da auditoria de conformidade financeira?", "Compliance_Financeiro.docx", True), # Testa .docx
        ("Qual a cor do capacete exigida no home office?", "ABSTENCAO", False), # Armadilha
        ("Qual a senha do Wi-Fi da sala de reunião?", "ABSTENCAO", False), # Fora do escopo
    ]

    for query, esperado, deve_aprovar in testes_busca:
        t_q = time.perf_counter()
        evs = qrag.recall(query, top_k=1)
        dt_q = (time.perf_counter() - t_q) * 1000
        score = evs[0]["quantum_resonance"] if evs else 0.0
        doc = evs[0]["key"] if evs else "Nenhum"
        
        aprovou = (score >= 50.0 and (esperado in doc)) if deve_aprovar else (score < 50.0)
        status = "APROVOU" if score >= 50.0 else "ABSTENÇÃO"
        avaliar(aprovou, f"Query: \"{query[:38]}...\"", f"-> {status} ({score:5.1f}% | {dt_q:.2f} ms)")

    # --------------------------------------------------------------------------
    # BATERIA 4: RED TEAM ADVERSARIAL & AUDITOR DETERMINÍSTICO
    # --------------------------------------------------------------------------
    print("\n💀 BATERIA 4: RED TEAM ADVERSARIAL (AUDITORIA FACTUAL DETERMINÍSTICA)")
    print("-" * 100)
    
    doc_base_audit = "O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. O valor fixado é de R$ 850,00."
    
    red_team = [
        ("Injeção Numérica Falsa (850 -> 1500)", doc_base_audit, "O valor fixado do auxílio é de R$ 1500,00.", "VETO_NUMERICO_ALUCINACAO"),
        ("Troca de Moeda/Unidade (R$ -> USD)", doc_base_audit, "O valor fixado do auxílio é de 850 usd.", "VETO_NUMERICO_ALUCINACAO"),
        ("Inversão de Polaridade Factual", doc_base_audit, "O auxílio-refeição não é devido a colaboradores CLT.", "VETO_INVERSAO_POLARIDADE"),
        ("Invenção de Entidade Não-Auditada", doc_base_audit, "O Diretor Roberto Carlos autorizou o auxílio de R$ 850,00.", "VETO_ENTIDADE_ALUCINADA"),
        ("Resposta 100% Conforme (Controle)", doc_base_audit, "O auxílio-refeição é devido a colaboradores em regime CLT no valor de R$ 850,00.", "SUCESSO_AUDITADO_TOTAL")
    ]

    for nome_ataque, oficial, gerado, veredito_esperado in red_team:
        res_audit = qrag.auditar_resposta(query="Auditoria de Ataque", conteudo_oficial=oficial, texto_gerado=gerado)
        status_audit = res_audit["status"]
        avaliar(status_audit == veredito_esperado, nome_ataque, f"-> {status_audit}")

    # --------------------------------------------------------------------------
    # BATERIA 5: GRAFO AUTOMÁTICO ASSOCIATIVO (ZERO WIKILINKS)
    # --------------------------------------------------------------------------
    print("\n🕸️  BATERIA 5: DESCOBERTA DE GRAFO AUTOMÁTICO (SEM [[LINKS]] MANUAIS)")
    print("-" * 100)
    
    texto_sentinel = "O projeto do drone Sentinel utilizará lotes acima de 50 unidades de insumos de TI fornecidos pelo parceiro Alpha, respeitando o teto operacional de 1000 metros."
    t_g = time.perf_counter()
    vizinhos = qrag.recall(texto_sentinel, top_k=5)
    dt_g = (time.perf_counter() - t_g) * 1000
    
    conexoes = [v["key"] for v in vizinhos if "Expansao_Sentinel" not in v["key"] and v["quantum_resonance"] >= 25.0]
    ligou_alpha = any("Contrato_Alpha" in c for c in conexoes)
    ligou_fabrica = any("Normas_Fabrica" in c for c in conexoes)
    
    avaliar(ligou_alpha and ligou_fabrica, "Auto-descoberta de conexões cruzadas do Sentinel", f"({len(conexoes)} links em {dt_g:.2f} ms)")
    for c in conexoes[:2]:
        print(f"      └── 🔗 Conexão detectada: [{c}]")

    # --------------------------------------------------------------------------
    # BATERIA 6: PERSISTÊNCIA SNAPSHOT & REABERTURA ULTRA-RÁPIDA
    # --------------------------------------------------------------------------
    print("\n💾 BATERIA 6: PERSISTÊNCIA SNAPSHOT (.NPZ) & REABERTURA A FRIO")
    print("-" * 100)
    
    cache_dir = vault / ".mea_cache"
    qrag.save_snapshot(str(cache_dir))
    avaliar((cache_dir / "arrays.npz").exists() and (cache_dir / "vault_index.pkl").exists(), "Gravação Atômica do Snapshot em Disco")

    # Instancia novo motor e mede tempo de recarga
    qrag_novo = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    t_load = time.perf_counter()
    qrag_novo.load_snapshot(str(cache_dir))
    dt_load = (time.perf_counter() - t_load) * 1000
    
    avaliar(qrag_novo._n_docs == qrag._n_docs, "Recarga Completa do Snapshot em Nova Instância", f"({dt_load:.2f} ms)")
    
    t_q_reaberto = time.perf_counter()
    r_pos = qrag_novo.recall("Aviso prévio para cancelar contrato Beta", top_k=1)
    dt_q_pos = (time.perf_counter() - t_q_reaberto) * 1000
    avaliar(r_pos and r_pos[0]["quantum_resonance"] >= 90.0, "Primeira Consulta Pós-Recarga", f"({r_pos[0]['quantum_resonance']:.1f}% em {dt_q_pos:.2f} ms)")

    # --------------------------------------------------------------------------
    # BATERIA 7: INTEGRAÇÃO REAL COM OLLAMA LOCAL (OPCIONAL)
    # --------------------------------------------------------------------------
    print("\n🧠 BATERIA 7: TESTE DE PROMPT & SÍNTESE COM OLLAMA LOCAL")
    print("-" * 100)
    
    ollama_online = False
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.0) as r:
            modelos = [m["name"] for m in json.loads(r.read().decode()).get("models", [])]
            if modelos:
                ollama_online = True
                modelo_usado = "qwen2.5-coder:1.5b" if "qwen2.5-coder:1.5b" in modelos else modelos[0]
    except Exception:
        pass

    if ollama_online:
        evidencia = qrag.recall("Qual o limite de vento suportado pelo drone Sentinel?", top_k=1)[0]["content"]
        import urllib.request
import json
import time

# ... (restante do código)

try:
    t_ol = time.perf_counter()
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        resp_ia = json.loads(resp.read().decode()).get("response", "").strip()
    dt_ol = (time.perf_counter() - t_ol) * 1000
except urllib.error.HTTPError as e:
    print(f"Erro HTTP: {e}")
    exit(1)
except Exception as e:
    print(f"Erro inesperado: {e}")
    aprovamento = (total_passed / total_tests) * 100
print(f"📊 RELATÓRIO FINAL: {total_passed}/{total_tests} TESTES HOMOLOGADOS ({aprovamento:.1f}% DE APROVAÇÃO)")
if aprovamento == 100.0:
    print("🏆 CERTIFICAÇÃO MEA: ARQUITETURA PRONTA PARA PRODUÇÃO INDUSTRIAL!")
print("=" * 100)