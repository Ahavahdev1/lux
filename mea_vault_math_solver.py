# -*- coding: utf-8 -*-
import os
import re
import sys
import time
import tempfile
import subprocess
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List

from sandbox_qrag_borda import HybridEdgeAI
from mea_polyglot_v10 import PolyglotVaultV10

def normalizar_latex(texto: str) -> str:
    t = texto.replace("\r", " ").replace("\n", " ")
    t = re.sub(r"\\le\b|\\leq\b", "<=", t)
    t = re.sub(r"\\ge\b|\\geq\b", ">=", t)
    t = re.sub(r"\\cdot\b", "*", t)
    t = re.sub(r"\\times\b", "x", t)
    t = re.sub(r"\\pmod\s*\{?(\d+)\}?", r"% \1", t)
    t = re.sub(r"\\equiv\b", "==", t)
    t = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", t)
    t = re.sub(r"\\tfrac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", t)
    t = t.replace("$", "").replace("{", "").replace("}", "")
    t = re.sub(r"\s+", " ", t)
    return t.strip()

class MEASoberanaMathSolver:
    def __init__(self, vault_path: Path = Path("meu_cofre_mea/vault_math")):
        self.vault_path = vault_path
        self.ia = HybridEdgeAI()
        self.pv = PolyglotVaultV10(ia=self.ia)
        self.templates: Dict[str, Dict[str, Any]] = {}
        self._carregar_e_indexar_cofre()

    def _carregar_e_indexar_cofre(self):
        t0 = time.perf_counter()
        blocos_qrag = []
        
        for arq in sorted(self.vault_path.glob("*.py")):
            txt = arq.read_text(encoding="utf-8")
            m_doc = re.search(r"\[DOC ([^\]]+)\]\s*\nDescription:\s*(.*?)\nKeywords:\s*(.*?)\nSignature:\s*(.*?)\n\[CODE PYTHON\]\s*\n(.*)", txt, re.DOTALL)
            if not m_doc:
                continue
            
            chave = m_doc.group(1).strip()
            desc = m_doc.group(2).strip()
            keywords = m_doc.group(3).strip()
            sig = m_doc.group(4).strip()
            codigo = m_doc.group(5).strip()
            
            conteudo_qrag = f"{desc}\nKeywords: {keywords}"
            blocos_qrag.append((chave, conteudo_qrag, "vault_math"))
            
            self.templates[chave] = {
                "desc": desc,
                "keywords": keywords,
                "signature": sig,
                "codigo": codigo,
                "arquivo": arq.name
            }
        
        self.ia.qrag.remember_batch(blocos_qrag, auto_save=False)
        ms = (time.perf_counter() - t0) * 1000
        print(f"[MOTOR MEA] {len(self.templates)} modulos matematicos indexados no Q-RAG ({ms:.1f} ms)")

    def extrair_parametros(self, chave: str, prompt_bruto: str) -> Optional[str]:
        # Modulos autotreinados ja sao scripts executaveis completos
        # Blindagem Anti-Canibalizacao: so executa modulo aprendido se houver alta afinidade textual
        if "learned_aime" in chave:
            tmpl = self.templates.get(chave, {})
            kw_tokens = set(re.findall(r"\w+", tmpl.get("keywords", "").lower()))
            pr_tokens = set(re.findall(r"\w+", low))
            overlap = len(kw_tokens & pr_tokens) / max(1, len(kw_tokens))
            if overlap < 0.40:
                return None
            return "# executa modulo autonomo"

        # Normaliza LaTeX para garantir numeros limpos sem cifrao ou chaves
        norm = normalizar_latex(prompt_bruto)
        low = norm.lower()
        
        if chave == "vault_math/divisors_modular":
            m = re.search(r"divisors\s+of\s+(\d+)\s*\^\s*(\d+).*?remainder\s+of\s+(\d+).*?divided\s+by\s+(\d+)", low)
            if m:
                base, exp, resto, mod = m.group(1), m.group(2), m.group(3), m.group(4)
                m_fin = re.search(r"divided\s+by\s+(\d+)\.?$", low)
                fin = m_fin.group(1) if m_fin else "1000"
                return f"print(resolver({base}, {exp}, {resto}, {mod}, {fin}))"

        elif chave == "vault_math/palindromes_digit_sum":
            m = re.search(r"base\s*(\d+).*?digits\s+add\s+up\s+to\s*(\d+)", low)
            if m:
                base, soma = m.group(1), m.group(2)
                return f"print(resolver({soma}, {base}))"

        elif chave == "vault_math/bipartite_grid_maxcut":
            m = re.search(r"1\s+to\s+(\d+).*?(\d+)\s*x\s*(\d+)\s+grid", low)
            if m:
                total, r, c = m.group(1), m.group(2), m.group(3)
                m_fin = re.search(r"divided\s+by\s+(\d+)\.?$", low)
                fin = m_fin.group(1) if m_fin else "1000"
                return f"print(resolver({r}, {c}, {total}, {fin}))"

        elif chave == "vault_math/set_generator_distinct":
            m = re.search(r"(?:less than or equal to|<=)\s*(\d+).*?a\s*\+\s*b\s*\+\s*ab", low)
            if m:
                lim = m.group(1)
                return f"print(resolver({lim}))"

        elif chave == "vault_math/kinematics_three_bodies":
            word_to_num = {"one": 1, "two": 2, "three": 3, "four": 4}
            raw_hours = re.findall(r"(\d+|one|two|three)\s+hour[s]?\s+after", low)
            raw_speeds = re.findall(r"constant rate of\s*(\d+)\s*miles per hour faster", low)
            if len(raw_hours) >= 2 and len(raw_speeds) >= 2:
                t1 = int(raw_hours[0]) if raw_hours[0].isdigit() else word_to_num.get(raw_hours[0], 1)
                t2 = int(raw_hours[1]) if raw_hours[1].isdigit() else word_to_num.get(raw_hours[1], 1)
                dv1, dv2 = raw_speeds[0], raw_speeds[1]
                return f"print(resolver({t1}, {dv1}, {t2}, {dv2}))"

        elif chave == "vault_math/triples_modular_cubes":
            m = re.search(r"<=\s*(\d+)\s*\^\s*(\d+).*?multiple of\s*(\d+)\s*\^\s*(\d+)", low)
            if m:
                k = int(m.group(1)) ** int(m.group(2))
                mod = int(m.group(3)) ** int(m.group(4))
                m_fin = re.search(r"divided\s+by\s+(\d+)\.?$", low)
                fin = m_fin.group(1) if m_fin else "1000"
                return f"print(resolver({k}, {mod}, {fin}))"

        elif chave == "vault_math/least_prime_power_divisor":
            return "print(resolver())"

        elif chave == "vault_math/modular_exponentiation":
            m = re.search(r"remainder\s+when\s+(\d+)\s*\^\s*(\d+)\s+is\s+divided\s+by\s+(\d+)", low)
            if m:
                return f"print(resolver({m.group(1)}, {m.group(2)}, {m.group(3)}))"

        elif chave == "vault_math/sum_exclusive_multiples":
            m = re.search(r"([a-z])\s*<=\s*(\d+).*?(?:divisible by|divisiveis por)\s*(\d+)\s*(?:or|ou)\s*(\d+).*?not both", low)
            if m:
                return f"print(resolver({m.group(2)}, {m.group(3)}, {m.group(4)}))"

        elif chave == "vault_math/diophantine_sum_squares":
            m = re.search(r"x\s*\^\s*2\s*\+\s*y\s*\^\s*2\s*=\s*(\d+)", low)
            if m:
                return f"print(resolver({m.group(1)}))"

        return None

    def resolver_problema(self, prompt: str) -> Tuple[Optional[str], float, float, str, str]:
        t0 = time.perf_counter()
        hits = self.ia.qrag.recall(prompt, top_k=2)
        ms_recall = (time.perf_counter() - t0) * 1000

        if not hits:
            return None, ms_recall, 0.0, "-", "OOD_FAIL_CLOSED"

        top = hits[0]
        chave = top["key"]
        score = top.get("quantum_resonance", 0.0)
        
        if chave not in self.templates:
            return None, ms_recall, 0.0, chave, "MODULO_NAO_ENCONTRADO"

        tmpl = self.templates[chave]
        chamada = self.extrair_parametros(chave, prompt)
        if not chamada:
            return None, ms_recall, 0.0, chave, f"PARAM_EXTRACTION_FAIL ({score:.1f}%)"

        codigo_completo = f"{tmpl['codigo']}\n\n{chamada}\n"

        # Execucao isolada em Sandbox local
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(codigo_completo)
            tmp_nome = f.name

        t_sb = time.perf_counter()
        try:
            cp = subprocess.run([sys.executable, tmp_nome], capture_output=True, text=True, timeout=6)
            ms_sb = (time.perf_counter() - t_sb) * 1000
            ok = (cp.returncode == 0)
            saida = (cp.stdout + cp.stderr).strip()
        except subprocess.TimeoutExpired:
            ms_sb = 6000.0
            ok = False
            saida = "TIMEOUT"
        finally:
            try: os.remove(tmp_nome)
            except Exception: pass

        if not ok or not saida:
            return None, ms_recall, ms_sb, chave, f"SANDBOX_ERRO ({saida[:30]})"

        linhas = [ln.strip() for ln in saida.splitlines() if ln.strip()]
        nums = re.findall(r"[-+]?\d+", linhas[-1])
        pred = nums[-1] if nums else None

        return pred, ms_recall, ms_sb, chave, f"RESOLVIDO ({score:.1f}%)"
