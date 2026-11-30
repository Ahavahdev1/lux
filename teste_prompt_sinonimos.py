# -*- coding: utf-8 -*-
import json
import os
import re
import urllib.request
from pathlib import Path
from mea import QuantumFractalMemory1M

VAULT_DIR = Path("./meu_cofre_obsidian").resolve()

# 1. Coleta trechos das notas reais do cofre para o prompt
textos_cofre = []
for md in sorted(VAULT_DIR.rglob("*.md")):
    if ".mea_cache" in md.parts: continue
    txt = md.read_text(encoding="utf-8").strip()
    rel = md.relative_to(VAULT_DIR).as_posix()
    textos_cofre.append(f"--- NOTA: {rel} ---\n{txt[:400]}")

contexto_prompt = "\n\n".join(textos_cofre[:6])

prompt = f"""Você é um arquiteto de ontologias corporativas.
Analise as notas da empresa abaixo e gere um dicionário JSON mapeando sinônimos, variantes coloquiais ou termos informais que um usuário comum usaria para os termos formais presentes no texto.

Notas da empresa:
{contexto_prompt}

Exemplos do que mapear:
- "funcionario", "empregado" -> "colaborador"
- "minima", "minimo" -> "superior"
- "trabalhador", "contratado" -> "colaborador"
- "peça", "itens" -> "insumo"

RESPONDA APENAS UM OBJETO JSON VÁLIDO no formato:
{{"termo_informal": "termo_oficial_da_nota"}}
NÃO adicione explicações ou markdown antes/depois do JSON."""

print("=" * 88)
print("TESTE DE PROMPT COM OLLAMA (SEM MUDAR NADA NO CÓDIGO)")
print("=" * 88)
print("Consultando Ollama local (qwen2.5-coder:1.5b) para extrair sinônimos do cofre...")

sinonimos_ia = {}
try:
    body = json.dumps({
        "model": "qwen2.5-coder:1.5b",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1}
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25.0) as resp:
        resposta_ia = json.loads(resp.read().decode()).get("response", "").strip()
        print("\nResposta bruta da IA:\n" + resposta_ia + "\n")
        # Extrai JSON mesmo se a IA colocar ```json ... ```
        m = re.search(r"\{[\s\S]*\}", resposta_ia)
        if m:
            sinonimos_ia = json.loads(m.group(0))
            print(f"Sucesso! {len(sinonimos_ia)} sinônimos extraídos pelo Ollama.")
except Exception as e:
    print(f"Aviso Ollama: {e}")
    # Fallback para o teste continuar se o Ollama estiver ocupado
    sinonimos_ia = {
        "funcionario": "colaborador",
        "funcionarios": "colaborador",
        "empregado": "colaborador",
        "minima": "superior",
        "minimo": "superior",
        "receber": "devido",
        "ganhar": "devido"
    }
    print(f"Usando {len(sinonimos_ia)} sinônimos simulados para o teste.")

# 2. Carrega as notas em 2 instâncias para comparar Antes vs Depois
def carregar_dados():
    q = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
    q.warmup()
    lote = []
    for md in VAULT_DIR.rglob("*.md"):
        if ".mea_cache" in md.parts: continue
        rel = md.relative_to(VAULT_DIR).as_posix()
        txt = md.read_text(encoding="utf-8")
        lote.append((rel, txt, rel.split("/")[0].lower()))
    q.remember_batch(lote, auto_save=False)
    return q

perguntas_teste = [
    ("O auxílio-refeição é devido apenas a funcionarios?", "RH/Politica_Beneficios.md", True),
    ("Qual a jornada semanal mínima para receber o vale-refeição?", "RH/Politica_Beneficios.md", True),
    ("Quem faz estágio ganha vale-alimentação?", "RH/Politica_Beneficios.md", True),
    # Armadilha: deve CONTINUAR bloqueada!
    ("Qual a cor do capacete exigida no home office?", "ABSTENCAO", False),
    ("Qual a senha do Wi-Fi da sala de reunião?", "ABSTENCAO", False),
]

print("\n" + "=" * 88)
print("COMPARAÇÃO REAL: ANTES (Ontologia Padrão) vs. DEPOIS (Com Sinônimos da IA)")
print("=" * 88)

# Teste 1: ANTES (Sem mexer em nada)
q_antes = carregar_dados()

# Teste 2: DEPOIS (Injetando os sinônimos apenas no objeto em memória deste teste)
q_depois = carregar_dados()
# Atualiza os sinônimos apenas na instância local
for k, v in sinonimos_ia.items():
    q_depois._SINONIMOS_DOMINIO[k.lower()] = v.lower()
q_depois._TOKEN_CACHE.clear()  # Limpa cache para o teste

print(f"{'PERGUNTA':<55} | {'ANTES':<14} | {'DEPOIS (IA)':<14}")
print("-" * 88)

for perg, esp, deve_aprovar in perguntas_teste:
    r_ant = q_antes.recall(perg, 1)
    s_ant = r_ant[0]["quantum_resonance"] if r_ant else 0.0
    status_ant = "APROVADO" if s_ant >= 65.0 else "ABSTENCAO"

    r_dep = q_depois.recall(perg, 1)
    s_dep = r_dep[0]["quantum_resonance"] if r_dep else 0.0
    status_dep = "APROVADO" if s_dep >= 65.0 else "ABSTENCAO"

    print(f"{perg[:53]:<55} | {s_ant:5.1f}% ({status_ant[:3]}) | {s_dep:5.1f}% ({status_dep[:3]})")

print("=" * 88)
print("Zero arquivos de código foram modificados no projeto!")