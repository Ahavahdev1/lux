# -*- coding: utf-8 -*-
import time
from Chat_MEA_v8 import AssistenteMEASoberanoV6

TESTES = {
    "python": 'print("PYTHON_OK:", 2 + 2)',
    "js": 'console.log("JS_OK: " + (2 + 2));',
    "ruby": 'puts "RUBY_OK: #{2 + 2}"',
    "go": (
        'package main\n'
        'import "fmt"\n'
        'func main() {\n'
        '    fmt.Println("GO_OK:", 2+2)\n'
        '}\n'
    ),
    "cobol": (
        '       IDENTIFICATION DIVISION.\n'
        '       PROGRAM-ID. TESTMEA.\n'
        '       PROCEDURE DIVISION.\n'
        '           DISPLAY "COBOL_OK: 4".\n'
        '           STOP RUN.\n'
    ),
}

def main():
    print("=" * 70)
    print("AUDITORIA POLIGLOTA DIRETA — Chat_MEA_v8._executar_em_sandbox_dinamico")
    print("=" * 70)

    for lang, codigo in TESTES.items():
        t0 = time.perf_counter()
        ok, saida = AssistenteMEASoberanoV6._executar_em_sandbox_dinamico(None, codigo, lang)
        ms = (time.perf_counter() - t0) * 1000.0
        status = "PASSOU" if ok else "INDISPONIVEL/ERRO"
        print(f"[{lang.upper():6}] {status:18} | {ms:7.1f} ms | Saida: {saida!r}")

if __name__ == "__main__":
    main()