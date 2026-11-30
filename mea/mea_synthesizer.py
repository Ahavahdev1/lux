# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v14.8: SOVEREIGN GEMATRIA SYNTHESIZER & DEEP AST ARCHITECT (ZERO-LLM)
#  100% Python Nativo em CPU | Zero HF / Zero LLM / Zero GPU
#  Integração Factual Q-RAG + Inspeção AST Profunda + Dualidade Sintática
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import ast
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
    "print", "len", "str", "int", "float", "dict", "list", "set", "tuple",
    "secao", "seção", "documento", "bloco", "resumo"
}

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
    "blast", "performance", "otimizar", "corrigir", "erro", "bug",
    "import", "imports", "arquitetura", "fluxo", "problema", "solucao", "solução",
    "guardian", "blindagem", "seguranca", "segurança", "protecao", "proteção"
}

# Expansão semântica de conceitos de engenharia para inspeção AST
_EXPANSAO_AST_CONCEITOS = {
    "firewall": {"audit", "veto", "guard", "firewall", "protect", "block", "bloq", "sanit", "check", "valid", "filter", "sec", "policy", "rate", "limit", "l7", "waf", "shield", "safe", "claim", "inspect"},
    "seguranca": {"audit", "veto", "guard", "sec", "auth", "token", "key", "sanit", "block", "alert", "pat", "safe", "policy"},
    "memoria": {"recall", "remember", "vault", "index", "cache", "state", "quantum", "resonance", "store", "load", "save"},
    "busca": {"recall", "search", "index", "score", "token", "idf", "cand"},
    "sync": {"sync", "fatiar", "analisar", "assimilar", "batch", "reindex", "mtime"},
    "dependencia": {"import", "impacto", "blast", "depend", "grafo", "ast"},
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
    ("limiar", "substantivo", "m"), ("pilar", "substantivo", "m"), ("comportamento", "substantivo", "m"),

    ("shalom", "substantivo", "f"), ("paz", "substantivo", "f"), ("harmonia", "substantivo", "f"),
    ("verdade", "substantivo", "f"), ("sabedoria", "substantivo", "f"), ("luz", "substantivo", "f"),
    ("vida", "substantivo", "f"), ("presença", "substantivo", "f"), ("consciência", "substantivo", "f"),
    ("alma", "substantivo", "f"), ("clareza", "substantivo", "f"), ("serenidade", "substantivo", "f"),
    ("força", "substantivo", "f"), ("beleza", "substantivo", "f"), ("palavra", "substantivo", "f"),
    ("criação", "substantivo", "f"), ("mente", "substantivo", "f"), ("gratidão", "substantivo", "f"),
    ("mea", "substantivo", "f"), ("arquitetura", "substantivo", "f"), ("memória", "substantivo", "f"),
    ("inteligência", "substantivo", "f"), ("soberania", "substantivo", "f"), ("polaridade", "substantivo", "f"),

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

    # Verbos conjugados (3ª pessoa ativa)
    ("ilumina", "verbo", "n"), ("guia", "verbo", "n"), ("revela", "verbo", "n"),
    ("transforma", "verbo", "n"), ("habita", "verbo", "n"), ("desperta", "verbo", "n"),
    ("traz", "verbo", "n"), ("acolhe", "verbo", "n"), ("conecta", "verbo", "n"),
    ("vibra", "verbo", "n"), ("ecoa", "verbo", "n"), ("encontra", "verbo", "n"),
    ("compreende", "verbo", "n"), ("floresce", "verbo", "n"), ("fortalece", "verbo", "n"),
    ("sente", "verbo", "n"), ("constrói", "verbo", "n"), ("expressa", "verbo", "n"),
    ("protege", "verbo", "n"), ("valida", "verbo", "n"), ("sintetiza", "verbo", "n"),
    ("executa", "verbo", "n"), ("analisa", "verbo", "n"), ("mantém", "verbo", "n"),
    ("isola", "verbo", "n"), ("organiza", "verbo", "n"), ("desacopla", "verbo", "n"),
    ("audita", "verbo", "n"), ("bloqueia", "verbo", "n"), ("garante", "verbo", "n"),

    # Infinitivos (usados apenas após preposição como 'para')
    ("resolver", "infinitivo", "n"), ("mapear", "infinitivo", "n"), ("proteger", "infinitivo", "n"),
    ("validar", "infinitivo", "n"), ("construir", "infinitivo", "n"), ("conectar", "infinitivo", "n"),

    ("com", "preposicao", "n"), ("em", "preposicao", "n"), ("para", "preposicao", "n"),
    ("sobre", "preposicao", "n"),
    ("no", "preposicao_artigo", "m"), ("na", "preposicao_artigo", "f"),
    ("do", "preposicao_artigo", "m"), ("da", "preposicao_artigo", "f"),

    ("código", "logica", "m"), ("sistema", "logica", "m"), ("motor", "logica", "m"),
    ("python", "logica", "m"), ("api", "logica", "f"), ("json", "logica", "m"),
    ("qrag", "logica", "m"), ("cofre", "logica", "m"), ("servidor", "logica", "m"),
    ("fluxo", "logica", "m"), ("módulo", "logica", "m"), ("grafo", "logica", "m"),
    ("firewall", "logica", "m"), ("arquivo", "logica", "m"), ("classe", "logica", "f"),
    ("dependências", "logica", "p"), ("rotas", "logica", "p"), ("símbolos", "logica", "p"),

    (".", "fim", "n")
]


class MEASynthesizer:
    """Motor Soberano de Síntese Guemátrica + Arquiteto AST Profundo (Zero-LLM)."""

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
                    elif p.endswith(("ar", "ir")) and not re.search(r"[wyk]", p):
                        # Infinitivos vão para classe 'infinitivo' (nunca substituem verbo conjugado!)
                        self._registrar(p, "infinitivo", "n")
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

    def _eh_arquivo_copia(self, arq: str) -> bool:
        return bool(re.search(r"\d{3,}\.py$|\.bak", arq.lower()))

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

    def _resolver_caminho_real(self, arq_rel: str, vault_dir: Optional[Path]) -> Optional[Path]:
        cands = []
        if vault_dir:
            cands.append(vault_dir / arq_rel)
            cands.append(vault_dir / "mea" / Path(arq_rel).name)
        cands.append(Path(__file__).parent / Path(arq_rel).name)
        cands.append(Path(__file__).parent.parent / arq_rel)
        for c in cands:
            try:
                if c.exists() and c.is_file():
                    return c
            except Exception:
                pass
        return None

    def _inspecionar_modulo_ast(self, arq_rel: str, estimulo: str, vault_dir: Optional[Path]) -> Dict:
        """Lê o código real do módulo em ~1-2ms via AST para explicar classes, métodos, travas e fluxos."""
        real_path = self._resolver_caminho_real(arq_rel, vault_dir)
        if not real_path or real_path.suffix.lower() != ".py":
            return {"resumo": [], "fontes": []}

        try:
            src = real_path.read_text(encoding="utf-8-sig", errors="ignore")
            tree = ast.parse(src)
        except Exception:
            return {"resumo": [], "fontes": []}

        # Termos de busca expandidos
        palavras_q = {w.lower() for w in re.findall(r"[A-Za-zÀ-Úà-ú0-9_]{3,}", estimulo)}
        radicais = set(palavras_q)
        for pq in palavras_q:
            for chave, exp in _EXPANSAO_AST_CONCEITOS.items():
                if chave in pq or pq in chave:
                    radicais.update(exp)

        classes_info = []
        funcs_relevantes = []
        fluxos = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                metodos = [
                    m.name for m in node.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("__")
                ]
                relevs = [m for m in metodos if any(r in m.lower() for r in radicais)]
                classes_info.append((node.name, relevs or metodos[:6]))
                for m_node in node.body:
                    if isinstance(m_node, (ast.FunctionDef, ast.AsyncFunctionDef)) and m_node.name in (relevs or []):
                        chamadas = [
                            (c.func.id if isinstance(c.func, ast.Name) else c.func.attr)
                            for c in ast.walk(m_node)
                            if isinstance(c, ast.Call) and isinstance(c.func, (ast.Name, ast.Attribute))
                        ]
                        cham_locais = list(dict.fromkeys(ch for ch in chamadas if ch in metodos or any(r in ch.lower() for r in radicais)))
                        if cham_locais:
                            fluxos.append(f"{node.name}.{m_node.name}() -> {', '.join(cham_locais[:4])}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(r in node.name.lower() for r in radicais) or not radicais:
                    funcs_relevantes.append(node.name)

        # Detecta travas, vetos e guardrails declarados no código
        vetos = list(dict.fromkeys(
            re.findall(r"\b(?:VETO|BLOQUEIO|BLOCK|DENY|ALLOW|ALERTA|ERRO)_[A-Z0-9_]+\b", src)
        ))

        resumo = []
        try:
            rel_show = real_path.relative_to(Path(__file__).parent.parent).as_posix()
        except Exception:
            rel_show = arq_rel

        fontes_internas = []
        for cls_name, mets in classes_info[:2]:
            resumo.append(f"  - {rel_show} | Classe {cls_name}: métodos [{', '.join(mets[:6])}]")
            if mets:
                fontes_internas.append(f"{rel_show} :: {cls_name}.{mets[0]}")
        if not classes_info and funcs_relevantes:
            resumo.append(f"  - {rel_show} | Funções-chave: [{', '.join(funcs_relevantes[:6])}]")
            fontes_internas.append(f"{rel_show} :: {funcs_relevantes[0]}")
        if vetos:
            resumo.append(f"  - {rel_show} | Regras/Vetos ativos: {', '.join(vetos[:6])}")
        if fluxos:
            resumo.append(f"  - {rel_show} | Fluxo interno: {' ; '.join(fluxos[:2])}")

        return {"resumo": resumo, "fontes": fontes_internas}

    def _diagnosticar_arquitetura_ast(self, estimulo: str) -> Dict:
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

        arqs_alvo: List[str] = []
        for t in tokens_low:
            for ar in arqs_reais:
                stem = Path(ar).stem.lower()
                t_stem = Path(t).stem.lower()
                if t == ar.lower() or t == stem or t_stem == stem or (len(t) >= 4 and t in stem and not self._eh_arquivo_copia(ar)):
                    if ar not in arqs_alvo:
                        arqs_alvo.append(ar)

        syms_alvo = [s for s in syms_reais if s.lower() in tokens_low]

        evidencias_cod = []
        fontes_ast = []
        if qrag:
            for sym in syms_alvo[:3]:
                try:
                    hits = qrag.recall(sym, top_k=3)
                    for h in hits:
                        arq_h = h["key"].split(" :: ")[0]
                        if self._eh_arquivo_copia(arq_h):
                            continue
                        if h.get("quantum_resonance", 0) >= 25.0:
                            if arq_h not in arqs_alvo and arq_h in arqs_reais:
                                arqs_alvo.append(arq_h)
                            if h["key"] not in fontes_ast:
                                fontes_ast.append(h["key"])
                            evidencias_cod.append((sym, h["key"], h["content"]))
                except Exception:
                    pass

        if not arqs_alvo and not syms_alvo and qrag:
            try:
                for h in qrag.recall(estimulo, top_k=4):
                    arq_h = h["key"].split(" :: ")[0]
                    if not self._eh_arquivo_copia(arq_h) and h.get("quantum_resonance", 0) >= 25.0:
                        if arq_h in arqs_reais and arq_h not in arqs_alvo:
                            arqs_alvo.append(arq_h)
                        if h["key"] not in fontes_ast:
                            fontes_ast.append(h["key"])
                        evidencias_cod.append((arq_h, h["key"], h["content"]))
            except Exception:
                pass

        if not arqs_alvo and not syms_alvo:
            return {"bloco": "", "fontes": []}

        # Prioriza módulos dentro de mea/ e arquivos oficiais (não-cópias)
        arqs_ord = sorted(
            arqs_alvo,
            key=lambda x: (self._eh_arquivo_copia(x), not x.startswith("mea/"), x.endswith(".md"), len(x))
        )
        arqs_unicos, caminhos_vistos = [], set()
        for a in arqs_ord:
            rp = self._resolver_caminho_real(a, vault_dir)
            chave_rp = str(rp.resolve()).lower() if rp else Path(a).name.lower()
            if chave_rp not in caminhos_vistos:
                caminhos_vistos.add(chave_rp)
                arqs_unicos.append(a)
        arqs_alvo = arqs_unicos[:3]

        linhas = ["[RAIO-X AST & ARQUITETURA INTERNA | ZERO-LLM]"]
        if syms_alvo:
            linhas.append(f"• Símbolos AST citados: {', '.join(syms_alvo[:5])}")
        if arqs_alvo:
            linhas.append(f"• Módulos inspecionados: {', '.join(arqs_alvo)}")

        # Inspeção AST profunda dentro de cada módulo alvo
        internas = []
        for arq in arqs_alvo:
            insp = self._inspecionar_modulo_ast(arq, estimulo, vault_dir)
            internas.extend(insp["resumo"])
            for fi in insp["fontes"]:
                if fi not in fontes_ast:
                    fontes_ast.append(fi)

        if internas:
            linhas.append("• Anatomia & Mecanismo Interno:")
            linhas.extend(internas)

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
                        if not self._eh_arquivo_copia(d.get("path", str(d)) if isinstance(d, dict) else str(d))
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

        for sym, key_ev, cod in evidencias_cod[:4]:
            if re.search(r"global\s+[A-Za-z0-9_,\s]+", cod):
                diagnosticos.append(f"[{key_ev}] Usa estado mutável via 'global'; encapsular em contexto/classe ou Lock evita condições de corrida.")
            if sym in cod and ("QuantumFractalMemory1M(" in cod or "QuantumFractalMemory(" in cod) and "def " in cod:
                diagnosticos.append(f"[{key_ev}] Instanciação direta do Q-RAG dentro da função; manter instância persistente evita reindexação total.")
            if "forcar_reindex" in cod:
                diagnosticos.append(f"[{key_ev}] Possui flag 'forcar_reindex': use modo incremental (forcar_reindex=False) para menor latência.")

        if diagnosticos:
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
            evs = qrag.recall(estimulo, top_k=5)
        except Exception:
            return {"ancoras": set(), "sujeito_prioritario": None, "score": 0.0, "source": ""}

        # Prioriza arquivos oficiais sobre cópias numéricas (ex: mea_vault_app2111.py)
        evs_limpos = [e for e in evs if not self._eh_arquivo_copia(e["key"].split(" :: ")[0])]
        evs_uso = evs_limpos if evs_limpos else evs

        if not evs_uso or evs_uso[0].get("quantum_resonance", 0.0) < 25.0:
            return {"ancoras": set(), "sujeito_prioritario": None, "score": 0.0, "source": ""}

        score_top = float(evs_uso[0]["quantum_resonance"])
        fontes_hit = [e["key"] for e in evs_uso[:2] if e.get("quantum_resonance", 0.0) >= 25.0]
        source_str = " + ".join(fontes_hit)

        texto_ev = " ".join(e.get("content", "") for e in evs_uso[:2]).lower()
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

    def _obter_arco_sintatico(self, classe_atual: str, palavra_atual: str, tem_verbo: bool, len_frase: int, modo_tecnico: bool) -> List[str]:
        alvo_obj = ["substantivo", "logica"] if modo_tecnico else ["substantivo"]

        if classe_atual == "pronome":
            return ["verbo"]
        elif classe_atual == "artigo":
            return alvo_obj
        elif classe_atual == "preposicao":
            if palavra_atual == "para" and tem_verbo:
                return ["artigo", "infinitivo"] + alvo_obj
            return ["artigo"] + alvo_obj
        elif classe_atual == "infinitivo":
            return ["artigo", "preposicao_artigo"] + alvo_obj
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

            if dados_atual["classe"] in ("verbo", "preposicao", "infinitivo"):
                estado["ultimo_genero"] = "n"
            elif dados_atual["classe"] in ("artigo", "preposicao_artigo", "substantivo", "logica"):
                if dados_atual["genero"] in ("m", "f", "p"):
                    estado["ultimo_genero"] = dados_atual["genero"]

            classes_validas = self._obter_arco_sintatico(
                dados_atual["classe"], palavra_atual, tem_verbo, len(frase), modo_tecnico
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

        ast_diag = self._diagnosticar_arquitetura_ast(estimulo) if modo_tecnico else {"bloco": "", "fontes": []}
        resposta_final = f"{sintese}\n\n{ast_diag['bloco']}" if ast_diag["bloco"] else sintese

        fontes_unificadas = []
        brutas = ast_diag["fontes"] + ([x.strip() for x in info_qrag["source"].split("+")] if info_qrag["source"] else [])
        for f in brutas:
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
