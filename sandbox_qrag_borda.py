# -*- coding: utf-8 -*-
import math
import ast
import operator as _op
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Set

sys.path.insert(0, str(Path(__file__).parent.resolve()))

from mea.qrag_1m import QuantumFractalMemory1M
from mea.mea_synthesizer import (
    VOCABULARIO_CANONICO_MEA,
    _FALSOS_VERBOS_AR,
    _STOPWORDS_BLOQUEADAS,
    _TERMOS_LOGICA_TI,
    calcular_guematria,
    calcular_momento_letras,
    mispar_katan,
)


_EXTRA_STOP_CHAT = {"oi", "ola", "olá", "tudo", "bom", "boa", "sou", "vc", "voce", "você", "pode", "comigo", "faz", "contra", "meu", "minha", "seu", "sua", "que", "por", "nao", "não", "criador", "voçe", "voce", "você", "escrevo", "tem", "tenho", "gosto", "gosta", "acha", "acho", "ensinar", "quando", "como", "quem", "qual"}

class HybridEdgeAI:
    """
    IA de Borda Híbrida (Zero-LLM):
    - Memória Episódica & Factual: QuantumFractalMemory1M (qrag_1m.py)
    - Síntese Linguística & Aprendizado Hebbiano: Córtex Guemátrico + Homeostase
    """

    def __init__(self):
        # 1. Hipocampo: Motor Q-RAG 1M real em RAM
        self.qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
        self.qrag.warmup()

        # 2. Córtex: Dicionário & Matriz Sináptica Hebbiana
        self.dicionario: Dict[str, Dict] = {}
        self.sinapses: Dict[str, Dict[str, float]] = {}
        self.energia_vocab: Dict[str, float] = {}
        self.ultima_frase: List[str] = []
        self.ultimo_input_tokens: List[str] = []
        self.mem_count = 0
        self._canon_set = {w.lower() for w, _, _ in VOCABULARIO_CANONICO_MEA}

        for w, classe, gen in VOCABULARIO_CANONICO_MEA:
            self._registrar(w, classe, gen); self._registrar("cria", "verbo", "n")

    def _registrar(self, w: str, classe: str, gen: str) -> bool:
        termo = w.lower().strip()
        if not termo or termo in self.dicionario:
            return False
        g = calcular_guematria(termo)
        mom = calcular_momento_letras(termo)
        self.dicionario[termo] = {
            "g": g,
            "mom": mom,
            "fase1": (g % 360) * (math.pi / 180.0),
            "fase2": (mom % 360) * (math.pi / 180.0),
            "raiz": mispar_katan(g),
            "polaridade": "luz" if g % 2 != 0 else "vaso",
            "classe": classe,
            "genero": gen,
        }
        return True

    def _classificar_morfologia(self, p: str):
        gen = "p" if p.endswith("s") else ("f" if p.endswith("a") else "m")
        if p in _TERMOS_LOGICA_TI or p.endswith(("er", "ing", "tion", "ment")):
            return "logica", gen
        if p in _FALSOS_VERBOS_AR:
            return "substantivo", gen
        if p.endswith(("ar", "ir")) and not re.search(r"[wyk]", p):
            return "infinitivo", "n"
        if p.endswith(("eia", "iza", "ecta", "eja", "ora", "ula", "ica", "ava", "era")):
            return "verbo", "n"
        if p.endswith(("oso", "ivo")):
            return "adjetivo", "m"
        if p.endswith(("osa", "iva")):
            return "adjetivo", "f"
        if p.endswith(("dade", "cao", "ção", "sao", "são", "ez", "eza", "gem")):
            return "substantivo", "f"
        return "substantivo", gen

    def _espelhar_perspectiva(self, texto: str) -> str:
        t = " " + texto.lower() + " "
        # Transforma referencia ao falante ("eu") em "bruno" (usuario) e referencia ao ouvinte ("voce") em "mea"
        t = re.sub(r"\b(você|voce|voçe|vc|tu)\b", "mea", t)
        t = re.sub(r"\b(seu|sua)\b", "da mea", t)
        t = re.sub(r"\b(eu)\b", "bruno", t)
        t = re.sub(r"\b(meu|minha|mim|comigo)\b", "de bruno", t)
        # Normaliza conjugacoes irregulares de 'ser/estar'
        t = re.sub(r"\b(sou|es|é|eh)\b", "eh", t)
        return t.strip()

    def ensinar(self, fato_ou_frase: str, categoria: str = "episodico") -> Dict:
        fato_espelhado = self._espelhar_perspectiva(fato_ou_frase)
        """Grava no Q-RAG 1M (memória exata) E treina as sinapses Hebbianas do córtex."""
        self.mem_count += 1
        key = f"memoria_borda_{self.mem_count:04d}"
        self.qrag.remember(key, fato_espelhado, category=categoria, auto_save=False)

        palavras = re.findall(r"\b[A-Za-zÀ-Úà-ú]{3,}\b", fato_espelhado.lower())
        tokens = [p for p in palavras if p not in _STOPWORDS_BLOQUEADAS]
        novas_w, novas_s = 0, 0

        for p in tokens:
            if p not in self.dicionario:
                cls, gen = self._classificar_morfologia(p)
                if self._registrar(p, cls, gen):
                    novas_w += 1
            self.energia_vocab[p] = min(1.5, self.energia_vocab.get(p, 0.0) + 0.1)

        # Janela Hebbiana de 2 passos
        for i in range(len(tokens)):
            a = tokens[i]
            for j in (i + 1, i + 2):
                if j >= len(tokens):
                    continue
                b = tokens[j]
                if a == b:
                    continue
                ganho = 0.40 if j == i + 1 else 0.20
                self.sinapses.setdefault(a, {})
                self.sinapses.setdefault(b, {})
                antes = self.sinapses[a].get(b, 0.0)
                self.sinapses[a][b] = min(3.5, round(antes + ganho, 3))
                self.sinapses[b][a] = min(3.5, round(self.sinapses[b].get(a, 0.0) + ganho * 0.5, 3))
                if antes == 0.0:
                    novas_s += 1

        return {"novas_palavras": novas_w, "novas_sinapses": novas_s}

    def reforcar(self, delta: float):
        if not self.ultima_frase:
            return
        for i in range(len(self.ultima_frase) - 1):
            a, b = self.ultima_frase[i], self.ultima_frase[i + 1]
            self.sinapses.setdefault(a, {})
            self.sinapses[a][b] = round(max(-2.0, min(4.0, self.sinapses[a].get(b, 0.0) + delta)), 3)
        for t in self.ultimo_input_tokens:
            for r in self.ultima_frase[:3]:
                if t != r:
                    self.sinapses.setdefault(t, {})
                    self.sinapses[t][r] = round(max(-2.0, min(4.0, self.sinapses[t].get(r, 0.0) + delta * 0.7)), 3)

    def _arco_sintatico(self, classe: str, palavra: str, tem_verbo: bool, n: int) -> List[str]:
        if classe == "pronome": return ["verbo"]
        if classe == "artigo": return ["substantivo", "logica"]
        if classe == "preposicao":
            return ["artigo", "infinitivo", "substantivo", "logica"] if (palavra == "para" and tem_verbo) else ["artigo", "substantivo", "logica"]
        if classe == "infinitivo": return ["artigo", "preposicao_artigo", "substantivo", "logica"]
        if classe == "preposicao_artigo": return ["substantivo", "logica"]
        if classe == "verbo":
            c = ["artigo", "preposicao_artigo", "preposicao", "substantivo", "logica"]
            if n >= 5: c.append("fim")
            return c
        if classe in ("substantivo", "logica"):
            if not tem_verbo: return ["verbo", "adjetivo"]
            c = ["adjetivo", "preposicao", "preposicao_artigo"]
            if n >= 4: c.append("fim")
            return c
        if classe == "adjetivo":
            if not tem_verbo: return ["verbo"]
            c = ["preposicao", "preposicao_artigo"]
            if n >= 4: c.append("fim")
            return c
        return ["substantivo", "verbo", "fim"]

    def _score_candidato(self, cand_w: str, atual_w: str, estado: dict, hist: list, tem_verbo: bool, ctx_tokens: Set[str], ancoras_qrag: Set[str]) -> float:
        cand = self.dicionario[cand_w]
        u_gen = estado.get("ultimo_genero", "n")
        if cand["classe"] in ("adjetivo", "artigo", "preposicao_artigo", "substantivo", "logica"):
            if u_gen in ("m", "f", "p") and cand["genero"] in ("m", "f", "p") and cand["genero"] != u_gen:
                return -999.0

        if cand_w == ".":
            return -999.0 if (not tem_verbo or len(hist) < 4) else (len(hist) * 0.35)

        onda = 0.6 * math.cos(abs(estado["fase1"] - cand["fase1"])) + 0.4 * math.cos(abs(estado["fase2"] - cand["fase2"]))
        harm = 1.0 - (abs(mispar_katan(estado["soma_g"]) - cand["raiz"]) / 9.0)
        pol = 0.2 if cand["polaridade"] != estado["ultima_polaridade"] else -0.1

        # Sinapses + Foco no que o Q-RAG 1M recuperou para ESSA pergunta especifica!
        peso_sin = self.sinapses.get(atual_w, {}).get(cand_w, 0.0)
        peso_ctx = max((self.sinapses.get(t, {}).get(cand_w, 0.0) for t in ctx_tokens), default=0.0)
        boost_qrag = 1.65 if cand_w in ancoras_qrag else 0.0
        foco_tema = 0.90 if cand_w in ctx_tokens else 0.0

        # Homeostase: atenua sinapse fora do tema atual (zero atrator único dominante)
        peso_sin_local = peso_sin * (1.0 if (peso_ctx > 0 or cand_w in ancoras_qrag or cand_w in ctx_tokens) else 0.15)
        rep = -4.0 if cand_w in hist else 0.0

        return (0.25 * onda) + (0.20 * harm) + pol + (0.60 * peso_sin_local) + (1.20 * peso_ctx) + boost_qrag + foco_tema + rep

    def _avaliar_matematica(self, texto: str):
        t = texto.lower().strip()
        # Converte linguagem natural comum para expressoes matematicas
        t = t.replace(",", ".")
        t = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*de\s*(\d+(?:\.\d+)?)", r"((\1/100)*\2)", t)
        t = re.sub(r"\braiz\s+(?:quadrada\s+)?(?:de\s+)?(\d+(?:\.\d+)?)", r"sqrt(\1)", t)
        t = re.sub(r"\b(\d+(?:\.\d+)?)\s+vezes\s+(\d+(?:\.\d+)?)", r"(\1*\2)", t)
        t = re.sub(r"\b(\d+(?:\.\d+)?)\s+dividido\s+por\s+(\d+(?:\.\d+)?)", r"(\1/\2)", t)
        t = re.sub(r"\b(\d+(?:\.\d+)?)\s+mais\s+(\d+(?:\.\d+)?)", r"(\1+\2)", t)
        t = re.sub(r"\b(\d+(?:\.\d+)?)\s+menos\s+(\d+(?:\.\d+)?)", r"(\1-\2)", t)
        t = re.sub(r"\b(\d+(?:\.\d+)?)\s+elevado\s+a\s+(\d+(?:\.\d+)?)", r"(\1**\2)", t)

        # Extrai possivel expressao matematica limpa
        m = re.search(r"([0-9\.\+\-\*\/\%\(\)\s]{3,}|(?:sqrt|log|sin|cos|tan|factorial|abs|round)\s*\([^\)]+\)(?:\s*[\+\-\*\/]\s*[0-9\.\(\)]+)*)", t)
        if not m:
            return None
        expr = m.group(1).strip()
        if not re.search(r"[\+\-\*\/\%]|sqrt|log|sin|cos|tan|factorial", expr):
            return None

        ops = {ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv,
               ast.Pow: _op.pow, ast.Mod: _op.mod, ast.FloorDiv: _op.floordiv, ast.USub: _op.neg, ast.UAdd: _op.pos}
        funcs = {"sqrt": math.sqrt, "log": math.log, "sin": math.sin, "cos": math.cos,
                 "tan": math.tan, "factorial": math.factorial, "abs": abs, "round": round}
        consts = {"pi": math.pi, "e": math.e}

        def _eval_node(node):
            if isinstance(node, ast.Expression): return _eval_node(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return node.value
            if isinstance(node, ast.Name) and node.id in consts: return consts[node.id]
            if isinstance(node, ast.UnaryOp) and type(node.op) in ops: return ops[type(node.op)](_eval_node(node.operand))
            if isinstance(node, ast.BinOp) and type(node.op) in ops: return ops[type(node.op)](_eval_node(node.left), _eval_node(node.right))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in funcs:
                args = [_eval_node(a) for a in node.args]
                return funcs[node.func.id](*args)
            raise ValueError("Expressao nao permitida")

        try:
            tree = ast.parse(expr, mode="eval")
            val = _eval_node(tree)
            if isinstance(val, float) and val.is_integer():
                val = int(val)
            elif isinstance(val, float):
                val = round(val, 6)
            return expr, val
        except Exception:
            return None

    def responder(self, pergunta: str) -> Dict:
        t0_m = time.perf_counter()
        calc = self._avaliar_matematica(pergunta)
        if calc is not None:
            expr, val = calc
            ms = round((time.perf_counter() - t0_m) * 1000, 3)
            return {
                "sintese": f"Cálculo exato [{expr}] = {val}",
                "evidencia_qrag": f"Córtex Matemático AST Determinístico (Raiz Guemátrica: {mispar_katan(abs(int(val)))})",
                "score_qrag": 100.0,
                "ms": ms,
            }
        t0 = time.perf_counter()

        # 1. Consulta o Q-RAG 1M primeiro para puxar a memória factual exata!
        pergunta_esp = self._espelhar_perspectiva(pergunta)
        hits_qrag = self.qrag.recall(pergunta_esp, top_k=2)
        score_qrag = hits_qrag[0]["quantum_resonance"] if hits_qrag else 0.0
        evidencia_qrag = hits_qrag[0]["content"] if (hits_qrag and score_qrag >= 40.0) else ""

        palavras_ev = set(re.findall(r"\b[a-zà-ú]{3,}\b", evidencia_qrag.lower()))
        ancoras_qrag = {p for p in palavras_ev if p in self.dicionario and p not in _STOPWORDS_BLOQUEADAS}

        palavras_q = re.findall(r"\b[A-Za-zÀ-Úà-ú]{3,}\b", pergunta_esp.lower())
        ctx_tokens = {p for p in palavras_q if p not in _STOPWORDS_BLOQUEADAS and p not in _EXTRA_STOP_CHAT}
        self.ultimo_input_tokens = list(ctx_tokens)

        g_in = calcular_guematria(pergunta)
        m_in = calcular_momento_letras(pergunta)
        estado = {
            "soma_g": g_in,
            "fase1": (g_in % 360) * (math.pi / 180.0),
            "fase2": (m_in % 360) * (math.pi / 180.0),
            "ultima_polaridade": "luz" if g_in % 2 != 0 else "vaso",
            "ultimo_genero": "n",
        }

        iniciais = [w for w, d in self.dicionario.items() if d["classe"] in ("pronome", "artigo", "substantivo", "logica") and d["genero"] != "p"]
        palavra_atual = max(
            iniciais,
            key=lambda w: (math.cos(estado["fase1"] - self.dicionario[w]["fase1"]) * 0.4)
            + (1.4 if w in ancoras_qrag else 0.0)
            + (1.2 if w in ctx_tokens else 0.0)
            + (1.2 * sum((self.sinapses.get(t, {}).get(w, 0.0) for t in ctx_tokens))),
        )

        frase = [palavra_atual]
        tem_verbo = (self.dicionario[palavra_atual]["classe"] == "verbo")
        if self.dicionario[palavra_atual]["genero"] in ("m", "f", "p"):
            estado["ultimo_genero"] = self.dicionario[palavra_atual]["genero"]

        for _ in range(12):
            d_at = self.dicionario[palavra_atual]
            estado["soma_g"] += d_at["g"]
            estado["fase1"] = (estado["fase1"] + d_at["fase1"]) / 2.0
            estado["fase2"] = (estado["fase2"] + d_at["fase2"]) / 2.0
            estado["ultima_polaridade"] = d_at["polaridade"]

            if d_at["classe"] in ("verbo", "preposicao", "infinitivo"):
                estado["ultimo_genero"] = "n"
            elif d_at["genero"] in ("m", "f", "p"):
                estado["ultimo_genero"] = d_at["genero"]

            validas = self._arco_sintatico(d_at["classe"], palavra_atual, tem_verbo, len(frase))
            _pool_foco = self._canon_set | ancoras_qrag | ctx_tokens | set(self.sinapses.get(palavra_atual, {}).keys())
            cands = [w for w in _pool_foco if w in self.dicionario and self.dicionario[w]["classe"] in validas]
            if not cands:
                break

            prox = max(cands, key=lambda w: self._score_candidato(w, palavra_atual, estado, frase, tem_verbo, ctx_tokens, ancoras_qrag))
            if prox == ".":
                frase.append(".")
                break
            if self.dicionario[prox]["classe"] == "verbo":
                tem_verbo = True
            frase.append(prox)
            palavra_atual = prox

        if frase[-1] != ".":
            frase.append(".")

        self.ultima_frase = [x for x in frase if x != "."]
        sintese = " ".join(frase).replace(" .", ".").capitalize()
        ms = round((time.perf_counter() - t0) * 1000, 2)

        return {
            "sintese": sintese,
            "evidencia_qrag": evidencia_qrag,
            "score_qrag": score_qrag,
            "ms": ms,
        }


# ==============================================================================
# BATERIA DE VALIDAÇÃO CIENTÍFICA: ANTES vs DEPOIS (Q-RAG 1M + IA DE BORDA)
# ==============================================================================
def rodar_avaliacao(ia: HybridEdgeAI, testes, titulo: str):
    print(f"\n{'=' * 85}")
    print(f"🧪 {titulo}")
    print(f"   Docs no Q-RAG 1M: {ia.qrag._n_docs} | Vocabulário: {len(ia.dicionario)} | Sinapses: {sum(len(v) for v in ia.sinapses.values())}")
    print("-" * 85)

    alinhamentos, latencias = [], []
    for q, esperados in testes:
        out = ia.responder(q)
        palavras_resp = set(out["sintese"].lower().replace(".", "").split())
        hits = palavras_resp & esperados
        taxa = min(100.0, (len(hits) / max(1, min(3, len(esperados)))) * 100)
        alinhamentos.append(taxa)
        latencias.append(out["ms"])

        print(f"  Pergunta : {q}")
        print(f"  Síntese  : {out['sintese']}  [{out['ms']}ms | Alinhamento: {taxa:.1f}% | Hits: {sorted(hits)}]")
        if out["evidencia_qrag"]:
            print(f"  Q-RAG 1M : ({out['score_qrag']}%) \"{out['evidencia_qrag']}\"")

    return sum(alinhamentos) / len(alinhamentos), sum(latencias) / len(latencias)



import json as _json

def _edge_salvar(self, caminho="sandbox_qrag_mem.json"):
    payload = {
        "custom_vocab": {k: {"classe": v["classe"], "genero": v["genero"]} for k, v in self.dicionario.items()},
        "sinapses": self.sinapses,
        "energia_vocab": self.energia_vocab,
        "memorias_qrag": list(zip(self.qrag._keys, self.qrag._contents, self.qrag._cats)),
    }
    Path(caminho).write_text(_json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

def _edge_carregar(self, caminho="sandbox_qrag_mem.json"):
    p = Path(caminho)
    if not p.exists():
        return False
    data = _json.loads(p.read_text(encoding="utf-8"))
    for k, v in data.get("custom_vocab", {}).items():
        self._registrar(k, v["classe"], v["genero"])
    self.sinapses = data.get("sinapses", {})
    self.energia_vocab = data.get("energia_vocab", {})
    mems = data.get("memorias_qrag", [])
    if mems:
        self.qrag.remember_batch(mems, auto_save=False)
        self.mem_count = len(mems)
    return True

HybridEdgeAI.salvar = _edge_salvar
HybridEdgeAI.carregar = _edge_carregar

def modo_chat_interativo():
    ia = HybridEdgeAI()
    carregou = ia.carregar()
    tot_s = sum(len(v) for v in ia.sinapses.values())
    print("=" * 85)
    print("🧠 MEA EDGE AI (Q-RAG 1M + CÓRTEX HEBBIANO) — CONVERSA & TREINO EM BORDA")
    print(f"   Status: {'Memória carregada!' if carregou else 'Cérebro virgem'} | Docs Q-RAG: {ia.qrag._n_docs} | Vocab: {len(ia.dicionario)} | Sinapses: {tot_s}")
    print("-" * 85)
    print("Comandos:")
    print("  • Digite normalmente para conversar (ela aprende com o que você fala!)")
    print("  • ensinar: <frase ou fato>  -> Grava no Q-RAG 1M e cria sinapses")
    print("  • +  /  -                   -> Reforço positivo ou negativo na última resposta")
    print("  • status | bench | reset | sair")
    print("=" * 85)

    while True:
        try:
            q = input("\nVocê > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            continue
        low = q.lower()
        if low == "sair":
            ia.salvar()
            print("💾 Cérebro salvo em sandbox_qrag_mem.json. Até logo!")
            break
        elif low == "reset":
            if Path("sandbox_qrag_mem.json").exists():
                Path("sandbox_qrag_mem.json").unlink()
            ia = HybridEdgeAI()
            print("🔄 Cérebro resetado.")
            continue
        elif low == "status":
            print(f"📊 Q-RAG Docs: {ia.qrag._n_docs} | Vocab: {len(ia.dicionario)} | Sinapses: {sum(len(v) for v in ia.sinapses.values())}")
            continue
        elif low == "bench":
            testes = [
                ("Como a arquitetura quântica protege o servidor?", {"arquitetura", "protege", "servidor", "sistema", "clareza", "valida"}),
                ("O que o Bruno constrói no projeto MEA?", {"bruno", "constrói", "projeto", "mea", "arquitetura", "código", "seguro"}),
                ("Por que o firewall bloqueia alucinações?", {"firewall", "bloqueia", "audita", "verdade", "alucinações", "código", "força"}),
            ]
            rodar_avaliacao(ia, testes, "BENCHMARK AO VIVO NO ESTADO ATUAL DO CÉREBRO")
            continue
        elif low == "+":
            ia.reforcar(+0.85)
            ia.salvar()
            print("✨ Sinapses reforçadas (+) e salvas!")
            continue
        elif low == "-":
            ia.reforcar(-2.20)
            ia.salvar()
            print("⚠️ Caminho penalizado (-) e salvo!")
            continue
        elif low.startswith("ensinar:"):
            txt = q.split(":", 1)[1].strip()
            info = ia.ensinar(txt)
            ia.salvar()
            print(f"📚 Memorizado no Q-RAG 1M & Córtex! (+{info['novas_palavras']} palavras, +{info['novas_sinapses']} sinapses)")
            continue

        # Conversa normal: aprende levemente do estimulo + consulta Q-RAG + sintetiza resposta
        out = ia.responder(q)
        if not q.endswith("?") and len(q.split()) >= 3 and not re.match(r"^(quem|qual|quais|como|onde|o que|por que|porque)\b", q.lower()): ia.ensinar(q, categoria="dialogo")
        ia.salvar()
        qrag_tag = f"Q-RAG {out['score_qrag']}%" if out['score_qrag'] > 0 else "Sem âncora Q-RAG"
        print(f"MEA [{out['ms']}ms | {qrag_tag}] > {out['sintese']}")
        if out["evidencia_qrag"]:
            print(f"   ↳ Memória evocada: \"{out['evidencia_qrag']}\"")
if __name__ == "__main__":
    if "--bench" in sys.argv:
        testes = [
            ("Como a arquitetura quântica protege o servidor?", {"arquitetura", "protege", "servidor", "sistema", "clareza", "valida"}),
            ("O que o Bruno constrói no projeto MEA?", {"bruno", "constrói", "projeto", "mea", "arquitetura", "código", "seguro"}),
            ("Por que o firewall bloqueia alucinações?", {"firewall", "bloqueia", "audita", "verdade", "alucinações", "código", "força"}),
        ]
        ia = HybridEdgeAI()
        al_antes, ms_antes = rodar_avaliacao(ia, testes, "FASE 1: BASELINE")
        for f in [
            "Bruno constrói o projeto MEA com arquitetura quântica e código seguro.",
            "A arquitetura quântica protege o servidor e valida cada sistema com clareza.",
            "O firewall audita a verdade do código e bloqueia alucinações com força segura.",
        ]: ia.ensinar(f)
        al_depois, ms_depois = rodar_avaliacao(ia, testes, "FASE 3: PÓS-TREINO")
        print(f"\n🏆 Ganho: {al_antes:.1f}% -> {al_depois:.1f}% | Latência: {ms_depois:.2f}ms")
    else:
        modo_chat_interativo()