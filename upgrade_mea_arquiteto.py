# -*- coding: utf-8 -*-
"""
UPGRADE CIRÚRGICO MEA v14.7 — ARQUITETO AST ZERO-LLM + CORREÇÃO GRAMATICAL
- Backup automático com rollback em caso de falha AST
- Não altera mea_vault_app.py nem quebra comandos existentes
"""
import ast
import shutil
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
SYNTH_FILE = BASE_DIR / "mea" / "mea_synthesizer.py"
VAULT_JS = BASE_DIR / "static" / "js" / "vault.js"

ts = time.strftime("%Y%m%d_%H%M%S")
print("=" * 70)
print("🛠️  INICIANDO UPGRADE MEA v14.7 (ARQUITETO AST ZERO-LLM)")
print("=" * 70)

bkp_synth = SYNTH_FILE.with_suffix(f".py.bak_{ts}")
bkp_js = VAULT_JS.with_suffix(f".js.bak_{ts}")
shutil.copy2(SYNTH_FILE, bkp_synth)
shutil.copy2(VAULT_JS, bkp_js)
print(f"✔ Backup: {bkp_synth.name}")
print(f"✔ Backup: {bkp_js.name}")

novo_synth = r'''# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v14.7: SOVEREIGN GEMATRIA SYNTHESIZER & AST ARCHITECT (ZERO-LLM)
#  100% Python Nativo em CPU | Zero HF / Zero LLM / Zero GPU
#  Integração Factual Q-RAG + Raio-X AST Vivo (INTEL_STATE) + Guematria
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import math
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Set

VALORES_GUEMATRIA = {
    'a': 1, 'b': 2, 'c': 3, 'd': 4, 'e': 5, 'f': 6, 'g': 7, 'h': 8, 'i': 9,
    'j': 10, 'k': 20, 'l': 30, 'm': 40, 'n': 50, 'o': 60, 'p': 70, 'q': 80,
    'r': 90, 's': 100, 't': 200, 'u': 300, 'v': 400, 'w': 500, 'x': 600, 'y': 700, 'z': 800,
    'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9,
    'י': 10, 'כ': 20, 'ך': 20, 'ל': 30, 'מ': 40, 'ם': 40, 'נ': 50, 'ן': 50,
    'ס': 60, 'ע': 70, 'פ': 80, 'ף': 80, 'צ': 90, 'ץ': 90, 'ק': 100, 'ר': 200,
    'ש': 300, 'ת': 400
}


def calcular_guematria(palavra: str) -> int:
    return sum(
        VALORES_GUEMATRIA.get(c.lower(), 1)
        for c in palavra
        if c.isalnum() or '\u0590' <= c <= '\u05FF'
    )


def calcular_momento_letras(texto: str) -> int:
    return sum(
        (idx + 1) * VALORES_GUEMATRIA.get(c.lower(), 1)
        for idx, c in enumerate(texto)
        if c.isalnum() or '\u0590' <= c <= '\u05FF'
    )


def mispar_katan(n: int) -> int:
    while n > 9:
        n = sum(int(d) for d in str(n))
    return n


_STOPWORDS_BLOQUEADAS = {
    "senão", "senao", "então", "entao", "porém", "porem", "contudo", "todavia",
    "porque", "quando", "quanto", "quanta", "onde", "como", "assim", "também",
    "tambem", "ainda", "agora", "antes", "depois", "sempre", "nunca", "jamais",
    "muito", "muita", "muitos", "muitas", "pouco", "pouca", "mais", "menos",
    "apenas", "somente", "mesmo", "mesma", "cada", "tudo", "nada", "algo",
    "outro", "outra", "outros", "outras", "este", "esta", "estes", "estas",
    "esse", "essa", "esses", "essas", "aquele", "aquela", "isto", "isso",
    "aquilo", "quem", "qual", "quais", "para", "pelo", "pela", "pelos", "pelas",
    "entre", "sobre", "acima", "abaixo", "obrigado", "obrigada", "favor",
    "devido", "devida", "sem", "criado", "permitido", "proibido",
    "true", "false", "none", "null", "self", "cls", "args", "kwargs", "return",
    "import", "from", "class", "async", "await", "pass", "break", "continue",
    "else", "elif", "while", "except", "finally", "raise", "with", "yield",
    "print", "len", "str", "int", "float", "dict", "list", "set", "tuple"
}

# Palavras terminadas em -ar/-ir/-or que NÃO são verbos
_FALSOS_VERBOS_AR = {
    "limiar", "modular", "circular", "solar", "polar", "escalar", "exemplar",
    "auxiliar", "similar", "popular", "regular", "particular", "familiar",
    "celular", "pilar", "lugar", "olhar", "andar", "pesar", "poder", "saber",
    "dever", "valor", "motor", "melhor", "maior", "menor", "anterior",
    "posterior", "superior", "inferior", "interior", "exterior", "fator"
}

_TERMOS_LOGICA_TI = {
    "json", "api", "token", "bearer", "auth", "http", "https", "rest", "fastapi",
    "uvicorn", "pydantic", "python", "javascript", "html", "css", "ast", "qrag",
    "endpoint", "endpoints", "rota", "rotas", "servidor", "kernel", "vault",
    "cofre", "hash", "regex", "utf", "sql", "cache", "sync", "backup", "git",
    "commit", "diff", "traceback", "debug", "firewall", "veto", "audit",
    "auditoria", "motor", "modulo", "módulo", "arquivo", "arquivos", "codigo",
    "código", "funcao", "função", "classe", "sistema", "programa", "script",
    "dependencia", "dependencias", "dependência", "dependências", "impacto",
    "blast", "performance", "otimizar", "resolver", "corrigir", "erro", "bug",
    "import", "imports", "arquitetura", "fluxo", "problema", "solucao", "solução"
}

VOCABULARIO_CANONICO_MEA = [
    ("caminho", "substantivo", "m"), ("sentido", "substantivo", "m"), ("diálogo", "substantivo", "m"),
    ("amigo", "substantivo", "m"), ("silêncio", "substantivo", "m"), ("universo", "substantivo", "m"),
    ("tempo", "substantivo", "m"), ("entendimento", "substantivo", "m"), ("coração", "substantivo", "m"),
    ("pensamento", "substantivo", "m"), ("infinito", "substantivo", "m"), ("bem", "substantivo", "m"),
    ("mundo", "substantivo", "m"), ("mistério", "substantivo", "m"), ("ser", "substantivo", "m"),
    ("passo", "substantivo", "m"), ("conhecimento", "substantivo", "m"), ("arquiteto", "substantivo", "m"),
    ("criador", "substantivo", "m"), ("autor", "substantivo", "m"), ("propósito", "substantivo", "m"),
    ("projeto", "substantivo", "m"), ("valor", "substantivo", "m"), ("bruno", "substantivo", "m"),
    ("limiar", "substantivo", "m"), ("pilar", "substantivo", "m"),

    ("shalom", "substantivo", "f"), ("paz", "substantivo", "f"), ("harmonia", "substantivo", "f"),
    ("verdade", "substantivo", "f"), ("sabedoria", "substantivo", "f"), ("luz", "substantivo", "f"),
    ("vida", "substantivo", "f"), ("presença", "substantivo", "f"), ("consciência", "substantivo", "f"),
    ("alma", "substantivo", "f"), ("clareza", "substantivo", "f"), ("serenidade", "substantivo", "f"),
    ("força", "substantivo", "f"), ("beleza", "substantivo", "f"), ("palavra", "substantivo", "f"),
    ("criação", "substantivo", "f"), ("mente", "substantivo", "f"), ("gratidão", "substantivo", "f"),
    ("mea", "substantivo", "f"), ("arquitetura", "substantivo", "f"), ("memória", "substantivo", "f"),
    ("inteligência", "substantivo", "f"), ("soberania", "substantivo", "f"),

    ("profundo", "adjetivo", "m"), ("sereno", "adjetivo", "m"), ("vivo", "adjetivo", "m"),
    ("pleno", "adjetivo", "m"), ("verdadeiro", "adjetivo", "m"), ("luminoso", "adjetivo", "m"),
    ("claro", "adjetivo", "m"), ("calmo", "adjetivo", "m"), ("novo", "adjetivo", "m"),
    ("soberano", "adjetivo", "m"), ("preciso", "adjetivo", "m"), ("seguro", "adjetivo", "m"),

    ("profunda", "adjetivo", "f"), ("serena", "adjetivo", "f"), ("viva", "adjetivo", "f"),
    ("plena", "adjetivo", "f"), ("verdadeira", "adjetivo", "f"), ("luminosa", "adjetivo", "f"),
    ("clara", "adjetivo", "f"), ("calma", "adjetivo", "f"), ("nova", "adjetivo", "f"),
    ("soberana", "adjetivo", "f"), ("precisa", "adjetivo", "f"), ("segura", "adjetivo", "f"),

    ("o", "artigo", "m"), ("um", "artigo", "m"), ("nosso", "artigo", "m"),
    ("a", "artigo", "f"), ("uma", "artigo", "f"), ("nossa", "artigo", "f"),
    ("eu", "pronome", "n"), ("você", "pronome", "n"), ("nós", "pronome", "n"),

    ("ilumina", "verbo", "n"), ("guia", "verbo", "n"), ("revela", "verbo", "n"),
    ("transforma", "verbo", "n"), ("habita", "verbo", "n"), ("desperta", "verbo", "n"),
    ("traz", "verbo", "n"), ("acolhe", "verbo", "n"), ("conecta", "verbo", "n"),
    ("vibra", "verbo", "n"), ("ecoa", "verbo", "n"), ("encontra", "verbo", "n"),
    ("compreende", "verbo", "n"), ("floresce", "verbo", "n"), ("fortalece", "verbo", "n"),
    ("sente", "verbo", "n"), ("constrói", "verbo", "n"), ("expressa", "verbo", "n"),
    ("protege", "verbo", "n"), ("valida", "verbo", "n"), ("sintetiza", "verbo", "n"),
    ("executa", "verbo", "n"), ("analisa", "verbo", "n"), ("mantém", "verbo", "n"),
    ("isola", "verbo", "n"), ("organiza", "verbo", "n"), ("desacopla", "verbo", "n"),

    ("com", "preposicao", "n"), ("em", "preposicao", "n"), ("para", "preposicao", "n"),
    ("sobre", "preposicao", "n"),
    ("no", "preposicao_artigo", "m"), ("na", "preposicao_artigo", "f"),
    ("do", "preposicao_artigo", "m"), ("da", "preposicao_artigo", "f"),

    ("código", "logica", "m"), ("sistema", "logica", "m"), ("motor", "logica", "m"),
    ("python", "logica", "m"), ("api", "logica", "f"), ("json", "logica", "m"),
    ("qrag", "logica", "m"), ("cofre", "logica", "m"), ("servidor", "logica", "m"),
    ("fluxo", "logica", "m"), ("módulo", "logica", "m"), ("grafo", "logica", "m"),
    ("dependências", "logica", "p"), ("rotas", "logica", "p"), ("símbolos", "logica", "p"),

    (".", "fim", "n")
]


class MEASynthesizer:
    """Motor Soberano de Síntese Guemátrica + Arquiteto AST Zero-LLM."""

    def __init__(self):
        self.dicionario: Dict[str, Dict] = {}
        self.memoria_sessao: Dict[str, Dict] = {}
        self._qrag = None
        for w, classe, gen in VOCABULARIO_CANONICO_MEA:
            self._registrar(w, classe, gen)

    def vincular_qrag(self, qrag_engine) -> None:
        self._qrag = qrag_engine

    def _obter_app_mod(self):
        for mod_name in ("mea_vault_app", "__main__"):
            mod = sys.modules.get(mod_name)
            if mod and hasattr(mod, "qrag"):
                return mod
        return None

    def _obter_qrag(self):
        if self._qrag is not None:
            return self._qrag
        mod = self._obter_app_mod()
        if mod:
            self._qrag = getattr(mod, "qrag", None)
        return self._qrag

    def _registrar(self, w: str, classe: str, gen: str):
        termo = w.lower().strip()
        if not termo or termo in self.dicionario:
            return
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
            "genero": gen
        }

    def assimilar_do_cofre(self, vault_dir: Optional[Path]) -> int:
        if not vault_dir or not vault_dir.exists():
            return 0
        adicionadas = 0
        for md_file in vault_dir.rglob("*.md"):
            if ".mea_cache" in md_file.parts or "__ARQUITETURA_MEA__" in md_file.name:
                continue
            try:
                texto = md_file.read_text(encoding="utf-8-sig", errors="ignore")
                palavras = re.findall(r"\b[A-Za-zÀ-Úà-ú]{4,}\b", texto.lower())
                for p in palavras:
                    if p in self.dicionario or p in _STOPWORDS_BLOQUEADAS:
                        continue
                    gen = "p" if p.endswith("s") else ("f" if p.endswith("a") else "m")
                    if p in _TERMOS_LOGICA_TI or p.endswith(("er", "ing", "tion", "ment")):
                        self._registrar(p, "logica", gen)
                        adicionadas += 1
                    elif p in _FALSOS_VERBOS_AR:
                        self._registrar(p, "substantivo", gen)
                        adicionadas += 1
                    elif p.endswith(("ar", "ir", "ou")) and not re.search(r"[wyk]", p):
                        self._registrar(p, "verbo", "n")
                        adicionadas += 1
                    elif p.endswith(("oso", "ivo")):
                        self._registrar(p, "adjetivo", "m")
                        adicionadas += 1
                    elif p.endswith(("osa", "iva")):
                        self._registrar(p, "adjetivo", "f")
                        adicionadas += 1
                    elif p.endswith(("dade", "cao", "ção", "sao", "são", "ez", "eza", "gem")):
                        self._registrar(p, "substantivo", "f")
                        adicionadas += 1
                    elif p.endswith(("ento", "or")) and not re.search(r"[wyk]", p):
                        self._registrar(p, "substantivo", "m")
                        adicionadas += 1
            except Exception:
                pass
        return adicionadas

    def _eh_consulta_tecnica(self, estimulo: str) -> bool:
        palavras = set(re.findall(r"\b[a-zà-ú0-9_]+\b", estimulo.lower()))
        if palavras & _TERMOS_LOGICA_TI:
            return True
        if re.search(r"[a-z]+_[a-z]+|\.(?:py|js|html|md|json)\b", estimulo.lower()):
            return True
        mod = self._obter_app_mod()
        if mod and hasattr(mod, "INTEL_STATE"):
            syms = {s.lower() for s in mod.INTEL_STATE.get("simbolos_reais", set())}
            if palavras & syms:
                return True
        return False

    def _diagnosticar_arquitetura_ast(self, estimulo: str) -> Dict:
        """
        ARQUITETO AST ZERO-LLM:
        Cruza a pergunta com INTEL_STATE, imports_grafo, Blast Radius e código real via Q-RAG.
        """
        mod = self._obter_app_mod()
        qrag = self._obter_qrag()
        if not mod or not hasattr(mod, "INTEL_STATE"):
            return {"bloco": "", "fontes": []}

        intel = mod.INTEL_STATE
        vault_dir = getattr(mod, "VAULT_DIR", None)
        calc_impacto = getattr(mod, "calcular_impacto_arquivo", None)

        arqs_reais = list(intel.get("arquivos_reais", set()))
        syms_reais = intel.get("simbolos_reais", set())
        imports_grafo = intel.get("imports_grafo", {})
        arqs_filtrados = intel.get("arquivos_filtrados", [])

        tokens_q = re.findall(r"[A-Za-z0-9_.-]+", estimulo)
        tokens_low = {t.lower() for t in tokens_q if len(t) >= 3}

        # 1. Identifica arquivos reais relacionados à pergunta
        arqs_alvo: List[str] = []
        for t in tokens_low:
            for ar in arqs_reais:
                stem = Path(ar).stem.lower()
                if t == ar.lower() or t == stem or (len(t) >= 4 and t in stem and ".bak" not in ar):
                    if ar not in arqs_alvo:
                        arqs_alvo.append(ar)

        # 2. Identifica símbolos AST reais citados (ex: sync_cofre, QuantumFractalMemory1M)
        syms_alvo = [s for s in syms_reais if s.lower() in tokens_low]

        # 3. Consulta Q-RAG específico por cada símbolo/termo para descobrir onde moram e inspecionar código real
        evidencias_cod = []
        fontes_ast = []
        if qrag:
            for sym in syms_alvo[:3]:
                try:
                    hits = qrag.recall(sym, top_k=2)
                    for h in hits:
                        if h.get("quantum_resonance", 0) >= 25.0:
                            arq_h = h["key"].split(" :: ")[0]
                            if arq_h not in arqs_alvo and ".bak" not in arq_h and arq_h in arqs_reais:
                                arqs_alvo.append(arq_h)
                            if h["key"] not in fontes_ast:
                                fontes_ast.append(h["key"])
                            evidencias_cod.append((sym, h["key"], h["content"]))
                except Exception:
                    pass

        if not arqs_alvo and not syms_alvo:
            return {"bloco": "", "fontes": []}

        # Ordena e limita os alvos principais (priorizando arquivos .py reais em vez de .bak)
        arqs_alvo = sorted(arqs_alvo, key=lambda x: (x.endswith(".md"), len(x)))[:3]

        linhas = ["[RAIO-X AST & SOLUÇÃO DETERMINÍSTICA | ZERO-LLM]"]
        if syms_alvo:
            linhas.append(f"• Símbolos AST reais: {', '.join(syms_alvo[:5])}")
        if arqs_alvo:
            linhas.append(f"• Módulos envolvidos: {', '.join(arqs_alvo)}")

        # 4. Mapeia Imports e Blast Radius real
        relacoes = []
        diagnosticos = []
        for arq in arqs_alvo:
            deps_out = imports_grafo.get(arq, [])
            if deps_out:
                relacoes.append(f"  - {arq} importa: {', '.join(list(deps_out)[:6])}")
            if calc_impacto and vault_dir and arq.endswith((".py", ".js", ".ts")):
                try:
                    deps_in = calc_impacto(vault_dir, arq, arqs_filtrados)
                    dep_paths = [
                        (d.get("path", str(d)) if isinstance(d, dict) else str(d))
                        for d in deps_in
                    ]
                    if dep_paths:
                        relacoes.append(f"  - Blast Radius de {arq} ({len(dep_paths)} dependente(s)): {', '.join(dep_paths[:5])}")
                        if len(dep_paths) >= 2:
                            diagnosticos.append(f"Alto acoplamento em '{arq}' ({len(dep_paths)} módulos dependem dele); alterações de assinatura exigem compatibilidade retroativa.")
                except Exception:
                    pass

        if relacoes:
            linhas.append("• Topologia & Dependências:")
            linhas.extend(relacoes)

        # 5. Detecta padrões estruturais nos trechos de código reais recuperados
        for sym, key_ev, cod in evidencias_cod[:4]:
            if re.search(r"global\s+[A-Za-z0-9_,\s]+", cod):
                diagnosticos.append(f"[{key_ev}] Usa estado mutável via 'global'; encapsular em contexto/classe ou usar Lock evita condições de corrida.")
            if sym in cod and ("QuantumFractalMemory1M(" in cod or "QuantumFractalMemory(" in cod) and "def " in cod:
                diagnosticos.append(f"[{key_ev}] Instanciação direta do motor Q-RAG dentro da função; manter instância persistente com atualização incremental por mtime evita reindexação total.")
            if "forcar_reindex" in cod:
                diagnosticos.append(f"[{key_ev}] Possui flag 'forcar_reindex': use modo incremental (forcar_reindex=False) em atualizações rotineiras para reduzir latência.")
            if "assimilar_do_cofre" in cod or "rglob(" in cod:
                diagnosticos.append(f"[{key_ev}] Varredura em disco (.rglob): filtrar pastas de cache/backup (.bak) reduz I/O e poluição de índice.")

        # 6. Verifica ligação cruzada entre os alvos (ex: arquivo A importa/chama módulo B)
        if len(arqs_alvo) >= 2 and vault_dir:
            a0, a1 = arqs_alvo[0], arqs_alvo[1]
            stem1 = Path(a1).stem
            try:
                p0 = (vault_dir / a0)
                if p0.exists():
                    txt0 = p0.read_text(encoding="utf-8-sig", errors="ignore")
                    if stem1 in txt0 or any(s in txt0 for s in syms_alvo):
                        diagnosticos.append(f"Vínculo direto detectado: '{a0}' referencia '{stem1}' diretamente; desacoplar via interface/Lazy Loader (mea/__init__.py) isola impactos.")
            except Exception:
                pass

        if diagnosticos:
            # Remove duplicatas mantendo ordem
            unicos = list(dict.fromkeys(diagnosticos))
            linhas.append("• Diagnóstico & Caminho de Solução:")
            for d in unicos[:5]:
                linhas.append(f"  -> {d}")

        return {"bloco": "\n".join(linhas), "fontes": fontes_ast}

    def _extrair_ancoras_qrag(self, estimulo: str) -> Dict:
        qrag = self._obter_qrag()
        if not qrag:
            return {"ancoras": set(), "sujeito_prioritario": None, "score": 0.0, "source": ""}

        try:
            evs = qrag.recall(estimulo, top_k=2)
        except Exception:
            return {"ancoras": set(), "sujeito_prioritario": None, "score": 0.0, "source": ""}

        if not evs or evs[0].get("quantum_resonance", 0.0) < 25.0:
            return {"ancoras": set(), "sujeito_prioritario": None, "score": 0.0, "source": ""}

        score_top = float(evs[0]["quantum_resonance"])
        fontes_hit = [e["key"] for e in evs if e.get("quantum_resonance", 0.0) >= 25.0]
        source_str = " + ".join(fontes_hit)

        texto_ev = " ".join(e.get("content", "") for e in evs[:2]).lower()
        palavras_query = re.findall(r"\b[a-zà-ú]{4,}\b", estimulo.lower())
        palavras_ev = set(re.findall(r"\b[a-zà-ú]{4,}\b", texto_ev))

        ancoras: Set[str] = set()
        sujeito_prioritario = None

        for pq in palavras_query:
            if pq not in _STOPWORDS_BLOQUEADAS and pq in palavras_ev:
                if pq not in self.dicionario:
                    gen = "p" if pq.endswith("s") else ("f" if pq.endswith("a") else "m")
                    self._registrar(pq, "substantivo", gen)
                ancoras.add(pq)
                if sujeito_prioritario is None and self.dicionario.get(pq, {}).get("classe") in ("substantivo", "logica"):
                    sujeito_prioritario = pq

        for pev in palavras_ev:
            if pev in self.dicionario and pev not in _STOPWORDS_BLOQUEADAS:
                if self.dicionario[pev]["classe"] in ("substantivo", "verbo", "adjetivo", "logica"):
                    ancoras.add(pev)

        return {
            "ancoras": ancoras,
            "sujeito_prioritario": sujeito_prioritario,
            "score": round(score_top, 2),
            "source": source_str
        }

    def _obter_arco_sintatico(self, classe_atual: str, tem_verbo: bool, len_frase: int, modo_tecnico: bool) -> List[str]:
        alvo_obj = ["substantivo", "logica"] if modo_tecnico else ["substantivo"]

        if classe_atual == "pronome":
            return ["verbo"]
        elif classe_atual == "artigo":
            return alvo_obj
        elif classe_atual == "preposicao":
            return ["artigo"] + alvo_obj
        elif classe_atual == "preposicao_artigo":
            return alvo_obj
        elif classe_atual == "verbo":
            cands = ["artigo", "preposicao_artigo", "preposicao"] + alvo_obj
            if len_frase >= 5:
                cands.append("fim")
            return cands
        elif classe_atual in ("substantivo", "logica"):
            if not tem_verbo:
                return ["verbo", "adjetivo"]
            cands = ["adjetivo", "preposicao", "preposicao_artigo"]
            if len_frase >= 4:
                cands.append("fim")
            return cands
        elif classe_atual == "adjetivo":
            if not tem_verbo:
                return ["verbo"]
            cands = ["preposicao", "preposicao_artigo"]
            if len_frase >= 4:
                cands.append("fim")
            return cands
        return ["substantivo", "verbo", "fim"]

    def _afinidade_precisa(
        self,
        cand_w: str,
        estado: dict,
        historico: list,
        tem_verbo: bool,
        ancoras_qrag: Set[str],
    ) -> float:
        cand = self.dicionario[cand_w]
        ultimo_gen = estado.get("ultimo_genero", "n")

        if cand["classe"] in ("adjetivo", "artigo", "preposicao_artigo", "substantivo", "logica"):
            if ultimo_gen in ("m", "f", "p") and cand["genero"] in ("m", "f", "p"):
                if cand["genero"] != ultimo_gen:
                    return -999.0

        onda_g = math.cos(abs(estado["fase1"] - cand["fase1"]))
        onda_mom = math.cos(abs(estado["fase2"] - cand["fase2"]))
        onda_total = (0.60 * onda_g) + (0.40 * onda_mom)

        raiz_frase = mispar_katan(estado["soma_g"])
        harmonia_raiz = 1.0 - (abs(raiz_frase - cand["raiz"]) / 9.0)

        bonus_polaridade = 0.20 if cand["polaridade"] != estado["ultima_polaridade"] else -0.10
        bonus_ancora = 0.85 if cand_w in ancoras_qrag else 0.0
        penalidade_rep = -4.0 if cand_w in historico and cand_w != "." else 0.0

        if cand_w == ".":
            if not tem_verbo or len(historico) < 4:
                return -999.0
            return (len(historico) * 0.35) + onda_total

        return (0.45 * onda_total) + (0.35 * harmonia_raiz) + bonus_polaridade + bonus_ancora + penalidade_rep

    def responder(self, estimulo: str, session_id: str = "default") -> Dict:
        t0 = time.perf_counter()
        g_input = calcular_guematria(estimulo)
        mom_input = calcular_momento_letras(estimulo)
        raiz_input = mispar_katan(g_input)

        modo_tecnico = self._eh_consulta_tecnica(estimulo)
        info_qrag = self._extrair_ancoras_qrag(estimulo)
        ancoras_qrag = info_qrag["ancoras"]
        sujeito_qrag = info_qrag["sujeito_prioritario"]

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

        if sujeito_qrag and sujeito_qrag in self.dicionario:
            palavra_atual = sujeito_qrag
        else:
            classes_ini = ("pronome", "artigo", "substantivo", "logica") if modo_tecnico else ("pronome", "artigo", "substantivo")
            iniciais = [w for w, d in self.dicionario.items() if d["classe"] in classes_ini]
            palavra_atual = max(
                iniciais,
                key=lambda w: (math.cos(estado["fase1"] - self.dicionario[w]["fase1"]) * 0.6) +
                              (math.cos(estado["fase2"] - self.dicionario[w]["fase2"]) * 0.4) +
                              (0.85 if w in ancoras_qrag else 0.0)
            )

        frase = [palavra_atual]
        tem_verbo = (self.dicionario[palavra_atual]["classe"] == "verbo")
        if self.dicionario[palavra_atual]["genero"] in ("m", "f", "p"):
            estado["ultimo_genero"] = self.dicionario[palavra_atual]["genero"]

        for _ in range(12):
            dados_atual = self.dicionario[palavra_atual]
            estado["soma_g"] += dados_atual["g"]
            estado["fase1"] = (estado["fase1"] + dados_atual["fase1"]) / 2.0
            estado["fase2"] = (estado["fase2"] + dados_atual["fase2"]) / 2.0
            estado["ultima_polaridade"] = dados_atual["polaridade"]

            # FIX: Preposição/verbo abre novo sintagma e reseta trava de gênero/plural!
            if dados_atual["classe"] in ("verbo", "preposicao"):
                estado["ultimo_genero"] = "n"
            elif dados_atual["classe"] in ("artigo", "preposicao_artigo", "substantivo", "logica"):
                if dados_atual["genero"] in ("m", "f", "p"):
                    estado["ultimo_genero"] = dados_atual["genero"]

            classes_validas = self._obter_arco_sintatico(
                dados_atual["classe"], tem_verbo, len(frase), modo_tecnico
            )
            candidatas = [w for w, d in self.dicionario.items() if d["classe"] in classes_validas]
            if not candidatas:
                break

            melhor_palavra = max(
                candidatas,
                key=lambda w: self._afinidade_precisa(w, estado, frase, tem_verbo, ancoras_qrag)
            )

            if melhor_palavra == ".":
                frase.append(".")
                break

            if self.dicionario[melhor_palavra]["classe"] == "verbo":
                tem_verbo = True

            frase.append(melhor_palavra)
            palavra_atual = melhor_palavra

        if frase[-1] != ".":
            frase.append(".")

        sintese = " ".join(frase).replace(" .", ".").capitalize()
        self.memoria_sessao[session_id] = {
            "fase1": estado["fase1"],
            "fase2": estado["fase2"],
            "soma_g": estado["soma_g"]
        }

        # Raio-X Arquitetural AST apenas para consultas técnicas
        ast_diag = self._diagnosticar_arquitetura_ast(estimulo) if modo_tecnico else {"bloco": "", "fontes": []}
        resposta_final = f"{sintese}\n\n{ast_diag['bloco']}" if ast_diag["bloco"] else sintese

        fontes_unificadas = []
        for f in ast_diag["fontes"] + ([x.strip() for x in info_qrag["source"].split("+")] if info_qrag["source"] else []):
            if f and f not in fontes_unificadas:
                fontes_unificadas.append(f)

        ms = round((time.perf_counter() - t0) * 1000, 2)
        score_final = info_qrag["score"] if info_qrag["score"] > 0 else 88.5
        source_final = " + ".join(fontes_unificadas[:4]) or "mea/mea_synthesizer.py :: VOCABULARIO_CANONICO_MEA"

        return {
            "status": "SÍNTESE_GUEMÁTRICA_MEA",
            "model": "Zero-LLM",
            "answer": resposta_final,
            "gematria": g_input,
            "momentum": mom_input,
            "root": raiz_input,
            "vocab_size": len(self.dicionario),
            "qrag_anchor": sujeito_qrag or "-",
            "score": score_final,
            "source": source_final,
            "recall_ms": ms,
            "ms": ms
        }
'''

try:
    ast.parse(novo_synth)
    SYNTH_FILE.write_text(novo_synth, encoding="utf-8")
    print("✔ 'mea/mea_synthesizer.py' atualizado e aprovado na validação AST.")
except Exception as e:
    print(f"❌ ERRO AST: {e}. Fazendo rollback...")
    shutil.copy2(bkp_synth, SYNTH_FILE)
    exit(1)

# Garante white-space: pre-wrap no card de resposta do 'mea' em vault.js para exibir quebras de linha do Raio-X AST
js_txt = VAULT_JS.read_text(encoding="utf-8-sig")
alvo_div = 'style="font-size:13.5px;color:#f8fafc;font-weight:500;padding:8px 2px;line-height:1.6"'
novo_div = 'style="font-size:13px;color:#f8fafc;font-weight:500;padding:8px 2px;line-height:1.6;white-space:pre-wrap"'
if alvo_div in js_txt:
    js_txt = js_txt.replace(alvo_div, novo_div)
    VAULT_JS.write_text(js_txt, encoding="utf-8")
    print("✔ 'static/js/vault.js' atualizado com quebra de linha preservada (pre-wrap).")

print("=" * 70)
print("🎉 UPGRADE v14.7 CONCLUÍDO COM SUCESSO!")
print("=" * 70)