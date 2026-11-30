# -*- coding: utf-8 -*-
"""
MINI-BENCHMARK ESTILO BUGSINPY / SWE-CRASH (100% ZERO-LLM)
Avalia o MEABugSurgeon v4.2 oficial em padrões reais de FastAPI, Pandas, Scrapy, Requests e YouTube-DL.
Mede: Taxa de Crash Repair, Preservação de Regressão (PASS_TO_PASS), Abstenção Segura e Latência.
"""

import hashlib
import statistics
import tempfile
import time
from pathlib import Path
from mea.ast_coder import MEABugSurgeon


def preparar_fastapi_case(p: Path):
    """Caso 1: FastAPI-style (KeyError em Header + Cascata NoneType .strip() + ValueError em query param)."""
    (p / "deps.py").write_text('''# -*- coding: utf-8 -*-
def validar_request(headers: dict, params: dict) -> dict:
    api_key = headers["x-api-key"]
    key_clean = api_key.strip()
    limit = int(params["limit"])
    return {"key": key_clean, "limit": limit}
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from deps import validar_request

# FAIL_TO_PASS (Crash real: header ausente + query param nao numerico)
r_crash = validar_request({}, {"limit": "abc"})
assert r_crash["key"] is None and r_crash["limit"] == 0

# PASS_TO_PASS (Regressao com entrada valida)
r_ok = validar_request({"x-api-key": "  secret_123  "}, {"limit": "25"})
assert r_ok == {"key": "secret_123", "limit": 25}, f"Falha regressao: {r_ok}"
print("FASTAPI_OK")
''', encoding="utf-8")


def preparar_pandas_case(p: Path):
    """Caso 2: Pandas/Analytics-style (ZeroDivisionError em media de slice vazio + IndexError negativo)."""
    (p / "agg.py").write_text('''# -*- coding: utf-8 -*-
def resumir_serie(valores: list) -> dict:
    media = sum(valores) / len(valores)
    ultimo = valores[-1]
    return {"media": round(media, 2), "ultimo": ultimo}
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from agg import resumir_serie

r_vazio = resumir_serie([])
assert r_vazio["media"] == 0.0 and r_vazio["ultimo"] is None

r_ok = resumir_serie([10.0, 20.0, 30.0])
assert r_ok == {"media": 20.0, "ultimo": 30.0}, f"Falha regressao: {r_ok}"
print("PANDAS_OK")
''', encoding="utf-8")


def preparar_scrapy_case(p: Path):
    """Caso 3: Scrapy-style Pipeline (NameError import hashlib + TypeError f-string encode + AttributeError .hex)."""
    (p / "pipeline.py").write_text('''# -*- coding: utf-8 -*-
def gerar_fingerprint(url: str, item_id: int) -> str:
    return hashlib.sha256(f"{url}_{item_id}").hex()
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
import hashlib
from pipeline import gerar_fingerprint

esperado = hashlib.sha256(b"https://site.com_101").hexdigest()
obtido = gerar_fingerprint("https://site.com", 101)
assert obtido == esperado, f"Hash divergente: {obtido} vs {esperado}"
print("SCRAPY_OK")
''', encoding="utf-8")


def preparar_requests_case(p: Path):
    """Caso 4: Requests-style (Syntax '=' em if + Typo variavel + TypeError int+str invertido)."""
    (p / "client.py").write_text('''# -*- coding: utf-8 -*-
def montar_resposta(status_code: int, retries: int, headers: dict) -> dict:
    if retries = 3:
        pass
    status_txt = status_code + " OK"
    return {"status": status_txt, "headers": headrs}
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from client import montar_resposta

r = montar_resposta(200, 3, {"ct": "json"})
assert r == {"status": "200 OK", "headers": {"ct": "json"}}, f"Falha: {r}"
print("REQUESTS_OK")
''', encoding="utf-8")


def preparar_youtubedl_case(p: Path):
    """Caso 5: YouTube-DL-style em subdiretório (KeyError + NoneType .strip() + IndexError [0])."""
    (p / "extractors").mkdir()
    (p / "extractors" / "meta.py").write_text('''# -*- coding: utf-8 -*-
def extrair_info(info: dict, formats: list) -> dict:
    uploader = info["uploader"]
    up_clean = uploader.strip()
    melhor_fmt = formats[0]
    return {"uploader": up_clean, "fmt": melhor_fmt}
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from extractors.meta import extrair_info

r_fail = extrair_info({}, [])
assert r_fail["uploader"] is None and r_fail["fmt"] is None

r_ok = extrair_info({"uploader": "  CanalTech  "}, ["1080p", "720p"])
assert r_ok == {"uploader": "CanalTech", "fmt": "1080p"}, f"Falha: {r_ok}"
print("YOUTUBEDL_OK")
''', encoding="utf-8")


def preparar_auth_syntax_case(p: Path):
    """Caso 6: Multi-Sintaxe (':' ausente + IndentationError + TypeError concat str+int)."""
    (p / "auth.py").write_text('''# -*- coding: utf-8 -*-
def criar_token(uid: int) -> str
    if uid == 0:
    return "anon_" + uid
    return "usr_" + uid
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from auth import criar_token

assert criar_token(0) == "anon_0"
assert criar_token(7) == "usr_7"
print("AUTH_OK")
''', encoding="utf-8")


def preparar_control_logic_case(p: Path):
    """Caso 7 (CONTROLE): Bug puramente lógico/semântico sem crash. Deve acionar Abstenção + Rollback."""
    (p / "pricing.py").write_text('''# -*- coding: utf-8 -*-
def aplicar_desconto(preco: float, desconto: float) -> float:
    # BUG DE REGRA DE NEGOCIO: Soma em vez de subtrair!
    return preco + desconto
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from pricing import aplicar_desconto

assert aplicar_desconto(100.0, 20.0) == 80.0, "Regra de negocio incorreta"
print("LOGIC_OK")
''', encoding="utf-8")


def preparar_control_contract_case(p: Path):
    """Caso 8 (CONTROLE): Erro de sintaxe junto a contrato que EXIGE KeyError via try/except."""
    (p / "vault.py").write_text('''# -*- coding: utf-8 -*-
def ler_segredo(cfg: dict) -> str
    return cfg["secret_key"]
''', encoding="utf-8")
    (p / "test_suite.py").write_text('''# -*- coding: utf-8 -*-
from vault import ler_segredo

try:
    ler_segredo({})
    raise AssertionError("Contrato violado: deveria ter lancado KeyError!")
except KeyError:
    pass

assert ler_segredo({"secret_key": "xyz"}) == "xyz"
print("CONTRACT_OK")
''', encoding="utf-8")


CASOS = [
    {"id": "BUGSINPY_01_FASTAPI", "fn": preparar_fastapi_case, "tipo": "crash_repair"},
    {"id": "BUGSINPY_02_PANDAS", "fn": preparar_pandas_case, "tipo": "crash_repair"},
    {"id": "BUGSINPY_03_SCRAPY", "fn": preparar_scrapy_case, "tipo": "crash_repair"},
    {"id": "BUGSINPY_04_REQUESTS", "fn": preparar_requests_case, "tipo": "crash_repair"},
    {"id": "BUGSINPY_05_YTDL_SUB", "fn": preparar_youtubedl_case, "tipo": "crash_repair"},
    {"id": "BUGSINPY_06_AUTH_SYN", "fn": preparar_auth_syntax_case, "tipo": "crash_repair"},
    {"id": "CTRL_07_DOMAIN_LOGIC", "fn": preparar_control_logic_case, "tipo": "abstention_control"},
    {"id": "CTRL_08_EXC_CONTRACT", "fn": preparar_control_contract_case, "tipo": "crash_repair"},
]


def rodar_benchmark():
    print("=" * 92)
    print("🧪 BENCHMARK BUGSINPY CRASH-REPAIR: MEABugSurgeon v4.2 (100% ZERO-LLM EM PRODUÇÃO)")
    print("=" * 92)

    cirurgiao = MEABugSurgeon()
    latencias_reparo = []
    reparos_ok = 0
    total_reparo = 0
    controles_ok = 0
    total_controles = 0

    for caso in CASOS:
        cid = caso["id"]
        tipo = caso["tipo"]

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            caso["fn"](pasta)

            res = cirurgiao.curar_projeto_atomico(pasta, "test_suite.py", max_tentativas=15)

            if tipo == "crash_repair":
                total_reparo += 1
                if res.get("sucesso"):
                    reparos_ok += 1
                    latencias_reparo.append(res["ms"])
                    n_ops = len(res["historico"])
                    print(f"[{cid:<21}] ✅ CURADO   | {res['ms']:6.2f} ms | Cirurgias: {n_ops:<2} | Saida: {res['stdout']}")
                else:
                    print(f"[{cid:<21}] ❌ FALHOU   | Rollback: {res.get('rollback_executado')} | Erro: {res.get('erro', '')[:60]}")

            elif tipo == "abstention_control":
                total_controles += 1
                # Esperado: NÃO alucinar patch, retornar sucesso=False e executar rollback atômico!
                absteve_seguro = (not res.get("sucesso")) and res.get("rollback_executado")
                if absteve_seguro:
                    controles_ok += 1
                    print(f"[{cid:<21}] 🛡️ ABSTEVE  | Bug de lógica sem crash detectado -> Rollback atômico OK!")
                else:
                    print(f"[{cid:<21}] ⚠️ FALHA    | Tentou alterar regra de negócio indevidamente.")

    print("\n" + "=" * 92)
    print("📊 PLACAR OFICIAL DO BENCHMARK BUGSINPY-CRASH (ZERO-LLM)")
    print("=" * 92)
    taxa_rep = (reparos_ok / total_reparo) * 100
    taxa_ctrl = (controles_ok / total_controles) * 100
    print(f"🔧 Taxa de Crash Repair + Regressão (PASS_TO_PASS): {reparos_ok}/{total_reparo} ({taxa_rep:.1f}%)")
    print(f"🛡️ Taxa de Abstenção Segura em Bugs de Domínio:     {controles_ok}/{total_controles} ({taxa_ctrl:.1f}%)")
    if latencias_reparo:
        print(f"⚡ Latência Média por Reparo Multi-Bug:             {statistics.mean(latencias_reparo):.2f} ms")
        print(f"⚡ Tempo Total Somado (todos os projetos):          {sum(latencias_reparo):.2f} ms ({sum(latencias_reparo)/1000:.2f} s)")
    print("=" * 92)


if __name__ == "__main__":
    rodar_benchmark()