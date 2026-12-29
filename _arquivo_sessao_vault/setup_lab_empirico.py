# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

lab_dir = Path("_experimento_aprendizado")
lab_dir.mkdir(exist_ok=True)

# 1. Cria o COBOL inédito: LUHNCHK0.cob
cob_src = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. LUHNCHK0.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-SUM              PIC 9(4) VALUE 0.
       01  WS-IDX              PIC 9(2).
       01  WS-DIGIT            PIC 9(1).
       01  WS-DOUBLED          PIC 9(2).
       LINKAGE SECTION.
       01  LS-CARD-NUM         PIC X(16).
       01  LS-IS-VALID         PIC X(1).
       01  LS-RESULT-CODE      PIC X(5).
       PROCEDURE DIVISION USING LS-CARD-NUM LS-IS-VALID LS-RESULT-CODE.
       MAIN-LOGIC.
           MOVE "N" TO LS-IS-VALID
           MOVE "E0000" TO LS-RESULT-CODE
           MOVE 0 TO WS-SUM
           PERFORM VARYING WS-IDX FROM 1 BY 1 UNTIL WS-IDX > 16
               MOVE FUNCTION NUMVAL(LS-CARD-NUM(WS-IDX:1)) TO WS-DIGIT
               IF FUNCTION MOD(WS-IDX, 2) = 1
                   COMPUTE WS-DOUBLED = WS-DIGIT * 2
                   IF WS-DOUBLED > 9
                       SUBTRACT 9 FROM WS-DOUBLED
                   END-IF
                   ADD WS-DOUBLED TO WS-SUM
               ELSE
                   ADD WS-DIGIT TO WS-SUM
               END-IF
           END-PERFORM
           IF FUNCTION MOD(WS-SUM, 10) = 0
               MOVE "Y" TO LS-IS-VALID
           ELSE
               MOVE "E0099" TO LS-RESULT-CODE
           END-IF
           GOBACK.
"""
(lab_dir / "LUHNCHK0.cob").write_text(cob_src, encoding="utf-8")

# 2. Cria a suíte de testes oficial em Go que o oráculo vai rodar
test_oracle = """package main

import (
    "fmt"
    "os"
)

func main() {
    cases := []struct {
        card   string
        valid  string
        expCode string
    }{
        {"4532015112830366", "Y", "E0000"}, // Visa Valido
        {"4532015112830367", "N", "E0099"}, // Digito corrompido
        {"5425233430109903", "Y", "E0000"}, // Master Valido
        {"5425233430109904", "N", "E0099"}, // Master Invalido
        {"4000000000000002", "Y", "E0000"}, // Valido
        {"4000000000000001", "N", "E0099"}, // Invalido
        {"4992739871600000", "Y", "E0000"}, // Valido
        {"4992739871600001", "N", "E0099"}, // Invalido
    }

    pass := 0
    for idx, c := range cases {
        var card string = c.card
        var isValid string
        var resCode string
        Executar_Luhnchk0(&card, &isValid, &resCode)
        if isValid == c.valid && resCode == c.expCode {
            pass++
        } else {
            fmt.Printf("FAIL case %d: card=%s got valid=%s code=%s expected valid=%s code=%s\\n", 
                idx+1, c.card, isValid, resCode, c.valid, c.expCode)
        }
    }
    fmt.Printf("ORACLE_RESULTS: %d/%d PASSED\\n", pass, len(cases))
    if pass < len(cases) {
        os.Exit(1)
    }
}
"""
(lab_dir / "oracle_test.go").write_text(test_oracle, encoding="utf-8")
print("[+] Laboratório de teste empírico criado em _experimento_aprendizado/ com sucesso!")
