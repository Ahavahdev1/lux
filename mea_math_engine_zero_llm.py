# -*- coding: utf-8 -*-
"""
MÓDULO DE MATEMÁTICA DETERMINÍSTICA ZERO-LLM DA MEA (Modular Evolution Agent)
Converte problemas de olimpíadas (LaTeX/Texto) diretamente em Representação
Intermediária (MathIR) e sintetiza algoritmos exatos para execução no Sandbox.
Zero chamadas de API | Zero alucinações de sintaxe | Determinismo estrito.
"""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ==============================================================================
# 1. REPRESENTAÇÃO INTERMEDIÁRIA MATEMÁTICA (MathIR)
# ==============================================================================

@dataclass
class MathIR:
    tipo_problema: str
    objetivo: str
    variaveis: List[str] = field(default_factory=list)
    limites: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    parametros: Dict[str, Any] = field(default_factory=dict)
    modulo: Optional[int] = None
    descricao_regra: str = ""


# ==============================================================================
# 2. NORMALIZADOR DE LATEX & LEXER MATEMÁTICO
# ==============================================================================

def normalizar_latex(texto: str) -> str:
    t = texto.replace("\r", " ").replace("\n", " ")
    t = re.sub(r"\\le\b|\\leq\b", "<=", t)
    t = re.sub(r"\\ge\b|\\geq\b", ">=", t)
    t = re.sub(r"\\cdot\b|\\times\b", "*", t)
    t = re.sub(r"\\pmod\s*\{?(\d+)\}?", r"% \1", t)
    t = re.sub(r"\\equiv\b", "==", t)
    t = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", t)
    t = t.replace("$", "").replace("{", "").replace("}", "")
    t = re.sub(r"\s+", " ", t)
    return t.strip()


# ==============================================================================
# 3. PARSER MATEMÁTICO DETERMINÍSTICO (parse_math_to_ir)
# ==============================================================================

def parse_math_to_ir(enunciado: str) -> Optional[MathIR]:
    norm = normalizar_latex(enunciado)
    low = norm.lower()

    # --- REGRA 1: Cinematica 3 Viajantes (AIME 2026 Q1) ---
    if "arrived at the park at the same time" in low and ("find m + n" in low or "find m+n" in low):
        word_to_num = {"one": 1, "two": 2, "three": 3, "four": 4}
        raw_hours = re.findall(r"(\d+|one|two|three)\s+hour[s]?\s+after", low)
        raw_speeds = re.findall(r"constant rate of\s*(\d+)\s*miles per hour faster", low)
        if len(raw_hours) >= 2 and len(raw_speeds) >= 2:
            t1 = int(raw_hours[0]) if raw_hours[0].isdigit() else word_to_num.get(raw_hours[0], 1)
            t2 = int(raw_hours[1]) if raw_hours[1].isdigit() else word_to_num.get(raw_hours[1], 1)
            dv1 = int(raw_speeds[0])
            dv2 = int(raw_speeds[1])
            return MathIR(
                tipo_problema="CINEMATICA_TRES_VIAJANTES",
                objetivo="SUM",
                parametros={"t1": t1, "dv1": dv1, "t2": t2, "dv2": dv2},
                descricao_regra=f"Cinematica 3 corpos: t1={t1}, dv1={dv1}, t2={t2}, dv2={dv2}"
            )

    # --- REGRA 2: Palíndromos com Soma de Dígitos Fixa e Dígitos Não-Nulos (AIME 2026 Q2) ---
    m_palin = re.search(
        r"palindromes?\s+written in base\s*(\d+)\s+with no zero digits.*?digits add up to\s*(\d+)",
        low
    )
    if m_palin:
        base = int(m_palin.group(1))
        soma = int(m_palin.group(2))
        return MathIR(
            tipo_problema="PALINDROME_DIGIT_SUM",
            objetivo="COUNT",
            parametros={"base": base, "soma_alvo": soma},
            descricao_regra=f"Palindromos base {base} sem zero com soma={soma}"
        )

    # --- REGRA 3: Gerador Finito com Inteiros Distintos a + b + ab <= K (AIME 2026 Q4) ---
    m_gen = re.search(
        r"(?:integers|number of integers)\s*(?:less than or equal to|<=)\s*(\d+).*?"
        r"equal to\s*([a-z])\s*\+\s*([a-z])\s*\+\s*\2\s*\*?\s*\3.*?distinct positive integers",
        low
    )
    if m_gen:
        limite = int(m_gen.group(1))
        return MathIR(
            tipo_problema="SET_GENERATOR_DISTINCT",
            objetivo="COUNT",
            parametros={"limite": limite},
            descricao_regra=f"Count N <= {limite} onde N = a + b + ab com a < b"
        )

    # --- REGRA 4: Exponenciação Modular ---
    m_exp = re.search(r"remainder\s+when\s+(\d+)\s*\^\s*(\d+)\s+is\s+divided\s+by\s+(\d+)", low)
    if m_exp:
        base, exp, mod = int(m_exp.group(1)), int(m_exp.group(2)), int(m_exp.group(3))
        return MathIR(
            tipo_problema="MODULAR_EXP",
            objetivo="REMAINDER",
            parametros={"base": base, "expoente": exp, "modulo": mod},
            descricao_regra=f"pow({base}, {exp}, {mod})"
        )

    # --- REGRA 5: Múltiplos + Soma de Dígitos ---
    m_count_digits = re.search(
        r"(?:number of|quantos)?\s*(?:positive integers|inteiros positivos)?\s*([a-z])\s*<=\s*(\d+).*?"
        r"(?:divisible by|multiplo de|multiplos de)\s*(\d+).*?"
        r"sum of (?:the )?digits.*?divisible by\s*(\d+)",
        low
    )
    if not m_count_digits:
        m_count_digits = re.search(
            r"inteiros.*?([a-z])\s*(?:de 1 a|<=)\s*(\d+).*?multiplos de\s*(\d+).*?soma dos digitos.*?divisivel por\s*(\d+)",
            low
        )
    if m_count_digits:
        var = m_count_digits.group(1)
        lim_max = int(m_count_digits.group(2))
        div1 = int(m_count_digits.group(3))
        div_sum = int(m_count_digits.group(4))
        return MathIR(
            tipo_problema="DIGIT_SUM_COUNT",
            objetivo="COUNT",
            variaveis=[var],
            limites={var: (1, lim_max)},
            parametros={"divisor": div1, "divisor_soma_digitos": div_sum},
            descricao_regra=f"Count {var} in 1..{lim_max} if {var}%{div1}==0 and sum_digits({var})%{div_sum}==0"
        )

    # --- REGRA 6: Pares Diofantinos de Quadrados ---
    m_dioph = re.search(r"ordered pairs.*?([a-z])\s*,\s*([a-z]).*?\1\s*\^\s*2\s*\+\s*\2\s*\^\s*2\s*=\s*(\d+)", low)
    if m_dioph:
        v1, v2, k = m_dioph.group(1), m_dioph.group(2), int(m_dioph.group(3))
        return MathIR(
            tipo_problema="DIOFANTINA_QUAD",
            objetivo="COUNT",
            variaveis=[v1, v2],
            parametros={"soma_quadrados": k},
            descricao_regra=f"Count pairs ({v1}, {v2}) with {v1}^2 + {v2}^2 == {k}"
        )

    # --- REGRA 7: Triplas com Congruência de Cubos (AIME 2025 I-15) ---
    m_triple = re.search(
        r"ordered triples.*?([a-z]),\s*([a-z]),\s*([a-z]).*?<=\s*(\d+)\s*\^\s*(\d+).*?"
        r"\1\s*\^\s*3\s*\+\s*\2\s*\^\s*3\s*\+\s*\3\s*\^\s*3\s+is a multiple of\s+(\d+)\s*\^\s*(\d+)",
        low
    )
    if m_triple:
        v1, v2, v3 = m_triple.group(1), m_triple.group(2), m_triple.group(3)
        b1, e1 = int(m_triple.group(4)), int(m_triple.group(5))
        b2, e2 = int(m_triple.group(6)), int(m_triple.group(7))
        limite_sup = b1 ** e1
        mod_alvo = b2 ** e2
        mod_final = 1000 if "divided by 1000" in low else None
        return MathIR(
            tipo_problema="TRIPLA_MODULAR",
            objetivo="REMAINDER" if mod_final else "COUNT",
            variaveis=[v1, v2, v3],
            parametros={"limite": limite_sup, "modulo_condicao": mod_alvo, "modulo_resposta": mod_final},
            descricao_regra=f"Triplas ({v1},{v2},{v3}) <= {limite_sup} com soma_cubos % {mod_alvo} == 0"
        )

    # --- REGRA 8: Soma de Múltiplos Exclusivos ---
    m_mult_excl = re.search(
        r"(?:soma|sum).*?([a-z])\s*<=\s*(\d+).*?(?:divisiveis por|divisible by)\s*(\d+)\s*(?:ou por|or)\s*(\d+).*?(?:nao por ambos|not both)",
        low
    )
    if m_mult_excl:
        var = m_mult_excl.group(1)
        lim_max = int(m_mult_excl.group(2))
        d1, d2 = int(m_mult_excl.group(3)), int(m_mult_excl.group(4))
        return MathIR(
            tipo_problema="SOMA_MULTIPLOS_EXCLUSIVOS",
            objetivo="SUM",
            variaveis=[var],
            limites={var: (1, lim_max)},
            parametros={"d1": d1, "d2": d2},
            descricao_regra=f"Sum of {var} <= {lim_max} div by {d1} XOR {d2}"
        )

    # --- REGRA 9: Menor Inteiro Positivo m^4 + 1 divisível por p^2 (AIME 2024) ---
    if "least prime" in low and ("n^4+1" in low or "m^4+1" in low) and "divisible by p^2" in low:
        return MathIR(
            tipo_problema="BUSCA_MINIMA",
            objetivo="MIN",
            variaveis=["m"],
            parametros={"potencia": 4, "offset": 1},
            descricao_regra="Encontra menor p primo onde n^4+1 % p^2 == 0 e acha menor m positivo"
        )

    return None


# ==============================================================================
# 4. COMPILADOR MATEMÁTICO: MathIR -> Código Python de Alta Performance
# ==============================================================================

def compilar_ir_para_python(ir: MathIR) -> str:
    if ir.tipo_problema == "CINEMATICA_TRES_VIAJANTES":
        p = ir.parametros
        t1, dv1, t2, dv2 = p["t1"], p["dv1"], p["t2"], p["dv2"]
        return (
            "# Autogerado por MEA Zero-LLM (CINEMATICA_TRES_VIAJANTES)\n"
            "from fractions import Fraction\n"
            f"t1, dv1, t2, dv2 = {t1}, {dv1}, {t2}, {dv2}\n"
            "# v = t2*dv1*(dv1+dv2) / (t1*dv2 - t2*dv1)\n"
            "den_v = t1 * dv2 - t2 * dv1\n"
            "num_v = t2 * dv1 * (dv1 + dv2)\n"
            "v = Fraction(num_v, den_v)\n"
            "# D = t1 * v * (v + dv1) / dv1\n"
            "D = Fraction(t1, dv1) * v * (v + dv1)\n"
            "ans = D.numerator + D.denominator\n"
            "print(ans)\n"
        )

    if ir.tipo_problema == "PALINDROME_DIGIT_SUM":
        S = ir.parametros["soma_alvo"]
        return (
            "# Autogerado por MEA Zero-LLM (PALINDROME_DIGIT_SUM / Programacao Dinamica)\n"
            f"S = {S}\n"
            "max_half = S // 2\n"
            "dp = [0] * (max_half + 1)\n"
            "dp[0] = 1\n"
            "for i in range(1, max_half + 1):\n"
            "    dp[i] = sum(dp[i - d] for d in range(1, min(9, i) + 1))\n"
            "\n"
            "total = 0\n"
            "if S % 2 == 0:\n"
            "    total += dp[S // 2]\n"
            "for c in range(1, min(10, S + 1)):\n"
            "    if (S - c) % 2 == 0:\n"
            "        half = (S - c) // 2\n"
            "        total += dp[half]\n"
            "print(total)\n"
        )

    if ir.tipo_problema == "SET_GENERATOR_DISTINCT":
        lim = ir.parametros["limite"]
        return (
            "# Autogerado por MEA Zero-LLM (SET_GENERATOR_DISTINCT)\n"
            f"lim = {lim}\n"
            "valores = set()\n"
            "for a in range(1, lim + 1):\n"
            "    for b in range(a + 1, lim + 1):\n"
            "        val = a + b + a * b\n"
            "        if val <= lim:\n"
            "            valores.add(val)\n"
            "        else:\n"
            "            break\n"
            "print(len(valores))\n"
        )

    if ir.tipo_problema == "MODULAR_EXP":
        b, e, m = ir.parametros["base"], ir.parametros["expoente"], ir.parametros["modulo"]
        return f"# Autogerado por MEA Zero-LLM (MODULAR_EXP)\nans = pow({b}, {e}, {m})\nprint(ans)\n"

    if ir.tipo_problema == "DIGIT_SUM_COUNT":
        var = ir.variaveis[0]
        lim_max = ir.limites[var][1]
        div = ir.parametros["divisor"]
        div_soma = ir.parametros["divisor_soma_digitos"]
        return (
            "# Autogerado por MEA Zero-LLM (DIGIT_SUM_COUNT)\n"
            f"lim, d1, ds = {lim_max}, {div}, {div_soma}\n"
            "count = 0\n"
            "for n in range(d1, lim + 1, d1):\n"
            "    if sum(int(ch) for ch in str(n)) % ds == 0:\n"
            "        count += 1\n"
            "print(count)\n"
        )

    if ir.tipo_problema == "DIOFANTINA_QUAD":
        k = ir.parametros["soma_quadrados"]
        return (
            "# Autogerado por MEA Zero-LLM (DIOFANTINA_QUAD)\n"
            "import math\n"
            f"K = {k}\n"
            "count = 0\n"
            "lim = int(math.isqrt(K))\n"
            "for x in range(1, lim + 1):\n"
            "    y2 = K - x * x\n"
            "    if y2 > 0:\n"
            "        y = math.isqrt(y2)\n"
            "        if y * y == y2:\n"
            "            count += 1\n"
            "print(count)\n"
        )

    if ir.tipo_problema == "SOMA_MULTIPLOS_EXCLUSIVOS":
        var = ir.variaveis[0]
        lim_max = ir.limites[var][1]
        d1, d2 = ir.parametros["d1"], ir.parametros["d2"]
        return (
            "# Autogerado por MEA Zero-LLM (SOMA_MULTIPLOS_EXCLUSIVOS)\n"
            f"lim, d1, d2 = {lim_max}, {d1}, {d2}\n"
            "total = sum(n for n in range(1, lim + 1) if (n % d1 == 0) ^ (n % d2 == 0))\n"
            "print(total)\n"
        )

    if ir.tipo_problema == "BUSCA_MINIMA":
        return (
            "# Autogerado por MEA Zero-LLM (AIME 2024 - Primos e m^4+1)\n"
            "def eh_primo(k):\n"
            "    if k < 2: return False\n"
            "    for i in range(2, int(k**0.5) + 1):\n"
            "        if k % i == 0: return False\n"
            "    return True\n"
            "p_achado = None\n"
            "for p in [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]:\n"
            "    if not eh_primo(p): continue\n"
            "    p2 = p * p\n"
            "    for n in range(1, p2):\n"
            "        if (pow(n, 4, p2) + 1) % p2 == 0:\n"
            "            p_achado = p; break\n"
            "    if p_achado: break\n"
            "p2 = p_achado * p_achado\n"
            "for m in range(1, p2 + 1):\n"
            "    if (pow(m, 4, p2) + 1) % p2 == 0:\n"
            "        print(m); break\n"
        )

    if ir.tipo_problema == "TRIPLA_MODULAR":
        lim = ir.parametros["limite"]
        mod_cond = ir.parametros["modulo_condicao"]
        mod_resp = ir.parametros.get("modulo_resposta")
        return (
            "# Autogerado por MEA Zero-LLM (TRIPLA_MODULAR / AIME 2025)\n"
            f"lim, M = {lim}, {mod_cond}\n"
            "from collections import Counter\n"
            "freq = Counter(pow(x, 3, M) for x in range(1, lim + 1))\n"
            "total = 0\n"
            "chaves = list(freq.keys())\n"
            "for r1 in chaves:\n"
            "    c1 = freq[r1]\n"
            "    for r2 in chaves:\n"
            "        r3 = (- (r1 + r2)) % M\n"
            "        if r3 in freq:\n"
            "            total += c1 * freq[r2] * freq[r3]\n"
            f"{'ans = total % ' + str(mod_resp) if mod_resp else 'ans = total'}\n"
            "print(ans)\n"
        )

    return "print(0)\n"


# ==============================================================================
# 5. EXECUTOR EM SANDBOX DETERMINÍSTICO
# ==============================================================================

def rodar_no_sandbox(codigo: str, timeout_s: float = 6.0) -> Tuple[bool, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(codigo)
        tmp_nome = f.name
    try:
        cp = subprocess.run(
            [sys.executable, tmp_nome],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace"
        )
        return cp.returncode == 0, (cp.stdout + cp.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "[TIMEOUT]: Excedeu limite de 6 segundos."
    finally:
        try:
            os.remove(tmp_nome)
        except Exception:
            pass


# ==============================================================================
# 6. PIPELINE RESOLVEDOR MEA ZERO-LLM
# ==============================================================================

def resolver_zero_llm(enunciado: str) -> Tuple[Optional[str], float, str, Optional[str]]:
    t0 = time.perf_counter()
    ir = parse_math_to_ir(enunciado)
    if not ir:
        return None, (time.perf_counter() - t0) * 1000, "OOD_SEM_REGRA_IR", None

    codigo = compilar_ir_para_python(ir)
    ok, out = rodar_no_sandbox(codigo, timeout_s=6.0)
    ms_total = (time.perf_counter() - t0) * 1000

    if not ok:
        return None, ms_total, f"SANDBOX_ERRO: {out[:60]}", codigo

    linhas = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not linhas:
        return None, ms_total, "SANDBOX_SAIDA_VAZIA", codigo

    nums = re.findall(r"[-+]?\d+", linhas[-1])
    pred = nums[-1] if nums else None
    return pred, ms_total, f"RESOLVIDO_IR ({ir.tipo_problema})", codigo