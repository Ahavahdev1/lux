# -*- coding: utf-8 -*-
import tempfile
from pathlib import Path
from mea.ast_coder import MEABugSurgeon


def criar_projeto_1(base: Path):
    (base / "core").mkdir()
    (base / "utils").mkdir()
    (base / "services").mkdir()

    # Bug 1: usa math.sqrt sem import math
    (base / "core" / "matematica.py").write_text(
        "def calcular_raiz(n):\n"
        "    return math.sqrt(n)\n",
        encoding="utf-8",
    )

    # Bug 2 e 3: SyntaxError (falta ':'), falta import hashlib e usa .hex() em vez de .hexdigest()
    (base / "utils" / "crypto_helper.py").write_text(
        "def gerar_assinatura(texto)\n"
        "    return hashlib.sha256(texto.encode('utf-8')).hex()\n",
        encoding="utf-8",
    )

    # Bug 4: usa json.dumps sem import json
    (base / "services" / "pipeline.py").write_text(
        "from core.matematica import calcular_raiz\n"
        "from utils.crypto_helper import gerar_assinatura\n\n"
        "def executar_pipeline():\n"
        "    raiz = calcular_raiz(144)\n"
        "    assinatura = gerar_assinatura('MEA-2026')\n"
        "    return json.dumps({'raiz': raiz, 'hash': assinatura[:12]})\n",
        encoding="utf-8",
    )

    (base / "main.py").write_text(
        "from services.pipeline import executar_pipeline\n\n"
        "if __name__ == '__main__':\n"
        "    print(executar_pipeline())\n",
        encoding="utf-8",
    )


def criar_projeto_2_logica(base: Path):
    (base / "regras").mkdir()

    # Bug lógico puro de regra de negócio (soma em vez de aplicar desconto)
    (base / "regras" / "desconto.py").write_text(
        "def aplicar_desconto(valor, pct):\n"
        "    return valor + pct\n",
        encoding="utf-8",
    )

    (base / "main.py").write_text(
        "from regras.desconto import aplicar_desconto\n\n"
        "if __name__ == '__main__':\n"
        "    res = aplicar_desconto(100, 20)\n"
        "    assert res == 80, f'Esperado 80, veio {res}'\n"
        "    print('OK:', res)\n",
        encoding="utf-8",
    )


def main():
    cirurgiao = MEABugSurgeon()

    print("=" * 85)
    print("🧪 CENÁRIO 1: PROJETO MULTI-PASTA COM BUGS DE SINTAXE, IMPORTS E MÉTODO")
    print("=" * 85)
    with tempfile.TemporaryDirectory(prefix="mea_proj1_") as tmp1:
        p1 = Path(tmp1)
        criar_projeto_1(p1)
        res1 = cirurgiao.curar_projeto_atomico(p1, "main.py", max_tentativas=20)
        print(f"Sucesso: {res1.get('sucesso')} | Tentativas: {res1.get('tentativas')} | Tempo: {res1.get('ms')} ms")
        print(f"Rollback: {res1.get('rollback_executado')} | Stdout: {res1.get('stdout')}")
        print("Histórico de curas:")
        for h in res1.get("historico", []):
            print("  ->", h)
        if res1.get("sucesso"):
            print("\n📄 Arquivos após a cura:")
            for arq in sorted(p1.rglob("*.py")):
                print(f"--- {arq.relative_to(p1)} ---")
                print(arq.read_text(encoding="utf-8").strip())

    print("\n" + "=" * 85)
    print("🧪 CENÁRIO 2: BUG DE REGRA DE NEGÓCIO (ASSERT) + TESTE DE ROLLBACK")
    print("=" * 85)
    with tempfile.TemporaryDirectory(prefix="mea_proj2_") as tmp2:
        p2 = Path(tmp2)
        criar_projeto_2_logica(p2)
        orig_desconto = (p2 / "regras" / "desconto.py").read_text(encoding="utf-8")
        res2 = cirurgiao.curar_projeto_atomico(p2, "main.py", max_tentativas=10)
        depois_desconto = (p2 / "regras" / "desconto.py").read_text(encoding="utf-8")
        print(f"Sucesso: {res2.get('sucesso')} | Tentativas: {res2.get('tentativas')} | Tempo: {res2.get('ms')} ms")
        print(f"Rollback: {res2.get('rollback_executado')} | Revertidos: {res2.get('arquivos_revertidos')}")
        print(f"Arquivo original intacto após rollback? {orig_desconto == depois_desconto}")
        for h in res2.get("historico", []):
            print("  ->", h)


if __name__ == "__main__":
    main()