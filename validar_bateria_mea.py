# -*- coding: utf-8 -*-
"""
SUITE DE VALIDAÇÃO AUTOMATIZADA MEA v14.8 (SOMENTE LEITURA)
Testa múltiplos domínios contra o servidor ativo em http://127.0.0.1:8002/api/mea
"""
import json
import time
import urllib.error
import urllib.request

URL_API = "http://127.0.0.1:8002/api/mea"

BATERIA_TESTES = [
    # (Categoria, Pergunta, Espera AST?)
    ("IDENTIDADE", "quem é bruno?", False),
    ("HEBRAICO", "shalom", False),
    ("HEBRAICO_PURO", "אמת", False),
    ("FILOSOFIA", "o que é a luz?", False),
    ("CONVERSACAO", "olá, vamos conversar sobre sabedoria?", False),
    ("ARQUITETURA_1", "como funciona o firewall em qrag.py?", True),
    ("ARQUITETURA_2", "como funciona o firewall em qrag.py e l7_guardian.py?", True),
    ("DEPENDENCIAS", "como resolver dependencias entre sync_cofre e qrag_1m?", True),
    ("KERNEL_AST", "como funciona o notebook_kernel.py?", True),
    ("API_DUALIDADE", "como funciona a api json?", True),
    ("SEGURANCA_AST", "quais os riscos em code_intel.py?", True),
    ("FORA_COFRE", "qual a receita de bolo de chocolate?", False),
]

def testar_pergunta(idx: int, cat: str, pergunta: str, espera_ast: bool) -> dict:
    payload = json.dumps({"query": pergunta, "session_id": f"suite_{idx}"}).encode("utf-8")
    req = urllib.request.Request(
        URL_API,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST"
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    http_ms = round((time.perf_counter() - t0) * 1000, 2)

    answer = data.get("answer", "")
    source = data.get("source", "")
    sintese = answer.split("\n\n")[0].strip()
    tem_ast = "[RAIO-X AST" in answer

    falhas = []
    if not sintese:
        falhas.append("Síntese vazia")
    if espera_ast and not tem_ast:
        falhas.append("Esperava Raio-X AST mas não gerou")
    if not espera_ast and tem_ast:
        falhas.append("Gerou AST em pergunta não-técnica")
    if ".bak" in source.lower() or "2111" in source:
        falhas.append(f"Fonte suja detectada: {source}")

    # Verifica se não há módulos duplicados no Raio-X AST
    for line in answer.splitlines():
        if line.startswith("• Módulos inspecionados:"):
            mods = [m.strip() for m in line.split(":", 1)[1].split(",")]
            if len(mods) != len(set(mods)):
                falhas.append(f"Módulos duplicados no AST: {mods}")

    return {
        "ok": len(falhas) == 0,
        "falhas": falhas,
        "cat": cat,
        "pergunta": pergunta,
        "sintese": sintese,
        "tem_ast": tem_ast,
        "score": data.get("score", 0),
        "g": data.get("gematria", 0),
        "r": data.get("root", 0),
        "motor_ms": data.get("ms", 0),
        "http_ms": http_ms,
        "anchor": data.get("qrag_anchor", "-"),
        "source": source,
    }

def main():
    print("=" * 78)
    print("🧪 BATERIA DE VALIDAÇÃO MEA v14.8 (12 CENÁRIOS VIA API HTTP)")
    print("=" * 78)

    resultados = []
    t_suite0 = time.perf_counter()

    for idx, (cat, q, espera_ast) in enumerate(BATERIA_TESTES, 1):
        try:
            res = testar_pergunta(idx, cat, q, espera_ast)
            resultados.append(res)
            status_ico = "✅ PASS" if res["ok"] else "❌ FAIL"
            ast_tag = " [AST+]" if res["tem_ast"] else " [WAVE]"
            print(f"[{idx:02d}] {status_ico} | {cat:<14} | {res['motor_ms']:>5.2f}ms | {res['score']:>5.1f}% | G={res['g']:<4} R={res['r']}{ast_tag}")
            print(f"     Pergunta : {res['pergunta']}")
            print(f"     Síntese  : {res['sintese']}  (Âncora: {res['anchor']})")
            print(f"     Fontes   : {res['source']}")
            if res["falhas"]:
                print(f"     ⚠ FALHAS : {', '.join(res['falhas'])}")
            print("-" * 78)
        except urllib.error.URLError:
            print("❌ ERRO: Servidor não está respondendo em http://127.0.0.1:8002.")
            print("   Inicie 'python mea_vault_app.py' em outro terminal antes de rodar esta bateria.")
            return
        except Exception as e:
            print(f"[{idx:02d}] ❌ ERRO INESPERADO em '{q}': {e}")

    tot_s = time.perf_counter() - t_suite0
    passou = sum(1 for r in resultados if r["ok"])
    total = len(resultados)
    avg_motor = sum(r["motor_ms"] for r in resultados) / (total or 1)
    max_motor = max((r["motor_ms"] for r in resultados), default=0)
    qps = total / tot_s if tot_s > 0 else 0

    print("\n" + "=" * 78)
    print(f"📊 RESUMO DA BATERIA: {passou}/{total} APROVADOS")
    print(f"⚡ Latência Média Motor : {avg_motor:.2f} ms (Máxima: {max_motor:.2f} ms)")
    print(f"🚀 Vazão Real (HTTP)    : {qps:.1f} perguntas/segundo (Tempo total: {tot_s:.2f}s)")
    print("=" * 78)

if __name__ == "__main__":
    main()