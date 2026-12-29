# -*- coding: utf-8 -*-
import re
import subprocess
from pathlib import Path
from mea_vault_cobol import CobolToGoMotorMEA, RUNTIME_GO, to_go_ident
from mea_batch_suite import _with_imports

# 1) Injeta runtime IMS DL/I no RUNTIME_GO de mea_vault_cobol.py (100% aditivo, nao afeta VAULT-CBS)
p_mv = Path("mea_vault_cobol.py")
mv_txt = p_mv.read_text(encoding="utf-8")

DLI_RUNTIME = '''
// --- IMS DL/I Hierarchical DB Runtime (CBLTDLI) ---
type imsNode struct {
    segName  string
    key      string
    fields   []interface{}
    parent   *imsNode
    children []*imsNode
}
type imsPCBState struct {
    root         *imsNode
    cursor       *imsNode
    parentAnchor *imsNode
}
var imsDBMap = map[string]*imsPCBState{}
var imsTraceLog []string

func imsReset() {
    imsDBMap = map[string]*imsPCBState{}
    imsTraceLog = nil
}
func imsGetState(dbName string) *imsPCBState {
    st, ok := imsDBMap[dbName]
    if !ok {
        st = &imsPCBState{root: &imsNode{segName: "__ROOT__"}}
        imsDBMap[dbName] = st
    }
    return st
}
func imsNormKey(k string) string {
    s := strings.TrimSpace(k)
    if v, err := strconv.ParseInt(s, 10, 64); err == nil {
        return strconv.FormatInt(v, 10)
    }
    return s
}
func imsExtractFields(ptr interface{}) ([]interface{}, string) {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(ptr), &leaves)
    vals := make([]interface{}, len(leaves))
    for i, lv := range leaves {
        vals[i] = lv.Interface()
    }
    k := ""
    if len(vals) > 0 { k = imsNormKey(fmt.Sprint(vals[0])) }
    return vals, k
}
func imsWriteFields(ptr interface{}, vals []interface{}) {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(ptr), &leaves)
    for i := 0; i < len(leaves) && i < len(vals); i++ {
        if leaves[i].CanSet() {
            rv := reflect.ValueOf(vals[i])
            if rv.Type() == leaves[i].Type() {
                leaves[i].Set(rv)
            }
        }
    }
}
func imsParseSSA(raw string) (seg string, hasQual bool, qualVal string) {
    s := strings.TrimSpace(raw)
    if idx := strings.Index(s, "("); idx != -1 {
        seg = strings.TrimSpace(s[:idx])
        inner := s[idx+1:]
        if end := strings.Index(inner, ")"); end != -1 {
            inner = inner[:end]
        }
        if eq := strings.Index(inner, "="); eq != -1 {
            hasQual = true
            qualVal = imsNormKey(inner[eq+1:])
        }
        return
    }
    seg = strings.TrimSpace(strings.Split(s, " ")[0])
    return
}
func imsMatchNode(n *imsNode, seg string, hasQual bool, qualVal string) bool {
    if seg != "" && n.segName != seg { return false }
    if hasQual && n.key != qualVal { return false }
    return true
}
func imsFindChain(cur *imsNode, ssas []string) *imsNode {
    if len(ssas) == 0 { return cur }
    seg, hq, qv := imsParseSSA(ssas[0])
    for _, ch := range cur.children {
        if imsMatchNode(ch, seg, hq, qv) {
            if len(ssas) == 1 { return ch }
            if found := imsFindChain(ch, ssas[1:]); found != nil { return found }
        }
    }
    return nil
}
func imsPreOrder(n *imsNode, out *[]*imsNode) {
    for _, ch := range n.children {
        *out = append(*out, ch)
        imsPreOrder(ch, out)
    }
}
func imsIsDescendant(ancestor, node *imsNode) bool {
    for cur := node; cur != nil; cur = cur.parent {
        if cur == ancestor { return true }
    }
    return false
}
func imsDumpTree(dbName string) string {
    st := imsGetState(dbName)
    var sb strings.Builder
    var walk func(n *imsNode, depth int)
    walk = func(n *imsNode, depth int) {
        for _, ch := range n.children {
            sb.WriteString(fmt.Sprintf("%s[%s key=%s] %v\\n", strings.Repeat("  ", depth), ch.segName, ch.key, ch.fields))
            walk(ch, depth+1)
        }
    }
    walk(st.root, 0)
    return sb.String()
}
func cobolDliDispatch(args ...interface{}) {
    if len(args) < 3 { return }
    var fnRaw string
    imsWriteFields(&fnRaw, []interface{}{})
    var fnLeaves []reflect.Value
    collectLeafVals(reflect.ValueOf(args[0]), &fnLeaves)
    op := ""
    if len(fnLeaves) > 0 { op = strings.TrimSpace(fmt.Sprint(fnLeaves[0].Interface())) }

    var pcbLeaves []reflect.Value
    collectLeafVals(reflect.ValueOf(args[1]), &pcbLeaves)
    if len(pcbLeaves) < 5 { return }
    dbName := strings.TrimSpace(fmt.Sprint(pcbLeaves[0].Interface()))
    if dbName == "" { dbName = "BANKDB" }
    st := imsGetState(dbName)

    setPcb := func(lvl, status, seg string) {
        if pcbLeaves[1].CanSet() { pcbLeaves[1].SetString(lvl) }
        if pcbLeaves[2].CanSet() { pcbLeaves[2].SetString(status) }
        if pcbLeaves[4].CanSet() { pcbLeaves[4].SetString(seg) }
    }
    var ssas []string
    for _, a := range args[3:] {
        if a == nil { continue }
        var sl []reflect.Value
        collectLeafVals(reflect.ValueOf(a), &sl)
        if len(sl) > 0 {
            sv := strings.TrimSpace(fmt.Sprint(sl[0].Interface()))
            if sv != "" { ssas = append(ssas, sv) }
        }
    }
    ioPtr := args[2]
    statusOut := "  "
    segOut := ""

    switch op {
    case "ISRT":
        if len(ssas) == 0 { statusOut = "AJ"; break }
        parent := st.root
        if len(ssas) > 1 {
            parent = imsFindChain(st.root, ssas[:len(ssas)-1])
            if parent == nil { statusOut = "GE"; break }
        }
        seg, _, _ := imsParseSSA(ssas[len(ssas)-1])
        vals, key := imsExtractFields(ioPtr)
        dup := false
        for _, ch := range parent.children {
            if ch.segName == seg && ch.key == key { dup = true; break }
        }
        if dup { statusOut = "II"; break }
        nd := &imsNode{segName: seg, key: key, fields: vals, parent: parent}
        parent.children = append(parent.children, nd)
        st.cursor = nd
        if len(ssas) == 1 { st.parentAnchor = nd }
        segOut = seg
        setPcb(fmt.Sprintf("%02d", len(ssas)), "  ", segOut)

    case "GU":
        nd := imsFindChain(st.root, ssas)
        if nd == nil {
            st.cursor = nil
            statusOut = "GE"
            setPcb("00", "GE", "")
        } else {
            st.cursor = nd
            st.parentAnchor = nd
            imsWriteFields(ioPtr, nd.fields)
            segOut = nd.segName
            setPcb(fmt.Sprintf("%02d", len(ssas)), "  ", segOut)
        }

    case "GNP":
        if st.parentAnchor == nil { statusOut = "GP"; setPcb("00", "GP", ""); break }
        var list []*imsNode
        imsPreOrder(st.parentAnchor, &list)
        startIdx := 0
        if st.cursor != nil && st.cursor != st.parentAnchor && imsIsDescendant(st.parentAnchor, st.cursor) {
            for i, x := range list {
                if x == st.cursor { startIdx = i + 1; break }
            }
        }
        var seg string; var hq bool; var qv string
        if len(ssas) > 0 { seg, hq, qv = imsParseSSA(ssas[len(ssas)-1]) }
        var found *imsNode
        for i := startIdx; i < len(list); i++ {
            if imsMatchNode(list[i], seg, hq, qv) { found = list[i]; break }
        }
        if found == nil {
            statusOut = "GE"
            setPcb("00", "GE", "")
        } else {
            st.cursor = found // NAO sobrescreve parentAnchor!
            imsWriteFields(ioPtr, found.fields)
            segOut = found.segName
            setPcb("02", "  ", segOut)
        }

    case "GN":
        var list []*imsNode
        imsPreOrder(st.root, &list)
        startIdx := 0
        if st.cursor != nil {
            for i, x := range list {
                if x == st.cursor { startIdx = i + 1; break }
            }
        }
        var seg string; var hq bool; var qv string
        if len(ssas) > 0 { seg, hq, qv = imsParseSSA(ssas[len(ssas)-1]) }
        var found *imsNode
        for i := startIdx; i < len(list); i++ {
            if imsMatchNode(list[i], seg, hq, qv) { found = list[i]; break }
        }
        if found == nil {
            statusOut = "GB"
            setPcb("00", "GB", "")
        } else {
            st.cursor = found
            st.parentAnchor = found
            imsWriteFields(ioPtr, found.fields)
            segOut = found.segName
            setPcb("01", "  ", segOut)
        }

    case "REPL":
        if st.cursor == nil { statusOut = "DJ"; setPcb("00", "DJ", ""); break }
        vals, _ := imsExtractFields(ioPtr)
        st.cursor.fields = vals
        segOut = st.cursor.segName
        setPcb("02", "  ", segOut)

    case "DLET":
        if st.cursor == nil || st.cursor.parent == nil { statusOut = "DJ"; setPcb("00", "DJ", ""); break }
        par := st.cursor.parent
        for i, ch := range par.children {
            if ch == st.cursor {
                par.children = append(par.children[:i], par.children[i+1:]...)
                break
            }
        }
        segOut = st.cursor.segName
        st.cursor = nil
        setPcb("02", "  ", segOut)
    }
    imsTraceLog = append(imsTraceLog, fmt.Sprintf("[TRACE DLI] op=%-4s ssa=%v -> status=%q seg=%s", op, ssas, statusOut, segOut))
}
func init() { cobolRegister("CBLTDLI", cobolDliDispatch) }
'''

if "cobolDliDispatch" not in mv_txt:
    mv_txt = mv_txt.replace("func cobolCall(mod string, args ...interface{}) {", DLI_RUNTIME + "\nfunc cobolCall(mod string, args ...interface{}) {", 1)
    p_mv.write_text(mv_txt, encoding="utf-8")
    print("[+] Runtime IMS DL/I (CBLTDLI) acoplado em mea_vault_cobol.py!")

# 2) Cria laboratorio _experimento_ims/ com COBOL real + IMS DL/I
ims_dir = Path("_experimento_ims")
ims_dir.mkdir(exist_ok=True)
(ims_dir / "copybooks").mkdir(exist_ok=True)

# Copybook do PCB IMS + Segmentos hierarquicos
(ims_dir / "copybooks/CPYIMS.cpy").write_text("""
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
""", encoding="utf-8")

# Programa COBOL real usando CBLTDLI (calcula soma de contas de um cliente via GU + GNP e aplica credito via REPL)
(ims_dir / "IMSPOST0.cob").write_text("""
IDENTIFICATION DIVISION.
PROGRAM-ID. IMSPOST0.
DATA DIVISION.
WORKING-STORAGE SECTION.
01  DLI-GU                  PIC X(4) VALUE "GU  ".
01  DLI-GNP                 PIC X(4) VALUE "GNP ".
01  DLI-REPL                PIC X(4) VALUE "REPL".
01  SSA-CUST-QUAL           PIC X(40).
01  SSA-ACCT-UNQUAL         PIC X(9)  VALUE "ACCTSEG  ".
01  SSA-ACCT-QUAL           PIC X(40).
01  WS-TOTAL-BAL            PIC S9(13)V99 VALUE 0.
COPY CPYIMS.
LINKAGE SECTION.
01  LS-OP                   PIC X(4).
01  LS-CUST-ID              PIC 9(10).
01  LS-ACCT-ID              PIC 9(10).
01  LS-DELTA-AMT            PIC S9(13)V99.
01  LS-OUT-TOTAL            PIC S9(13)V99.
01  LS-OUT-STATUS           PIC X(2).
PROCEDURE DIVISION USING LS-OP LS-CUST-ID LS-ACCT-ID LS-DELTA-AMT LS-OUT-TOTAL LS-OUT-STATUS.
MAIN-LOGIC.
    MOVE "00" TO LS-OUT-STATUS
    MOVE 0 TO LS-OUT-TOTAL
    EVALUATE LS-OP
        WHEN "SUM "
            PERFORM DO-SUM-CUST
        WHEN "CRED"
            PERFORM DO-CREDIT-ACCT
        WHEN OTHER
            MOVE "99" TO LS-OUT-STATUS
    END-EVALUATE
    GOBACK.
DO-SUM-CUST.
    MOVE 0 TO WS-TOTAL-BAL
    STRING "CUSTSEG (CUSTID  =" LS-CUST-ID ")" DELIMITED BY SIZE INTO SSA-CUST-QUAL
    CALL "CBLTDLI" USING DLI-GU BANK-PCB CUST-SEG-IO SSA-CUST-QUAL
    IF PCB-STATUS-CODE NOT = "  "
        MOVE PCB-STATUS-CODE TO LS-OUT-STATUS
        EXIT PARAGRAPH
    END-IF
    PERFORM UNTIL PCB-STATUS-CODE NOT = "  "
        CALL "CBLTDLI" USING DLI-GNP BANK-PCB ACCT-SEG-IO SSA-ACCT-UNQUAL
        IF PCB-STATUS-CODE = "  "
            ADD AS-ACCT-BAL TO WS-TOTAL-BAL
        END-IF
    END-PERFORM
    MOVE WS-TOTAL-BAL TO LS-OUT-TOTAL
    MOVE "00" TO LS-OUT-STATUS.
DO-CREDIT-ACCT.
    STRING "CUSTSEG (CUSTID  =" LS-CUST-ID ")" DELIMITED BY SIZE INTO SSA-CUST-QUAL
    STRING "ACCTSEG (ACCTID  =" LS-ACCT-ID ")" DELIMITED BY SIZE INTO SSA-ACCT-QUAL
    CALL "CBLTDLI" USING DLI-GU BANK-PCB ACCT-SEG-IO SSA-CUST-QUAL SSA-ACCT-QUAL
    IF PCB-STATUS-CODE NOT = "  "
        MOVE PCB-STATUS-CODE TO LS-OUT-STATUS
        EXIT PARAGRAPH
    END-IF
    ADD LS-DELTA-AMT TO AS-ACCT-BAL
    CALL "CBLTDLI" USING DLI-REPL BANK-PCB ACCT-SEG-IO
    MOVE PCB-STATUS-CODE TO LS-OUT-STATUS
    MOVE AS-ACCT-BAL TO LS-OUT-TOTAL.
""", encoding="utf-8")

# Suite de Testes COBOL IMS (popula arvore via ISRT, testa GU/GNP/GN/REPL/DLET + fronteira entre clientes)
(ims_dir / "TEST-IMS.cob").write_text("""
IDENTIFICATION DIVISION.
PROGRAM-ID. TEST-IMS.
DATA DIVISION.
WORKING-STORAGE SECTION.
01  WS-TEST-COUNT           PIC 9(3) VALUE 0.
01  WS-PASS-COUNT           PIC 9(3) VALUE 0.
01  WS-FAIL-COUNT           PIC 9(3) VALUE 0.
01  DLI-ISRT                PIC X(4) VALUE "ISRT".
01  DLI-GU                  PIC X(4) VALUE "GU  ".
01  DLI-GN                  PIC X(4) VALUE "GN  ".
01  DLI-GNP                 PIC X(4) VALUE "GNP ".
01  DLI-DLET                PIC X(4) VALUE "DLET".
01  SSA-CUST                PIC X(9) VALUE "CUSTSEG  ".
01  SSA-CUST1               PIC X(40) VALUE "CUSTSEG (CUSTID  =1)".
01  SSA-CUST2               PIC X(40) VALUE "CUSTSEG (CUSTID  =2)".
01  SSA-ACCT                PIC X(9) VALUE "ACCTSEG  ".
01  SSA-ACCT102             PIC X(40) VALUE "ACCTSEG (ACCTID  =102)".
01  SSA-TXN                 PIC X(9) VALUE "TXNSEG   ".
01  WS-OP                   PIC X(4).
01  WS-CUST-ID              PIC 9(10).
01  WS-ACCT-ID              PIC 9(10).
01  WS-DELTA                PIC S9(13)V99.
01  WS-OUT-TOT              PIC S9(13)V99.
01  WS-OUT-ST               PIC X(2).
01  WS-GN-COUNT             PIC 9(3) VALUE 0.
COPY CPYIMS.
PROCEDURE DIVISION.
MAIN-PROGRAM.
    *> 1) Popula arvore hierarquica: Cliente 1 (2 contas + 1 txn) e Cliente 2 (1 conta)
    MOVE 1 TO CS-CUST-ID
    MOVE "ALICE" TO CS-CUST-NAME
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB CUST-SEG-IO SSA-CUST

    MOVE 101 TO AS-ACCT-ID
    MOVE "CH" TO AS-ACCT-TYPE
    MOVE 1000.00 TO AS-ACCT-BAL
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB ACCT-SEG-IO SSA-CUST1 SSA-ACCT

    MOVE 102 TO AS-ACCT-ID
    MOVE "SV" TO AS-ACCT-TYPE
    MOVE 2500.50 TO AS-ACCT-BAL
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB ACCT-SEG-IO SSA-CUST1 SSA-ACCT

    MOVE 9001 TO TS-TXN-ID
    MOVE 500.00 TO TS-TXN-AMT
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB TXN-SEG-IO SSA-CUST1 SSA-ACCT102 SSA-TXN

    MOVE 2 TO CS-CUST-ID
    MOVE "BOB" TO CS-CUST-NAME
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB CUST-SEG-IO SSA-CUST

    MOVE 201 TO AS-ACCT-ID
    MOVE "CH" TO AS-ACCT-TYPE
    MOVE 9999.00 TO AS-ACCT-BAL
    CALL "CBLTDLI" USING DLI-ISRT BANK-PCB ACCT-SEG-IO SSA-CUST2 SSA-ACCT

    *> TEST 1: GNP no Cliente 1 deve somar 1000.00 + 2500.50 = 3500.50 SEM vazar pro Bob (9999.00)!
    ADD 1 TO WS-TEST-COUNT
    MOVE "SUM " TO WS-OP
    MOVE 1 TO WS-CUST-ID
    CALL "IMSPOST0" USING WS-OP WS-CUST-ID WS-ACCT-ID WS-DELTA WS-OUT-TOT WS-OUT-ST
    IF WS-OUT-ST = "00" AND WS-OUT-TOT = 3500.50
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-001 GNP nao vaza pro proximo cliente (sum=3500.50)"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-001 got=" WS-OUT-TOT " st=" WS-OUT-ST
    END-IF

    *> TEST 2: GU Cliente 1 Conta 102 + REPL +500.00 -> deve virar 3000.50 na arvore
    ADD 1 TO WS-TEST-COUNT
    MOVE "CRED" TO WS-OP
    MOVE 1 TO WS-CUST-ID
    MOVE 102 TO WS-ACCT-ID
    MOVE 500.00 TO WS-DELTA
    CALL "IMSPOST0" USING WS-OP WS-CUST-ID WS-ACCT-ID WS-DELTA WS-OUT-TOT WS-OUT-ST
    IF WS-OUT-ST = "  " AND WS-OUT-TOT = 3000.50
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-002 GU+REPL atualizou Conta 102 para 3000.50"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-002 got=" WS-OUT-TOT " st=" WS-OUT-ST
    END-IF

    *> TEST 3: Soma do Cliente 1 apos REPL deve refletir 4000.50
    ADD 1 TO WS-TEST-COUNT
    MOVE "SUM " TO WS-OP
    MOVE 1 TO WS-CUST-ID
    CALL "IMSPOST0" USING WS-OP WS-CUST-ID WS-ACCT-ID WS-DELTA WS-OUT-TOT WS-OUT-ST
    IF WS-OUT-TOT = 4000.50
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-003 Persistencia na arvore apos REPL = 4000.50"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-003 got=" WS-OUT-TOT
    END-IF

    *> TEST 4: Cliente 2 isolado continua intacto (9999.00)
    ADD 1 TO WS-TEST-COUNT
    MOVE "SUM " TO WS-OP
    MOVE 2 TO WS-CUST-ID
    CALL "IMSPOST0" USING WS-OP WS-CUST-ID WS-ACCT-ID WS-DELTA WS-OUT-TOT WS-OUT-ST
    IF WS-OUT-TOT = 9999.00
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-004 Cliente 2 intacto = 9999.00"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-004 got=" WS-OUT-TOT
    END-IF

    *> TEST 5: Cliente inexistente deve retornar GE
    ADD 1 TO WS-TEST-COUNT
    MOVE "SUM " TO WS-OP
    MOVE 999 TO WS-CUST-ID
    CALL "IMSPOST0" USING WS-OP WS-CUST-ID WS-ACCT-ID WS-DELTA WS-OUT-TOT WS-OUT-ST
    IF WS-OUT-ST = "GE"
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-005 Cliente inexistente retornou GE"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-005 st=" WS-OUT-ST
    END-IF

    *> TEST 6: GN pre-order traversal deve visitar todos os 6 nos (2 cust + 3 acct + 1 txn) e encerrar com GB
    ADD 1 TO WS-TEST-COUNT
    CALL "CBLTDLI" USING DLI-GU BANK-PCB CUST-SEG-IO SSA-CUST1
    MOVE 1 TO WS-GN-COUNT
    PERFORM UNTIL PCB-STATUS-CODE NOT = "  "
        CALL "CBLTDLI" USING DLI-GN BANK-PCB CUST-SEG-IO
        IF PCB-STATUS-CODE = "  "
            ADD 1 TO WS-GN-COUNT
        END-IF
    END-PERFORM
    IF WS-GN-COUNT = 6 AND PCB-STATUS-CODE = "GB"
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-006 GN pre-ordem visitou 6 segmentos e fechou com GB"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-006 count=" WS-GN-COUNT " st=" PCB-STATUS-CODE
    END-IF

    *> TEST 7: DLET no neto (TXN 9001) remove da arvore e GN cai para 5 segmentos
    ADD 1 TO WS-TEST-COUNT
    CALL "CBLTDLI" USING DLI-GU BANK-PCB TXN-SEG-IO SSA-CUST1 SSA-ACCT102 SSA-TXN
    CALL "CBLTDLI" USING DLI-DLET BANK-PCB TXN-SEG-IO
    CALL "CBLTDLI" USING DLI-GU BANK-PCB CUST-SEG-IO SSA-CUST1
    MOVE 1 TO WS-GN-COUNT
    PERFORM UNTIL PCB-STATUS-CODE NOT = "  "
        CALL "CBLTDLI" USING DLI-GN BANK-PCB CUST-SEG-IO
        IF PCB-STATUS-CODE = "  "
            ADD 1 TO WS-GN-COUNT
        END-IF
    END-PERFORM
    IF WS-GN-COUNT = 5
        ADD 1 TO WS-PASS-COUNT
        DISPLAY "  PASS: IMS-007 DLET removeu neto TXNSEG (restam 5 segmentos)"
    ELSE
        ADD 1 TO WS-FAIL-COUNT
        DISPLAY "  FAIL: IMS-007 count=" WS-GN-COUNT
    END-IF

    DISPLAY "RESULTS: " WS-PASS-COUNT "/" WS-TEST-COUNT " PASSED"
    STOP RUN.
""", encoding="utf-8")

# 3) Transpila IMSPOST0.cob e TEST-IMS.cob usando o PROPRIO CobolToGoMotorMEA!
from mea_vault_cobol import RUNTIME_GO as RT_UPDATED
motor = CobolToGoMotorMEA(ims_dir / "copybooks")
shared_structs, shared_names, dummy = [], set(), {}
for cpy in sorted((ims_dir / "copybooks").glob("*.cpy")):
    txt = motor.expand_copies(motor.strip_comments(cpy.read_text(encoding="utf-8")))
    for it in motor.parse_data_items(txt):
        if it.children and it.go_name not in shared_names:
            motor.emit_structs([it], shared_structs, dummy, shared_names, root_var="tmp")

pkg = ims_dir / "go_pkg"
pkg.mkdir(exist_ok=True)
(pkg / "go.mod").write_text("module imsexp\n\ngo 1.21\n", encoding="utf-8")
(pkg / "runtime_cobol.go").write_text(RT_UPDATED, encoding="utf-8")
(pkg / "types_shared.go").write_text("package main\n\n" + "\n\n".join(shared_structs) + "\n", encoding="utf-8")

info_mod = motor._build_module_ast(ims_dir / "IMSPOST0.cob", shared_struct_names=shared_names, mod_prefix="Imspost0_")
(pkg / "mod_imspost0.go").write_text(_with_imports("\n\n".join(info_mod["structs"]) + "\n\n" + info_mod["func_src"]), encoding="utf-8")

# Registry de IMSPOST0
p_types = info_mod["param_types"]
reg = ['package main', 'func init() {', '    cobolRegister("IMSPOST0", func(args ...interface{}) {']
cargs = []
for idx, pt in enumerate(p_types):
    reg.append(f"        var p{idx} {pt}")
    reg.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(args[{idx}], &p{idx}) }}")
    cargs.append(f"&p{idx}")
reg.append(f"        {info_mod['fn_name']}({', '.join(cargs)})")
for idx in range(len(p_types)):
    reg.append(f"        if len(args) > {idx} && args[{idx}] != nil {{ cobolCopyStruct(&p{idx}, args[{idx}]) }}")
reg.extend(['    })', '}'])
(pkg / "registry.go").write_text("\n".join(reg) + "\n", encoding="utf-8")

info_t = motor._build_module_ast(ims_dir / "TEST-IMS.cob", shared_struct_names=shared_names, mod_prefix="Tst_")
main_src = _with_imports(
    "\n\n".join(info_t["structs"]) + "\n\n" + info_t["func_src"]
    + f'\n\nfunc main() {{\n    imsReset()\n    {info_t["fn_name"]}()\n    fmt.Println("\\n=== LOG DE CHAMADAS DL/I ===")\n    for _, l := range imsTraceLog {{ fmt.Println(l) }}\n    fmt.Println("\\n=== ESTADO FINAL DA ARVORE HIERARQUICA (BANKDB) ===")\n    fmt.Print(imsDumpTree("BANKDB"))\n}}'
)
(pkg / "ims_runner.go").write_text(main_src, encoding="utf-8")

r = subprocess.run(["go", "run", "."], cwd=str(pkg), capture_output=True, text=True, timeout=15)
out = r.stdout + r.stderr
print(out)
Path("AUDIT_IMS_REPORT.md").write_text("# Validacao Empirica COBOL + IMS DL/I -> Go (MEA)\n\n```\n" + out + "\n```\n", encoding="utf-8")
