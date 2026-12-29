       IDENTIFICATION DIVISION.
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
