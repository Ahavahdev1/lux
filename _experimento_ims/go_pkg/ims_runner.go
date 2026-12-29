package main

import (
    "fmt"
    "strings"
)

var _ = fmt.Sprint
var _ = strings.TrimSpace

type Tst_WorkingStorage struct {
    WsTestCount int64
    WsPassCount int64
    WsFailCount int64
    DliIsrt string
    DliGu string
    DliGn string
    DliGnp string
    DliDlet string
    SsaCust string
    SsaCust1 string
    SsaCust2 string
    SsaAcct string
    SsaAcct102 string
    SsaTxn string
    WsOp string
    WsCustId int64
    WsAcctId int64
    WsDelta int64
    WsOutTot int64
    WsOutSt string
    WsGnCount int64
    BankPcb BankPcb
    CustSegIo CustSegIo
    AcctSegIo AcctSegIo
    TxnSegIo TxnSegIo
}


func Executar_TestIms() {
    var ws Tst_WorkingStorage
    ws.WsTestCount = 0
    ws.WsPassCount = 0
    ws.WsFailCount = 0
    ws.DliIsrt = "ISRT"
    ws.DliGu = "GU "
    ws.DliGn = "GN "
    ws.DliGnp = "GNP "
    ws.DliDlet = "DLET"
    ws.SsaCust = "CUSTSEG "
    ws.SsaCust1 = "CUSTSEG (CUSTID =1)"
    ws.SsaCust2 = "CUSTSEG (CUSTID =2)"
    ws.SsaAcct = "ACCTSEG "
    ws.SsaAcct102 = "ACCTSEG (ACCTID =102)"
    ws.SsaTxn = "TXNSEG "
    ws.WsGnCount = 0
    ws.BankPcb.PcbDbdName = "BANKDB "
    ws.BankPcb.PcbSegLevel = "00"
    ws.BankPcb.PcbStatusCode = " "
    ws.BankPcb.PcbProcOpts = "A "
    ws.BankPcb.PcbSegName = ""
    ws.BankPcb.PcbKeyFbLen = 0
    ws.BankPcb.PcbNumSensSegs = 3
    ws.BankPcb.PcbKeyFb = ""
    _ = ws
    var returnCode int64; _ = returnCode
    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_mainProgram func()
    _ = para_mainProgram
    para_mainProgram = func() {
        ws.CustSegIo.CsCustId = 1
        ws.CustSegIo.CsCustName = "ALICE"
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.CustSegIo, &ws.SsaCust)
        ws.AcctSegIo.AsAcctId = 101
        ws.AcctSegIo.AsAcctType = "CH"
        ws.AcctSegIo.AsAcctBal = 100000
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.AcctSegIo, &ws.SsaCust1, &ws.SsaAcct)
        ws.AcctSegIo.AsAcctId = 102
        ws.AcctSegIo.AsAcctType = "SV"
        ws.AcctSegIo.AsAcctBal = 250050
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.AcctSegIo, &ws.SsaCust1, &ws.SsaAcct)
        ws.TxnSegIo.TsTxnId = 9001
        ws.TxnSegIo.TsTxnAmt = 50000
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.TxnSegIo, &ws.SsaCust1, &ws.SsaAcct102, &ws.SsaTxn)
        ws.CustSegIo.CsCustId = 2
        ws.CustSegIo.CsCustName = "BOB"
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.CustSegIo, &ws.SsaCust)
        ws.AcctSegIo.AsAcctId = 201
        ws.AcctSegIo.AsAcctType = "CH"
        ws.AcctSegIo.AsAcctBal = 999900
        cobolCall("CBLTDLI", &ws.DliIsrt, &ws.BankPcb, &ws.AcctSegIo, &ws.SsaCust2, &ws.SsaAcct)
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.WsOp = "SUM "
        ws.WsCustId = 1
        cobolCall("IMSPOST0", &ws.WsOp, &ws.WsCustId, &ws.WsAcctId, &ws.WsDelta, &ws.WsOutTot, &ws.WsOutSt)
        if strings.TrimRight(ws.WsOutSt, " ") == strings.TrimRight("00", " ") && ws.WsOutTot == 350050 {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-001 GNP nao vaza pro proximo cliente (sum=3500.50)")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-001 got=", ws.WsOutTot, " st=", ws.WsOutSt)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.WsOp = "CRED"
        ws.WsCustId = 1
        ws.WsAcctId = 102
        ws.WsDelta = 50000
        cobolCall("IMSPOST0", &ws.WsOp, &ws.WsCustId, &ws.WsAcctId, &ws.WsDelta, &ws.WsOutTot, &ws.WsOutSt)
        if strings.TrimRight(ws.WsOutSt, " ") == strings.TrimRight("  ", " ") && ws.WsOutTot == 300050 {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-002 GU+REPL atualizou Conta 102 para 3000.50")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-002 got=", ws.WsOutTot, " st=", ws.WsOutSt)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.WsOp = "SUM "
        ws.WsCustId = 1
        cobolCall("IMSPOST0", &ws.WsOp, &ws.WsCustId, &ws.WsAcctId, &ws.WsDelta, &ws.WsOutTot, &ws.WsOutSt)
        if ws.WsOutTot == 400050 {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-003 Persistencia na arvore apos REPL = 4000.50")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-003 got=", ws.WsOutTot)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.WsOp = "SUM "
        ws.WsCustId = 2
        cobolCall("IMSPOST0", &ws.WsOp, &ws.WsCustId, &ws.WsAcctId, &ws.WsDelta, &ws.WsOutTot, &ws.WsOutSt)
        if ws.WsOutTot == 999900 {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-004 Cliente 2 intacto = 9999.00")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-004 got=", ws.WsOutTot)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.WsOp = "SUM "
        ws.WsCustId = 999
        cobolCall("IMSPOST0", &ws.WsOp, &ws.WsCustId, &ws.WsAcctId, &ws.WsDelta, &ws.WsOutTot, &ws.WsOutSt)
        if strings.TrimRight(ws.WsOutSt, " ") == strings.TrimRight("GE", " ") {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-005 Cliente inexistente retornou GE")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-005 st=", ws.WsOutSt)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        cobolCall("CBLTDLI", &ws.DliGu, &ws.BankPcb, &ws.CustSegIo, &ws.SsaCust1)
        ws.WsGnCount = 1
        for !(strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") != strings.TrimRight("  ", " ")) {
            cobolCall("CBLTDLI", &ws.DliGn, &ws.BankPcb, &ws.CustSegIo)
            if strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") == strings.TrimRight("  ", " ") {
                ws.WsGnCount = cToInt(cRatAdd(cRat(ws.WsGnCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            }
        }
        if ws.WsGnCount == 6 && strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") == strings.TrimRight("GB", " ") {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-006 GN pre-ordem visitou 6 segmentos e fechou com GB")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-006 count=", ws.WsGnCount, " st=", ws.BankPcb.PcbStatusCode)
        }
        ws.WsTestCount = cToInt(cRatAdd(cRat(ws.WsTestCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        cobolCall("CBLTDLI", &ws.DliGu, &ws.BankPcb, &ws.TxnSegIo, &ws.SsaCust1, &ws.SsaAcct102, &ws.SsaTxn)
        cobolCall("CBLTDLI", &ws.DliDlet, &ws.BankPcb, &ws.TxnSegIo)
        cobolCall("CBLTDLI", &ws.DliGu, &ws.BankPcb, &ws.CustSegIo, &ws.SsaCust1)
        ws.WsGnCount = 1
        for !(strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") != strings.TrimRight("  ", " ")) {
            cobolCall("CBLTDLI", &ws.DliGn, &ws.BankPcb, &ws.CustSegIo)
            if strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") == strings.TrimRight("  ", " ") {
                ws.WsGnCount = cToInt(cRatAdd(cRat(ws.WsGnCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            }
        }
        if ws.WsGnCount == 5 {
            ws.WsPassCount = cToInt(cRatAdd(cRat(ws.WsPassCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  PASS: IMS-007 DLET removeu neto TXNSEG (restam 5 segmentos)")
        } else {
            ws.WsFailCount = cToInt(cRatAdd(cRat(ws.WsFailCount, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
            fmt.Println("  FAIL: IMS-007 count=", ws.WsGnCount)
        }
        fmt.Println("RESULTS: ", ws.WsPassCount, "/", ws.WsTestCount, " PASSED")
        goback = true; return
    }
    para_mainProgram()
}

func main() {
    imsReset()
    Executar_TestIms()
    fmt.Println("\n=== LOG DE CHAMADAS DL/I ===")
    for _, l := range imsTraceLog { fmt.Println(l) }
    fmt.Println("\n=== ESTADO FINAL DA ARVORE HIERARQUICA (BANKDB) ===")
    fmt.Print(imsDumpTree("BANKDB"))
}
