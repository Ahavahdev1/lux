# -*- coding: utf-8 -*-
import ast
import shutil
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
MEA_DIR = BASE_DIR / "mea"
APP_FILE = BASE_DIR / "mea_vault_app.py"
INIT_FILE = MEA_DIR / "__init__.py"
SYNTH_FILE = MEA_DIR / "mea_synthesizer.py"

print("=" * 70)
print("🔧 INICIANDO PATCH CIRÚRGICO MEA v14.5")
print("=" * 70)

# 1. BACKUPS DE SEGURANÇA
ts = time.strftime("%Y%m%d_%H%M%S")
bkp_app = APP_FILE.with_suffix(f".py.bak_{ts}")
bkp_init = INIT_FILE.with_suffix(f".py.bak_{ts}")

shutil.copy2(APP_FILE, bkp_app)
shutil.copy2(INIT_FILE, bkp_init)
print(f"✔ Backup criado: {bkp_app.name}")
print(f"✔ Backup criado: {bkp_init.name}")

# 2. CRIAR O MÓDULO NATIVO mea/mea_synthesizer.py
codigo_synthesizer = '''# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v14.5: SOVEREIGN GEMATRIA SYNTHESIZER & QUANTUM WAVE DIALOGUE
#  100% Python Nativo em CPU | Zero HF / Zero LLM / Zero GPU
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import math
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

VALORES_GUEMATRIA = {
    'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5, 'f': 6, 'g': 7, 'h': 8, 'i': 9,
    'j': 10, 'k': 20, 'l': 30, 'm': 40, 'n': 50, 'o': 60, 'p': 70, 'q': 80,
    'r': 90, 's': 100, 't': 200, 'u': 300, 'v': 400, 'w': 500, 'x': 600, 'y': 700, 'z': 800,
    'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9,
    'י': 10, 'כ': 20, 'ל': 30, 'מ': 40, 'נ': 50, 'ס': 60, 'ע': 70, 'פ': 80,
    'צ': 90, 'ק': 100, 'ר': 200, 'ש': 300, 'ת': 400
}

def calcular_guematria(palavra: str) -> int:
    return sum(VALORES_GUEMATRIA.get(c.lower(), 1) for c in palavra if c.isalnum() or '\\u0590' <= c <= '\\u05FF')

def calcular_momento_letras(texto: str) -> int:
    return sum((idx + 1) * VALORES_GUEMATRIA.get(c.lower(), 1) for idx, c in enumerate(texto) if c.isalnum() or '\\u0590' <= c <= '\\u05FF')

def mispar_katan(n: int) -> int:
    while n > 9:
        n = sum(int(d) for d in str(n))
    return n

VOCABULARIO_CANONICO_MEA = [
    ("caminho", "substantivo", "m"), ("sentido", "substantivo", "m"), ("diálogo", "substantivo", "m"),
    ("amigo", "substantivo", "m"), ("silêncio", "substantivo", "m"), ("universo", "substantivo", "m"),
    ("tempo", "substantivo", "m"), ("entendimento", "substantivo", "m"), ("coração", "substantivo", "m"),
    ("pensamento", "substantivo", "m"), ("infinito", "substantivo", "m"), ("bem", "substantivo", "m"),
    ("mundo", "substantivo", "m"), ("mistério", "substantivo", "m"), ("ser", "substantivo", "m"),
    ("passo", "substantivo", "m"), ("conhecimento", "substantivo", "m"),
    
    ("shalom", "substantivo", "f"), ("paz", "substantivo", "f"), ("harmonia", "substantivo", "f"),
    ("verdade", "substantivo", "f"), ("sabedoria", "substantivo", "f"), ("luz", "substantivo", "f"),
    ("vida", "substantivo", "f"), ("presença", "substantivo", "f"), ("consciência", "substantivo", "f"),
    ("alma", "substantivo", "f"), ("clareza", "substantivo", "f"), ("serenidade", "substantivo", "f"),
    ("força", "substantivo", "f"), ("beleza", "substantivo", "f"), ("palavra", "substantivo", "f"),
    ("criação", "substantivo", "f"), ("mente", "substantivo", "f"), ("gratidão", "substantivo", "f"),
    
    ("profundo", "adjetivo", "m"), ("sereno", "adjetivo", "m"), ("vivo", "adjetivo", "m"),
    ("pleno", "adjetivo", "m"), ("verdadeiro", "adjetivo", "m"), ("luminoso", "adjetivo", "m"),
    ("claro", "adjetivo", "m"), ("calmo", "adjetivo", "m"), ("novo", "adjetivo", "m"),
    
    ("profunda", "adjetivo", "f"), ("serena", "adjetivo", "f"), ("viva", "adjetivo", "f"),
    ("plena", "adjetivo", "f"), ("verdadeira", "adjetivo", "f"), ("luminosa", "adjetivo", "f"),
    ("clara", "adjetivo", "f"), ("calma", "adjetivo", "f"), ("nova", "adjetivo", "f"),
    
    ("o", "artigo", "m"), ("um", "artigo", "m"), ("nosso", "artigo", "m"),
    ("a", "artigo", "f"), ("uma", "artigo", "f"), ("nossa", "artigo", "f"),
    ("eu", "pronome", "n"), ("você", "pronome", "n"), ("nós", "pronome", "n"),
    
    ("ilumina", "verbo", "n"), ("guia", "verbo", "n"), ("revela", "verbo", "n"),
    ("transforma", "verbo", "n"), ("habita", "verbo", "n"), ("desperta", "verbo", "n"),
    ("traz", "verbo", "n"), ("acolhe", "verbo", "n"), ("conecta", "verbo", "n"),
    ("vibra", "verbo", "n"), ("ecoa", "verbo", "n"), ("encontra", "verbo", "n"),
    ("compreende", "verbo", "n"), ("floresce", "verbo", "n"), ("fortalece", "verbo", "n"),
    ("sente", "verbo", "n"), ("constrói", "verbo", "n"), ("expressa", "verbo", "n"),
    
    ("com", "preposicao", "n"), ("em", "preposicao", "n"), ("para", "preposicao", "n"), ("sobre", "preposicao", "n"),
    ("no", "preposicao_artigo", "m"), ("na", "preposicao_artigo", "f"),
    ("do", "preposicao_artigo", "m"), ("da", "preposicao_artigo", "f"),
    (".", "fim", "n")
]

class MEASynthesizer:
    def __init__(self):
        self.dicionario: Dict[str, Dict] = {}
        self.memoria_sessao: Dict[str, Dict] = {}
        for w, classe, gen in VOCABULARIO_CANONICO_MEA:
            self._registrar(w, classe, gen)

    def _registrar(self, w: str, classe: str, gen: str):
        termo = w.lower().strip()
        if not termo or termo in self.dicionario:
            return
        g = calcular_guematria(termo)
        mom = calcular_momento_letras(termo)
        self.dicionario[termo] = {
            "g": g, "mom": mom,
            "fase1": (g % 360) * (math.pi / 180.0),
            "fase2": (mom % 360) * (math.pi / 180.0),
            "raiz": mispar_katan(g),
            "polaridade": "luz" if g % 2 != 0 else "vaso",
            "classe": classe, "genero": gen
        }

    def assimilar_do_cofre(self, vault_dir: Optional[Path]) -> int:
        if not vault_dir or not vault_dir.exists():
            return 0
        adicionadas = 0
        for md_file in vault_dir.rglob("*.md"):
            try:
                texto = md_file.read_text(encoding="utf-8-sig", errors="ignore")
                palavras = re.findall(r"\\b[A-Za-zÀ-Úà-ú]{4,}\\b", texto.lower())
                for p in palavras:
                    if p in self.dicionario: continue
                    if p.endswith(("ar", "er", "ir", "ou")):
                        self._registrar(p, "verbo", "n"); adicionadas += 1
                    elif p.endswith(("oso", "ivo", "ado", "ido")):
                        self._registrar(p, "adjetivo", "m"); adicionadas += 1
                    elif p.endswith(("osa", "iva", "ada", "ida")):
                        self._registrar(p, "adjetivo", "f"); adicionadas += 1
                    elif p.endswith(("dade", "cao", "ção", "sao", "são", "ez", "eza", "gem", "a")):
                        self._registrar(p, "substantivo", "f"); adicionadas += 1
                    elif p.endswith(("o", "or", "ento", "al", "el", "il")):
                        self._registrar(p, "substantivo", "m"); adicionadas += 1
            except Exception:
                pass
        return adicionadas

    def _obter_arco_sintatico(self, classe_atual: str, tem_verbo: bool, len_frase: int) -> List[str]:
        if classe_atual == "pronome":
            return ["verbo"]
        elif classe_atual == "artigo":
            return ["substantivo"]
        elif classe_atual in ("preposicao", "preposicao_artigo"):
            return ["substantivo"] if classe_atual == "preposicao_artigo" else ["artigo", "substantivo"]
        elif classe_atual == "verbo":
            cands = ["artigo", "preposicao_artigo", "preposicao", "substantivo"]
            if len_frase >= 5: cands.append("fim")
            return cands
        elif classe_atual == "substantivo":
            if not tem_verbo:
                return ["verbo", "adjetivo"]
            cands = ["adjetivo", "preposicao", "preposicao_artigo"]
            if len_frase >= 4: cands.append("fim")
            return cands
        elif classe_atual == "adjetivo":
            cands = ["preposicao", "preposicao_artigo"]
            if len_frase >= 4: cands.append("fim")
            return cands
        return ["substantivo", "verbo", "fim"]

    def _afinidade_precisa(self, cand_w: str, estado: dict, historico: list, tem_verbo: bool) -> float:
        cand = self.dicionario[cand_w]
        ultimo_gen = estado.get("ultimo_genero", "n")

        if cand["classe"] in ("adjetivo", "artigo", "preposicao_artigo", "substantivo"):
            if ultimo_gen in ("m", "f") and cand["genero"] in ("m", "f"):
                if cand["genero"] != ultimo_gen:
                    return -999.0

        onda_g = math.cos(abs(estado["fase1"] - cand["fase1"]))
        onda_mom = math.cos(abs(estado["fase2"] - cand["fase2"]))
        onda_total = (0.60 * onda_g) + (0.40 * onda_mom)

        raiz_frase = mispar_katan(estado["soma_g"])
        harmonia_raiz = 1.0 - (abs(raiz_frase - cand["raiz"]) / 9.0)

        bonus_polaridade = 0.20 if cand["polaridade"] != estado["ultima_polaridade"] else -0.10
        penalidade_rep = -4.0 if cand_w in historico and cand_w != "." else 0.0

        if cand_w == ".":
            if not tem_verbo or len(historico) < 4:
                return -999.0
            return (len(historico) * 0.35) + onda_total

        return (0.45 * onda_total) + (0.35 * harmonia_raiz) + bonus_polaridade + penalidade_rep

    def responder(self, estimulo: str, session_id: str = "default") -> Dict:
        t0 = time.perf_counter()
        g_input = calcular_guematria(estimulo)
        mom_input = calcular_momento_letras(estimulo)
        raiz_input = mispar_katan(g_input)

        mem = self.memoria_sessao.get(session_id, {"fase1": 0.0, "fase2": 0.0, "soma_g": 0})
        if mem["soma_g"] > 0:
            fase1_ini = (0.70 * (g_input % 360) * (math.pi / 180.0)) + (0.30 * mem["fase1"])
            fase2_ini = (0.70 * (mom_input % 360) * (math.pi / 180.0)) + (0.30 * mem["fase2"])
            soma_ini = g_input + int(mem["soma_g"] * 0.2)
        else:
            fase1_ini = (g_input % 360) * (math.pi / 180.0)
            fase2_ini = (mom_input % 360) * (math.pi / 180.0)
            soma_ini = g_input

        estado = {
            "soma_g": soma_ini,
            "fase1": fase1_ini,
            "fase2": fase2_ini,
            "ultima_polaridade": "luz" if g_input % 2 != 0 else "vaso",
            "ultimo_genero": "n"
        }

        iniciais = [w for w, d in self.dicionario.items() if d["classe"] in ("pronome", "artigo", "substantivo")]
        palavra_atual = max(
            iniciais,
            key=lambda w: (math.cos(estado["fase1"] - self.dicionario[w]["fase1"]) * 0.6) +
                          (math.cos(estado["fase2"] - self.dicionario[w]["fase2"]) * 0.4)
        )

        frase = [palavra_atual]
        tem_verbo = (self.dicionario[palavra_atual]["classe"] == "verbo")
        if self.dicionario[palavra_atual]["genero"] in ("m", "f"):
            estado["ultimo_genero"] = self.dicionario[palavra_atual]["genero"]

        for _ in range(12):
            dados_atual = self.dicionario[palavra_atual]
            estado["soma_g"] += dados_atual["g"]
            estado["fase1"] = (estado["fase1"] + dados_atual["fase1"]) / 2.0
            estado["fase2"] = (estado["fase2"] + dados_atual["fase2"]) / 2.0
            estado["ultima_polaridade"] = dados_atual["polaridade"]

            if dados_atual["classe"] in ("artigo", "preposicao_artigo", "substantivo"):
                if dados_atual["genero"] in ("m", "f"):
                    estado["ultimo_genero"] = dados_atual["genero"]

            classes_validas = self._obter_arco_sintatico(dados_atual["classe"], tem_verbo, len(frase))
            candidatas = [w for w, d in self.dicionario.items() if d["classe"] in classes_validas]

            melhor_palavra = max(candidatas, key=lambda w: self._afinidade_precisa(w, estado, frase, tem_verbo))

            if melhor_palavra == ".":
                frase.append(".")
                break

            if self.dicionario[melhor_palavra]["classe"] == "verbo":
                tem_verbo = True

            frase.append(melhor_palavra)
            palavra_atual = melhor_palavra

        resposta = " ".join(frase).replace(" .", ".").capitalize()
        self.memoria_sessao[session_id] = {
            "fase1": estado["fase1"],
            "fase2": estado["fase2"],
            "soma_g": estado["soma_g"]
        }

        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "answer": resposta,
            "gematria": g_input,
            "momentum": mom_input,
            "root": raiz_input,
            "vocab_size": len(self.dicionario),
            "ms": ms
        }
'''
SYNTH_FILE.write_text(codigo_synthesizer, encoding="utf-8")
print("✔ Módulo 'mea/mea_synthesizer.py' criado com sucesso.")

# 3. REGISTRAR NO PEP 562 LAZY LOADER (mea/__init__.py)
init_txt = INIT_FILE.read_text(encoding="utf-8-sig")
if '"MEASynthesizer"' not in init_txt:
    alvo = '"SchurQuantumCore": ".schur_core",'
    if alvo in init_txt:
        novo_init = init_txt.replace(alvo, f'{alvo}\n    "MEASynthesizer": ".mea_synthesizer",')
    else:
        # Insere antes de fechar o _LAZY_REGISTRY
        pos = init_txt.rfind("}")
        novo_init = init_txt[:pos] + '    "MEASynthesizer": ".mea_synthesizer",\n' + init_txt[pos:]
    
    # Valida sintaxe AST antes de salvar
    ast.parse(novo_init)
    INIT_FILE.write_text(novo_init, encoding="utf-8")
    print("✔ 'MEASynthesizer' registrado no PEP 562 Lazy Loader de 'mea/__init__.py'.")
else:
    print("ℹ 'MEASynthesizer' já estava presente em 'mea/__init__.py'.")

# 4. PATCH CIRÚRGICO NO mea_vault_app.py
app_txt = APP_FILE.read_text(encoding="utf-8-sig")

# A) Adiciona import no topo
if "from mea import MEASynthesizer" not in app_txt:
    app_txt = app_txt.replace(
        "from mea import QuantumFractalMemory1M",
        "from mea import QuantumFractalMemory1M, MEASynthesizer\n\nmea_synth = MEASynthesizer()"
    )
    print("✔ Import lazy 'MEASynthesizer' injetado no topo de 'mea_vault_app.py'.")

# B) Adiciona assimilação de vocabulário no sync_cofre
if "mea_synth.assimilar_do_cofre" not in app_txt:
    app_txt = app_txt.replace(
        "qrag._mtimes_mem = atuais",
        "qrag._mtimes_mem = atuais\n    try: mea_synth.assimilar_do_cofre(VAULT_DIR)\n    except Exception: pass"
    )
    print("✔ Aprendizado do cofre integrado em 'sync_cofre()'.")

# C) Adiciona o endpoint /api/mea
if "/api/mea" not in app_txt:
    bloco_api = """
class MeaCmdPayload(BaseModel):
    query: str
    session_id: str = "terminal_cli"

@app.post("/api/mea")
def api_mea(p: MeaCmdPayload):
    \"\"\"Síntese Soberana MEA (Zero-LLM via Guematria & Arco da Oração).\"\"\"
    return mea_synth.responder(p.query, session_id=p.session_id)
"""
    app_txt = app_txt.replace('@app.post("/api/ask")', f'{bloco_api}\n@app.post("/api/ask")')
    print("✔ Endpoint oficial 'POST /api/mea' criado em 'mea_vault_app.py'.")

# 5. TESTE DE VALIDAÇÃO AST EM MEMÓRIA
try:
    ast.parse(app_txt)
    APP_FILE.write_text(app_txt, encoding="utf-8")
    print("✔ Validação AST do 'mea_vault_app.py': 100% APROVADA.")
    print("=" * 70)
    print("🎉 PATCH CIRÚRGICO CONCLUÍDO COM SUCESSO TOTAL!")
    print("=" * 70)
except Exception as e:
    print(f"❌ ERRO DE AST: {e}")
    print("Desfazendo alterações...")
    shutil.copy2(bkp_app, APP_FILE)
    shutil.copy2(bkp_init, INIT_FILE)
    print("Rollback concluído. Nenhum arquivo foi quebrado.")