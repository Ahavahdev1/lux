
01  BANK-PCB.
    05  PCB-DBD-NAME        PIC X(8)  VALUE "BANKDB  ".
    05  PCB-SEG-LEVEL       PIC X(2)  VALUE "00".
    05  PCB-STATUS-CODE     PIC X(2)  VALUE "  ".
    05  PCB-PROC-OPTS       PIC X(4)  VALUE "A   ".
    05  PCB-SEG-NAME        PIC X(8)  VALUE SPACES.
    05  PCB-KEY-FB-LEN      PIC 9(4)  VALUE 0.
    05  PCB-NUM-SENS-SEGS   PIC 9(2)  VALUE 3.
    05  PCB-KEY-FB          PIC X(30) VALUE SPACES.
01  CUST-SEG-IO.
    05  CS-CUST-ID          PIC 9(10).
    05  CS-CUST-NAME        PIC X(30).
01  ACCT-SEG-IO.
    05  AS-ACCT-ID          PIC 9(10).
    05  AS-ACCT-TYPE        PIC X(2).
    05  AS-ACCT-BAL         PIC S9(13)V99.
01  TXN-SEG-IO.
    05  TS-TXN-ID           PIC 9(10).
    05  TS-TXN-AMT          PIC S9(13)V99.
