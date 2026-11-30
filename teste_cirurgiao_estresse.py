# -*- coding: utf-8 -*-
import tempfile
from pathlib import Path
from mea.ast_coder import MEABugSurgeon


def rodar_cenario(nome: str, arquivos: dict[str, str], cirurgiao: MEABugSurgeon):
    print("\n" + "=" * 85)
    print(f"🧪 {nome}")
    print("=" * 85)

    with tempfile.TemporaryDirectory(prefix="mea_stress_") as tmp:
        base = Path(tmp)
        for rel, conteudo in arquivos.items():
            alvo = base / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(conteudo, encoding="utf-8")

        res = cirurgiao.curar_projeto_atomico(base, "main.py", max_tentativas=15)
        print(
            f"Sucesso: {res.get('sucesso')} | Tentativas: {res.get('tentativas')} "
            f"| Tempo: {res.get('ms')} ms | Rollback: {res.get('rollback_executado')}"
        )
        if res.get("stdout"):
            print(f"Stdout: {res.get('stdout')}")
        for h in res.get("historico", []):
            print("  ->", h)

        if res.get("sucesso"):
            print("\n📄 Código final curado:")
            for arq in sorted(base.rglob("*.py")):
                print(f"--- {arq.relative_to(base)} ---")
                print(arq.read_text(encoding="utf-8").strip())


def main():
    cirurgiao = MEABugSurgeon()

    # 1. Sintaxe + Indentação + Parêntese aberto
    rodar_cenario(
        "CENÁRIO 1: Sintaxe Quebrada + Parêntese Aberto + Indentação",
        {
            "core/formatar.py": (
                "def saudar(nome)\n"
                "return f'Ola {nome}'\n"
            ),
            "main.py": (
                "from core.formatar import saudar\n"
                "if True\n"
                "    print(saudar('MEA'\n"
            ),
        },
        cirurgiao,
    )

    # 2. Imports ocultos (Path, uuid) + Métodos errados (json_dump, to_hex)
    rodar_cenario(
        "CENÁRIO 2: NameError (Path, uuid) + Métodos Errados (json_dump, to_hex)",
        {
            "utils/ids.py": (
                "def novo_id():\n"
                "    return str(uuid.uuid4())[:8]\n"
            ),
            "utils/disco.py": (
                "def nome_pasta():\n"
                "    return Path.cwd().name\n"
            ),
            "services/saida.py": (
                "import hashlib\n"
                "def gerar_pacote(uid, pasta):\n"
                "    h = hashlib.sha256(uid.encode()).to_hex()\n"
                "    return json.json_dump({'id': uid, 'pasta': pasta, 'h': h[:8]})\n"
            ),
            "main.py": (
                "from utils.ids import novo_id\n"
                "from utils.disco import nome_pasta\n"
                "from services.saida import gerar_pacote\n"
                "print(gerar_pacote(novo_id(), nome_pasta()))\n"
            ),
        },
        cirurgiao,
    )

    # 3. ZeroDivisionError + TypeError
    rodar_cenario(
        "CENÁRIO 3: ZeroDivisionError + TypeError ('10' + 5)",
        {
            "calc/operacoes.py": (
                "def dividir(a, b):\n"
                "    return a / b\n\n"
                "def somar_texto_num():\n"
                "    return '10' + 5\n"
            ),
            "main.py": (
                "from calc.operacoes import dividir, somar_texto_num\n"
                "print(dividir(100, 0), somar_texto_num())\n"
            ),
        },
        cirurgiao,
    )

    # 4. KeyError + IndexError
    rodar_cenario(
        "CENÁRIO 4: KeyError + IndexError",
        {
            "dados/acesso.py": (
                "def ler_dados():\n"
                "    cfg = {'status': 'ok'}\n"
                "    lista = [10, 20]\n"
                "    return cfg['versao'], lista[5]\n"
            ),
            "main.py": (
                "from dados.acesso import ler_dados\n"
                "print(ler_dados())\n"
            ),
        },
        cirurgiao,
    )

    # 5. Bugs Algorítmicos Simples com assert (1 operador trocado)
    rodar_cenario(
        "CENÁRIO 5: Bugs Algorítmicos Simples (+ vs *, < vs >) com assert",
        {
            "algos/matematica.py": (
                "def fatorial(n):\n"
                "    return 1 if n <= 1 else n + fatorial(n - 1)\n\n"
                "def maximo(a, b):\n"
                "    return a if a < b else b\n"
            ),
            "main.py": (
                "from algos.matematica import fatorial, maximo\n"
                "assert fatorial(5) == 120, f'fatorial deu {fatorial(5)}'\n"
                "assert maximo(10, 3) == 10, f'maximo deu {maximo(10, 3)}'\n"
                "print('ALGOS OK!')\n"
            ),
        },
        cirurgiao,
    )


if __name__ == "__main__":
    main()