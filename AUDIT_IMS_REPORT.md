# Validacao Empirica COBOL + IMS DL/I -> Go (MEA)

```
  PASS: IMS-001 GNP nao vaza pro proximo cliente (sum=3500.50)
  PASS: IMS-002 GU+REPL atualizou Conta 102 para 3000.50
  PASS: IMS-003 Persistencia na arvore apos REPL = 4000.50
  PASS: IMS-004 Cliente 2 intacto = 9999.00
  PASS: IMS-005 Cliente inexistente retornou GE
  PASS: IMS-006 GN pre-ordem visitou 6 segmentos e fechou com GB
  PASS: IMS-007 DLET removeu neto TXNSEG (restam 5 segmentos)
RESULTS:  7 / 7  PASSED

=== LOG DE CHAMADAS DL/I ===
[TRACE DLI] op=ISRT ssa=[CUSTSEG] -> status="  " seg=CUSTSEG
[TRACE DLI] op=ISRT ssa=[CUSTSEG (CUSTID =1) ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=ISRT ssa=[CUSTSEG (CUSTID =1) ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=ISRT ssa=[CUSTSEG (CUSTID =1) ACCTSEG (ACCTID =102) TXNSEG] -> status="  " seg=TXNSEG
[TRACE DLI] op=ISRT ssa=[CUSTSEG] -> status="  " seg=CUSTSEG
[TRACE DLI] op=ISRT ssa=[CUSTSEG (CUSTID =2) ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID  =1)] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="GE" seg=
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID  =1) ACCTSEG (ACCTID  =102)] -> status="  " seg=ACCTSEG
[TRACE DLI] op=REPL ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID  =1)] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="GE" seg=
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID  =2)] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GNP  ssa=[ACCTSEG] -> status="GE" seg=
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID  =999)] -> status="GE" seg=
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID =1)] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=TXNSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="GB" seg=
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID =1) ACCTSEG (ACCTID =102) TXNSEG] -> status="  " seg=TXNSEG
[TRACE DLI] op=DLET ssa=[] -> status="  " seg=TXNSEG
[TRACE DLI] op=GU   ssa=[CUSTSEG (CUSTID =1)] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=CUSTSEG
[TRACE DLI] op=GN   ssa=[] -> status="  " seg=ACCTSEG
[TRACE DLI] op=GN   ssa=[] -> status="GB" seg=

=== ESTADO FINAL DA ARVORE HIERARQUICA (BANKDB) ===
[CUSTSEG key=1] [1 ALICE]
  [ACCTSEG key=101] [101 CH 100000]
  [ACCTSEG key=102] [102 SV 300050]
[CUSTSEG key=2] [2 BOB]
  [ACCTSEG key=201] [201 CH 999900]

```
