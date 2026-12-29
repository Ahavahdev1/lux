# Auditoria de Rastro (CALL + ISAM) — VAULT-CBS Go

## TEST-ACCTMGMT.cob

```
========================================
TEST SUITE: ACCTMGMT
========================================
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-001: OPEN checking=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-002: OPEN savings=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-003: OPEN unverif CIF=E0021
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-004: CLOS zero bal=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-005: CLOS pos balance=E0016
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-006: CLOS with holds=E0017
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-007: CHKD Luhn calc=2
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-008: CHKD valid digit=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-009: CHKD wrong digit=E0019
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-010: OPEN sets status=A
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-011: OPEN sets open date  date= 20261226
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-012: OPEN sets audit fields  created= 20261226
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-013: CLOS sets status/date  close= 20261226
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-014: OPEN valid product DDA1=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-015: OPEN invalid product=E0018
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-016: OPEN CD product CD06=E0000
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-017: CLOS pending DR=E0017
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-018: CLOS already closed=E0011
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-019: CLOS legal hold=E0035
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-020: OPEN MMA1 sub-type=MM
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-021: Invalid function=E0001
...
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-030: CLOS negative bal -> E0016
  [TRACE CALL] -> ACCTMGMT
  PASS:  AM-031: CLOS negative pending -> E0017
========================================
RESULTS:  31 / 31  PASSED
          0  FAILED
========================================
```

## TEST-FILEIO.cob

```
========================================
TEST SUITE: FILEIO - File I/O Gateway
========================================
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] OPEN      table=ACCT  key=0              status=00
  PASS:  FI-001: OPEN ACCT file
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] WRITE     table=ACCT  key=100000000001   status=00
  PASS:  FI-002: WRITE ACCT record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ      table=ACCT  key=100000000001   status=00
  PASS:  FI-003: READ ACCT record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ      table=ACCT  key=999999999999   status=23
  PASS:  FI-004: READ not found -> E0004
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ      table=ACCT  key=100000000001   status=00
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] REWRITE   table=ACCT  key=100000000001   status=00
  PASS:  FI-005: REWRITE ACCT record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ      table=ACCT  key=100000000001   status=00
  PASS:  FI-006: Verify rewritten data
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] WRITE     table=ACCT  key=200000000002   status=00
  PASS:  FI-007: WRITE second ACCT record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] START     table=ACCT  key=0              status=00
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ_NEXT table=ACCT  key=0              status=00
  PASS:  FI-008: START + NEXT sequential browse
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ_NEXT table=ACCT  key=0              status=00
  PASS:  FI-009: READ NEXT second record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ_NEXT table=ACCT  key=0              status=10
  PASS:  FI-010: READ NEXT past end -> E0004
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] READ      table=ACCT  key=200000000002   status=00
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] DELETE    table=ACCT  key=200000000002   status=00
  PASS:  FI-011: DELETE ACCT record
  [TRACE CALL] -> FILEIO0
  [TRACE ISAM] CLOSE     table=ACCT  key=200000000002   status=00
  PASS:  FI-012: CLOSE ACCT file
...
  [TRACE CALL] -> FILEIO0
  PASS:  FI-022: OPEN invalid file ID -> error  rc= E0003
  [TRACE CALL] -> FILEIO0
  PASS:  FI-023: Invalid function XXXX -> E0001
========================================
RESULTS:  23 / 23  PASSED
          0  FAILED
========================================
```

## TEST-BATCH-EOD.cob

```
========================================
TEST SUITE: BATCH-EOD Integration
========================================
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-001: EOD batch completes -> E0000
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-002: Batch status = C (complete)
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-003: EOD accrues interest  accrued= 1369863
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-004: Batch processed count = 1
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-005: Batch type = EOD
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> TXNPOST0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-006: EOD with interest payment  bal= 1004247
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-007: Batch date = input date
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-008: Closed acct skipped
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> INTCALC0
  [TRACE CALL] -> AUDTLOG0
...
  PASS:  BE-022: Escheated acct skipped
  [TRACE CALL] -> EODPROC0
  [TRACE CALL] -> GLPOST0
  PASS:  BE-023: Restricted acct skipped
========================================
RESULTS:  23 / 23  PASSED
          0  FAILED
========================================
```
