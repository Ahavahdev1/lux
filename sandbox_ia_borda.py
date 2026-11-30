# -*- coding: utf-8 -*-
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Set

sys.path.insert(0, str(Path(__file__).parent.resolve()))
from mea.mea_synthesizer import (
    VOCABULARIO_CANONICO_MEA,
    _FALSOS_VERBOS_AR,
    _STOPWORDS_BLOQUEADAS,
    _TERMOS_LOGICA_TI,
    calcular_guematria,
    calcular_momento_letras,
    mispar_katan,
)

MEM_FILE = Path("sandbox_borda_mem.json")


class EdgeBrainSandbox:
    """Sandbox de IA de Borda Soberana (Zero-LLM) com Aprendizado Hebbiano e Reforço."""

    def __init__(self, mem_path: Path = MEM_FILE):
        self.mem_path = mem_path
        self.dicionario: Dict[str, Dict] = {}
        # Matriz de pesos sinapticos aprendidos: sinapses[palavra_A][palavra_B] = peso float
        self.sinapses: Dict[str, Dict[str, float]] = {}
        self.energia_vocab: Dict[str, float] = {}
        self.ultima_frase_gerada: List[str] = []
        self.ultimo_input_tokens: List[str] = []
        self.interacoes = 0

        for w, classe, gen in VOCABULARIO_CANONICO_MEA:
            self._registrar(w, classe, gen)

        self.carregar_memoria()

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
        # Verbos conjugados comuns no presente (3a pessoa) ou infinitivos
        if p.endswith(("ar", "ir")) and not re.search(r"[wyk]", p):
            return "infinitivo", "n"
        if p.endswith(("iza", "ecta", "eja", "ora", "ula", "ica", "ava", "era")):
            return "verbo", "n"
        if p.endswith(("oso", "ivo")):
            return "adjetivo", "m"
        if p.endswith(("osa", "iva")):
            return "adjetivo", "f"
        if p.endswith(("dade", "cao", "ção", "sao", "são", "ez", "eza", "gem")):
            return "substantivo", "f"
        return "substantivo", gen

    def aprender_do_texto(self, texto: str) -> Dict:
        """Extrai novos termos e cria conexões sinápticas Hebbianas entre palavras próximas."""
        palavras = re.findall(r"\b[A-Za-zÀ-Úà-ú]{3,}\b", texto.lower())
        tokens_validos = [p for p in palavras if p not in _STOPWORDS_BLOQUEADAS]
        novas = 0

        for p in tokens_validos:
            if p not in self.dicionario:
                cls, gen = self._classificar_morfologia(p)
                if self._registrar(p, cls, gen):
                    novas += 1
            # Aumenta energia/relevância do termo ouvido na conversa
            self.energia_vocab[p] = min(2.0, self.energia_vocab.get(p, 0.0) + 0.15)

        # Aprendizado Hebbiano: palavras que aparecem em sequência conectam-se na matriz sináptica
        conexoes_criadas = 0
        for i in range(len(tokens_validos) - 1):
            a, b = tokens_validos[i], tokens_validos[i + 1]
            if a == b:
                continue
            self.sinapses.setdefault(a, {})
            antes = self.sinapses[a].get(b, 0.0)
            self.sinapses[a][b] = min(3.0, round(antes + 0.25, 3))
            if antes == 0.0:
                conexoes_criadas += 1

        self.ultimo_input_tokens = tokens_validos
        return {"novas_palavras": novas, "novas_sinapses": conexoes_criadas}

    def aplicar_reforco(self, delta: float):
        """Reforço (+ ou -) aplicado sobre a última resposta gerada e associação com o estímulo."""
        if not self.ultima_frase_gerada:
            return "Nenhuma resposta recente para treinar."
        for i in range(len(self.ultima_frase_gerada) - 1):
            a, b = self.ultima_frase_gerada[i], self.ultima_frase_gerada[i + 1]
            if b == ".":
                continue
            self.sinapses.setdefault(a, {})
            novo = max(-2.0, min(4.0, self.sinapses[a].get(b, 0.0) + delta))
            self.sinapses[a][b] = round(novo, 3)

        # Conecta tokens da pergunta do usuário ao primeiro conceito forte da resposta
        for t in self.ultimo_input_tokens:
            for r in self.ultima_frase_gerada[:3]:
                if r != "." and t != r:
                    self.sinapses.setdefault(t, {})
                    novo = max(-2.0, min(4.0, self.sinapses[t].get(r, 0.0) + (delta * 0.8)))
                    self.sinapses[t][r] = round(novo, 3)

        sinal = "POSITIVO (+)" if delta > 0 else "NEGATIVO (-)"
        return f"Treino {sinal} gravado na matriz sináptica!"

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

    def _score_candidato(self, cand_w: str, atual_w: str, estado: dict, hist: list, tem_verbo: bool, ctx_tokens: Set[str]) -> float:
        cand = self.dicionario[cand_w]
        u_gen = estado.get("ultimo_genero", "n")
        if cand["classe"] in ("adjetivo", "artigo", "preposicao_artigo", "substantivo", "logica"):
            if u_gen in ("m", "f", "p") and cand["genero"] in ("m", "f", "p") and cand["genero"] != u_gen:
                return -999.0

        if cand_w == ".":
            return -999.0 if (not tem_verbo or len(hist) < 4) else (len(hist) * 0.35)

        onda_g = math.cos(abs(estado["fase1"] - cand["fase1"]))
        onda_m = math.cos(abs(estado["fase2"] - cand["fase2"]))
        onda = 0.6 * onda_g + 0.4 * onda_m

        raiz_f = mispar_katan(estado["soma_g"])
        harm = 1.0 - (abs(raiz_f - cand["raiz"]) / 9.0)
        pol = 0.2 if cand["polaridade"] != estado["ultima_polaridade"] else -0.1

        # Peso sinaptico aprendido nas conversas anteriores!
        peso_sinapse = self.sinapses.get(atual_w, {}).get(cand_w, 0.0)
        # Associacao direta com algum termo da pergunta atual
        peso_ctx = max((self.sinapses.get(t, {}).get(cand_w, 0.0) for t in ctx_tokens), default=0.0)
        energia = self.energia_vocab.get(cand_w, 0.0) * 0.15
        rep = -4.0 if cand_w in hist else 0.0

        return (0.35 * onda) + (0.25 * harm) + pol + (0.9 * peso_sinapse) + (0.65 * peso_ctx) + energia + rep

    def conversar(self, estimulo: str) -> Dict:
        t0 = time.perf_counter()
        self.interacoes += 1
        aprendido = self.aprender_do_texto(estimulo)

        g_in = calcular_guematria(estimulo)
        m_in = calcular_momento_letras(estimulo)
        ctx_tokens = set(self.ultimo_input_tokens)

        estado = {
            "soma_g": g_in,
            "fase1": (g_in % 360) * (math.pi / 180.0),
            "fase2": (m_in % 360) * (math.pi / 180.0),
            "ultima_polaridade": "luz" if g_in % 2 != 0 else "vaso",
            "ultimo_genero": "n",
        }

        # Escolhe palavra inicial combinando onda guematrica + sinapse aprendida do contexto
        iniciais = [w for w, d in self.dicionario.items() if d["classe"] in ("pronome", "artigo", "substantivo", "logica")]
        palavra_atual = max(
            iniciais,
            key=lambda w: (math.cos(estado["fase1"] - self.dicionario[w]["fase1"]) * 0.5)
            + (0.8 * max((self.sinapses.get(t, {}).get(w, 0.0) for t in ctx_tokens), default=0.0))
            + (0.3 if w in ctx_tokens else 0.0),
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
            cands = [w for w, d in self.dicionario.items() if d["classe"] in validas]
            if not cands:
                break

            prox = max(cands, key=lambda w: self._score_candidato(w, palavra_atual, estado, frase, tem_verbo, ctx_tokens))
            if prox == ".":
                frase.append(".")
                break
            if self.dicionario[prox]["classe"] == "verbo":
                tem_verbo = True
            frase.append(prox)
            palavra_atual = prox

        if frase[-1] != ".":
            frase.append(".")

        self.ultima_frase_gerada = [x for x in frase if x != "."]
        resp = " ".join(frase).replace(" .", ".").capitalize()
        ms = round((time.perf_counter() - t0) * 1000, 3)

        return {
            "resposta": resp,
            "ms": ms,
            "g": g_in,
            "mom": m_in,
            "r": mispar_katan(g_in),
            **aprendido,
        }

    def salvar_memoria(self):
        payload = {
            "interacoes": self.interacoes,
            "custom_vocab": {k: {"classe": v["classe"], "genero": v["genero"]} for k, v in self.dicionario.items()},
            "sinapses": self.sinapses,
            "energia_vocab": self.energia_vocab,
        }
        self.mem_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def carregar_memoria(self):
        if not self.mem_path.exists():
            return
        try:
            data = json.loads(self.mem_path.read_text(encoding="utf-8"))
            self.interacoes = int(data.get("interacoes", 0))
            for k, v in data.get("custom_vocab", {}).items():
                self._registrar(k, v["classe"], v["genero"])
            self.sinapses = data.get("sinapses", {})
            self.energia_vocab = data.get("energia_vocab", {})
        except Exception:
            pass


def main():
    brain = EdgeBrainSandbox()
    total_sinapses = sum(len(v) for v in brain.sinapses.values())
    print("=" * 80)
    print("🧠 MEA EDGE BRAIN SANDBOX — IA DE BORDA EVOLUTIVA (ZERO-LLM)")
    print(f"Vocabulário: {len(brain.dicionario)} termos | Sinapses gravadas: {total_sinapses} | Interações: {brain.interacoes}")
    print("-" * 80)
    print("Comandos: '+' (gostei/reforçar) | '-' (penalizar) | 'ensinar: <texto>'")
    print("          'status' | 'salvar' | 'reset' | 'sair'")
    print("=" * 80)

    while True:
        try:
            inp = input("\nVocê > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not inp:
            continue

        low = inp.lower()
        if low == "sair":
            brain.salvar_memoria()
            print("💾 Memória de borda salva em sandbox_borda_mem.json. Até logo!")
            break
        elif low == "salvar":
            brain.salvar_memoria()
            print("💾 Estado salvo em sandbox_borda_mem.json!")
            continue
        elif low == "reset":
            if MEM_FILE.exists():
                MEM_FILE.unlink()
            brain = EdgeBrainSandbox()
            print("🔄 Cérebro do sandbox resetado para o estado canônico.")
            continue
        elif low == "status":
            tot_sin = sum(len(v) for v in brain.sinapses.values())
            top_em = sorted(brain.energia_vocab.items(), key=lambda x: -x[1])[:6]
            print(f"📊 Vocabulário: {len(brain.dicionario)} termos | Sinapses: {tot_sin} | Interações: {brain.interacoes}")
            print(f"🔥 Termos mais energizados: {', '.join(f'{k}({v:.2f})' for k,v in top_em) or 'Nenhum'}")
            continue
        elif low == "+":
            print("✨", brain.aplicar_reforco(+0.65))
            brain.salvar_memoria()
            continue
        elif low == "-":
            print("⚠️", brain.aplicar_reforco(-0.75))
            brain.salvar_memoria()
            continue
        elif low.startswith("ensinar:"):
            txt = inp.split(":", 1)[1].strip()
            res = brain.aprender_do_texto(txt)
            brain.salvar_memoria()
            print(f"📚 Assimilado! +{res['novas_palavras']} palavras novas | +{res['novas_sinapses']} conexões sinápticas.")
            continue

        out = brain.conversar(inp)
        print(f"MEA Borda [{out['ms']}ms | G={out['g']} R={out['r']} | +{out['novas_palavras']}w +{out['novas_sinapses']}s] > {out['resposta']}")


if __name__ == "__main__":
    main()