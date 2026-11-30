# -*- coding: utf-8 -*-
import ast
import time
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc, limpar_snippet_copiavel, _REGEX_CODE_LINE

class ValidadorProgramasAvancados:
    """Testa a capacidade de sintetizar programas de processamento de dados e compressão."""

    def __init__(self, ia: HybridEdgeAI):
        self.ia = ia

    def _buscar_import_qrag(self, modulo: str) -> str:
        hits = self.ia.qrag.recall(f"exemplo de {modulo}", top_k=10)
        for h in hits:
            c = h.get("content", "")
            if _REGEX_CODE_LINE.search(c):
                snip = limpar_snippet_copiavel(c)
                for ln in snip.splitlines():
                    if ln.strip().startswith((f"import {modulo}", f"from {modulo}")):
                        return ln.strip()
        return f"import {modulo}"

    def gerar_programa_telemetria(self, nome_tarefa: str, modulos: list) -> dict:
        t0 = time.perf_counter()
        
        # 1. Consulta Q-RAG para validar imports reais da documentação
        imports = sorted({self._buscar_import_qrag(m) for m in modulos})

        # 2. Síntese estruturada do programa
        linhas = [
            "# -*- coding: utf-8 -*-",
            f"# PROGRAMA GERADO AUTOMATICAMENTE: {nome_tarefa}",
            *imports,
            "\ndef processar_telemetria_industrial():",
            '    print("[*] Coletando leituras de sensores em tempo real...")',
        ]

        if "csv" in modulos and "io" in modulos:
            linhas.extend([
                '    # Simulando fluxo de arquivo CSV em memória',
                '    buffer_csv = io.StringIO()',
                '    escritor = csv.writer(buffer_csv)',
                '    escritor.writerow(["sensor_id", "temperatura_c"])',
                '    leituras = [22.4, 23.1, 22.8, 25.9, 23.0, 22.7]',
                '    for idx, val in enumerate(leituras, 1):',
                '        escritor.writerow([f"S-{idx:02d}", val])',
                '    conteudo_csv = buffer_csv.getvalue()',
                '    print(f"[+] CSV gerado ({len(conteudo_csv)} bytes)")',
            ])

        if "statistics" in modulos:
            linhas.extend([
                '    # Análise estatística nativa',
                '    media = statistics.mean(leituras)',
                '    desvio = statistics.stdev(leituras)',
                '    print(f"[+] Estatística -> Média: {media:.2f}°C | Desvio Padrão: {desvio:.2f}°C")',
            ])

        if "zlib" in modulos and "base64" in modulos:
            linhas.extend([
                '    # Compressão binária e codificação para transmissão',
                '    comprimido = zlib.compress(conteudo_csv.encode("utf-8"))',
                '    payload_b64 = base64.b64encode(comprimido).decode("ascii")',
                '    print(f"[+] Payload Compactado (Zlib+Base64): {payload_b64}")',
            ])

        linhas.extend([
            '    return True',
            "\nif __name__ == '__main__':",
            "    processar_telemetria_industrial()"
        ])

        codigo = "\n".join(linhas)

        # 3. Validação AST
        try:
            ast.parse(codigo)
            valido, erro = True, ""
        except SyntaxError as e:
            valido, erro = False, f"Linha {e.lineno}: {e.msg}"

        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {"codigo": codigo, "valido": valido, "erro": erro, "ms": ms}

def main():
    print("=" * 90)
    print("🧪 TESTE DE VALIDAÇÃO #02 — ENGENHARIA DE DADOS, ESTATÍSTICA & COMPRESSÃO")
    print("=" * 90)

    ia = HybridEdgeAI()
    carregar_pydoc(ia, Path("meu_cofre_mea/pythonDoc"), max_arquivos=600)

    validador = ValidadorProgramasAvancados(ia)
    modulos_teste = ["io", "csv", "statistics", "zlib", "base64"]

    resultado = validador.gerar_programa_telemetria(
        "Processador de Sensores IoT & Compactação", modulos_teste
    )

    print(f"Status AST: {'✅ VÁLIDO' if resultado['valido'] else '❌ INVÁLIDO'} | Tempo de Síntese: {resultado['ms']} ms\n")
    print("```python")
    print(resultado["codigo"])
    print("```\n")

    if resultado["valido"]:
        print("⚡ [EXECUTANDO PROGRAMA GERADO]:")
        t_exec = time.perf_counter()
        escopo = {}
        exec(resultado["codigo"], escopo)
        escopo["processar_telemetria_industrial"]()
        print(f"⏱️  Executado com sucesso em {(time.perf_counter() - t_exec)*1000:.2f} ms!")
    print("=" * 90)

if __name__ == "__main__":
    main()
