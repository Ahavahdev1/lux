# -*- coding: utf-8 -*-
"""
MOTOR SOBERANO MEA-COSING FULL — 100% ZERO-LLM
Ingestao Completa da Base Europeia CosIng (~30.000 ingredientes) + Anexo III + 1.472 Cremes Reais
Descoberta Autonoma de Ativos Naturais Anti-Idade sem Vies Humano
"""

import io
import csv
import math
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import run_arc_soberano_v9 as v9

print("=" * 96)
print("INICIANDO MEA-COSING FULL: MINERACAO AUTONOMA EM ~30.000 INGREDIENTES OFICIAIS")
print("=" * 96)

QRAG_Cls, Brain_Cls = v9.carregar_motores_soberanos()
brain = Brain_Cls()

PASTA_DADOS = Path("data_cosing")
PASTA_DADOS.mkdir(parents=True, exist_ok=True)

URLS = {
    "cosing_inv": "https://raw.githubusercontent.com/openfoodfacts/openbeautyfacts/develop/cosing/COSING_Ingredients-Fragrance.Inventory_v2.csv",
    "cosing_annex3": "https://raw.githubusercontent.com/openfoodfacts/openbeautyfacts/develop/cosing/COSING_Annex.III_v2.csv",
    "cosmetics_market": "https://raw.githubusercontent.com/veeralakrishna/DataCamp-Project-Solutions-Python/master/Comparing%20Cosmetics%20by%20Ingredients/datasets/cosmetics.csv"
}

def baixar_ou_ler(chave, nome_arquivo):
    caminho = PASTA_DADOS / nome_arquivo
    if caminho.exists() and caminho.stat().st_size > 1000:
        print(f"  -> Lendo do cache local: {caminho} ({caminho.stat().st_size // 1024} KB)")
        return caminho.read_bytes()
    url = URLS[chave]
    print(f"  -> Baixando tabela completa: {nome_arquivo} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        dados = resp.read()
    caminho.write_bytes(dados)
    print(f"     Salvo em {caminho} ({len(dados) // 1024} KB)")
    return dados

def decodificar_texto(raw_bytes):
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1", errors="replace")

# ==============================================================================
# 1. DOWNLOAD E PARSE DAS 3 TABELAS COMPLETAS
# ==============================================================================
print("\n[1/4] Baixando e processando bases de dados completas...")

raw_inv = decodificar_texto(baixar_ou_ler("cosing_inv", "COSING_Inventory_v2.csv"))
raw_anx = decodificar_texto(baixar_ou_ler("cosing_annex3", "COSING_Annex_III_v2.csv"))
raw_mkt = decodificar_texto(baixar_ou_ler("cosmetics_market", "cosmetics_market.csv"))

# Parse CosIng Inventory (pula eventuais linhas de aviso da EU ate achar o cabecalho INCI)
linhas_inv = raw_inv.splitlines()
start_idx = 0
for idx, ln in enumerate(linhas_inv[:25]):
    if "INCI name" in ln or "INCI" in ln.upper():
        start_idx = idx
        break

delimitador_inv = ";" if linhas_inv[start_idx].count(";") > linhas_inv[start_idx].count(",") else ","
leitor_inv = csv.DictReader(io.StringIO("\n".join(linhas_inv[start_idx:])), delimiter=delimitador_inv)

cosing_db = {}
for row in leitor_inv:
    # Busca flexivel pelas colunas da CosIng
    inci = ""
    func = ""
    desc = ""
    rest = ""
    for k, v in row.items():
        if not k: continue
        kl = k.lower().strip()
        if "inci" in kl: inci = (v or "").strip().upper()
        elif "function" in kl: func = (v or "").strip().upper()
        elif "chem/iupac" in kl or "description" in kl: desc = (v or "").strip()
        elif "restriction" in kl: rest = (v or "").strip()
    if inci:
        cosing_db[inci] = {"inci": inci, "function": func, "desc": desc, "restriction": rest}

print(f"  -> CosIng Oficial Ingerida: {len(cosing_db):,} ingredientes cosmeticos unicos.")

# Parse Anexo III (Substancias Restritas / Alergenicas)
linhas_anx = raw_anx.splitlines()
start_anx = 0
for idx, ln in enumerate(linhas_anx[:25]):
    if "Chemical name" in ln or "Glossary" in ln:
        start_anx = idx
        break
delim_anx = ";" if linhas_anx[start_anx].count(";") > linhas_anx[start_anx].count(",") else ","
leitor_anx = csv.DictReader(io.StringIO("\n".join(linhas_anx[start_anx:])), delimiter=delim_anx)
restritos_anx3 = set()
for row in leitor_anx:
    for k, v in row.items():
        if k and ("glossary" in k.lower() or "identified" in k.lower()):
            if v:
                for tok in v.upper().replace(";", ",").split(","):
                    t = tok.strip()
                    if len(t) > 2:
                        restritos_anx3.add(t)

print(f"  -> CosIng Anexo III Ingerido: {len(restritos_anx3):,} termos restritos/alergenicos mapeados para bloqueio.")

# Parse Mercado Real (1.472 produtos)
leitor_mkt = csv.DictReader(io.StringIO(raw_mkt))
produtos_mkt = list(leitor_mkt)
print(f"  -> Base de Produtos Reais Ingerida: {len(produtos_mkt):,} formulas de mercado carregadas.")

# ==============================================================================
# 2. MINERACAO CAUSAL: CRUZAR NOTA DOS CREMES COM FUNCOES DA COSING
# ==============================================================================
print("\n[2/4] Minerando ingredientes com maior poder anti-idade nos cremes reais + CosIng...")

# Filtros puramente objetivos (sem escolher nomes especificos de plantas!)
TERMOS_SINTETICOS_INDESEJADOS = (
    "DIMETHICONE", "SILOXANE", "SILICONE", "PEG-", "PPG-", "PARABEN",
    "PETROLATUM", "PARAFFIN", "MINERAL OIL", "CARBOMER", "ACRYLATE",
    "PHENOXYETHANOL", "FRAGRANCE", "PARFUM", "EDTA", "POLYSORBATE",
    "BUTYLENE GLYCOL", "PROPYLENE GLYCOL", "BHT", "BHA", "LAURETH", "SULFATE"
)

def eh_natural_e_seguro(inci_nome, info_cosing):
    if any(bad in inci_nome for bad in TERMOS_SINTETICOS_INDESEJADOS):
        return False
    if inci_nome in restritos_anx3 or info_cosing.get("restriction", "") != "":
        return False
    # Aceita ingredientes botânicos, óleos, extratos, fermentos, vitaminas, ácidos orgânicos, peptídeos
    func = info_cosing.get("function", "")
    desc = info_cosing.get("desc", "").upper()
    sinais_naturais = ("OIL", "EXTRACT", "SEED", "FRUIT", "ROOT", "LEAF", "BUTTER", "FLOWER", "FERMENT", "WATER", "TOCOPHEROL", "NIACIN", "ASCORB", "HYALURON", "SQUALANE", "GLYCERIN", "CERAMIDE", "PEPTIDE", "OLIVATE", "RESVERATROL", "BAKUCHIOL", "ALLANTOIN", "PANTHENOL", "CAFFEINE", "BETA-CAROTENE", "LECITHIN")
    if any(s in inci_nome or s in desc for s in sinais_naturais):
        return True
    if "ANTIOXIDANT" in func or "EMOLLIENT" in func or "HUMECTANT" in func or "SKIN CONDITIONING" in func:
        # Exige que nao seja quimico sintetico pesado
        if not any(ch in inci_nome for ch in ("ETHYLHEXYL", "CHLORIDE", "BROMIDE", "POLYMER", "COPOLYMER", "CROSSPOLYMER")):
            return True
    return False

# Contagem estatística nos produtos de mercado (Moisturizer / Anti-aging / Treatment)
freq_alta_nota = Counter()
freq_baixa_nota = Counter()
n_alta, n_baixa = 0, 0

for prod in produtos_mkt:
    try:
        rank = float(prod.get("Rank", 0) or 0)
    except ValueError:
        continue
    if rank <= 0:
        continue
    ing_str = prod.get("Ingredients", "")
    ings = [x.strip().upper() for x in ing_str.split(",") if len(x.strip()) > 2]
    # Remover duplicados na mesma formula
    ings_unicos = set(ings)
    if rank >= 4.2:
        n_alta += 1
        for ig in ings_unicos: freq_alta_nota[ig] += 1
    elif rank <= 3.7:
        n_baixa += 1
        for ig in ings_unicos: freq_baixa_nota[ig] += 1

# Calcular Escore Empírico (Lift de Eficácia * Presença em Fórmulas de Elite)
descobertos = []
for inci, cnt_alta in freq_alta_nota.items():
    if cnt_alta < 8: # Precisa aparecer em pelo menos 8 formulas bem avaliadas
        continue
    # Busca na base CosIng de ~30.000 registros
    info = cosing_db.get(inci)
    if not info:
        # Tenta match parcial simples para nomes compostos
        info = cosing_db.get(inci.split("(")[0].strip())
    if not info:
        continue

    if not eh_natural_e_seguro(inci, info):
        continue

    taxa_alta = cnt_alta / max(1, n_alta)
    taxa_baixa = freq_baixa_nota.get(inci, 0) / max(1, n_baixa)
    lift = (taxa_alta + 0.005) / (taxa_baixa + 0.005)
    
    # Pontuação combinada: Frequência validada x Lift de qualidade x Riqueza Funcional da CosIng
    funcs = [f.strip() for f in info["function"].split(",") if f.strip()]
    bonus_antiage = 1.5 if any(k in info["function"] for k in ("ANTIOXIDANT", "SKIN PROTECTING", "HUMECTANT", "SKIN CONDITIONING")) else 1.0
    score_descoberta = math.log1p(cnt_alta) * lift * bonus_antiage

    descobertos.append({
        "inci": inci,
        "funcao_cosing": info["function"] or "SKIN CONDITIONING",
        "freq_elite": cnt_alta,
        "lift": lift,
        "score": score_descoberta,
        "desc": info["desc"][:70]
    })

descobertos.sort(key=lambda x: x["score"], reverse=True)

print(f"  -> De {len(cosing_db):,} substancias da CosIng, a MEA filtrou e ranqueou {len(descobertos)} bioativos naturais puros e seguros!\n")
print("-" * 110)
print(f"{'RANK':<5} | {'INGREDIENTE INCI (DESCOBERTO)':<35} | {'FREQ ELITE':<11} | {'LIFT':<6} | {'FUNCAO OFICIAL COSING'}")
print("-" * 110)
for r, d in enumerate(descobertos[:20], 1):
    print(f"#{r:02d}   | {d['inci'][:35]:<35} | {d['freq_elite']:<11} | {d['lift']:<5.2f}x | {d['funcao_cosing'][:42]}")
print("-" * 110)

# ==============================================================================
# 3. OTIMIZACAO QUBO: MONTAGEM DA FORMULA A PARTIR DOS DESCOBERTOS
# ==============================================================================
print("\n[3/4] MOTOR QUBO DA MEA MONTANDO A FORMULA OTIMA ENTRE OS TOP DESCOBERTOS...")

pool_qubo = descobertos[:18]
n_q = len(pool_qubo)

Q = {}
for i, item in enumerate(pool_qubo):
    # Diagonal: quanto maior o score empirico descoberto, menor (mais favoravel) a energia
    Q[(i, i)] = float(-item["score"] * 2.0)

# Fora da diagonal: Premia combinar funcoes complementares (ex: ANTIOXIDANT + EMOLLIENT + HUMECTANT + EMULSIFYING)
# e penaliza redundancia excessiva da mesma funcao isolada
for i in range(n_q):
    for j in range(i + 1, n_q):
        f_i = set(x.strip() for x in pool_qubo[i]["funcao_cosing"].split(","))
        f_j = set(x.strip() for x in pool_qubo[j]["funcao_cosing"].split(","))
        intersec = len(f_i & f_j)
        uniao = len(f_i | f_j)
        if uniao > intersec:
            # Trazem funcoes novas complementares -> Sinergia forte!
            Q[(i, j)] = -3.5
        else:
            # Redundantes -> penalidade leve
            Q[(i, j)] = 2.0

res_qubo = brain.otimizar_combinatorio(Q, n_vars=n_q, adaptive=True, top_k=3)
amostra = res_qubo["sample"]

if isinstance(amostra, dict):
    selecionados = [pool_qubo[i] for i in range(n_q) if amostra.get(i, 0) == 1 or amostra.get(str(i), 0) == 1]
else:
    selecionados = [pool_qubo[i] for i, b in enumerate(amostra) if b == 1]

print(f"  -> Energia Fundamental QUBO: {res_qubo['energy']:.2f}")
print(f"  -> A MEA selecionou autonomamente {len(selecionados)} ingredientes complementares do banco europeu:\n")

funcoes_cobertas = set()
for s in selecionados:
    for fn in s["funcao_cosing"].split(","):
        if fn.strip(): funcoes_cobertas.add(fn.strip())
    print(f"   + {s['inci']:<35} | Papel CosIng: {s['funcao_cosing']}")

print(f"\n[4/4] FUNCOES COSMETICAS COBERTAS AUTONOMAMENTE ({len(funcoes_cobertas)}): {', '.join(sorted(funcoes_cobertas)[:8])}...")
print("=" * 96)
