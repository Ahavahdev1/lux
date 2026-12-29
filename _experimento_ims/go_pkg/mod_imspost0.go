package main

import (
    "fmt"
    "strings"
)

var _ = fmt.Sprint
var _ = strings.TrimSpace

type Imspost0_WorkingStorage struct {
    DliGu string
    DliGnp string
    DliRepl string
    SsaCustQual string
    SsaAcctUnqual string
    SsaAcctQual string
    WsTotalBal int64
    BankPcb BankPcb
    CustSegIo CustSegIo
    AcctSegIo AcctSegIo
    TxnSegIo TxnSegIo
}

var ws_Imspost0 Imspost0_WorkingStorage
var wsInit_Imspost0 bool
func init() { cobolRegisterReset(func() { ws_Imspost0 = Imspost0_WorkingStorage{}; wsInit_Imspost0 = false }) }
func Executar_Imspost0(lsOp *string, lsCustId *int64, lsAcctId *int64, lsDeltaAmt *int64, lsOutTotal *int64, lsOutStatus *string) {
    if !wsInit_Imspost0 {
        wsInit_Imspost0 = true
        ws := &ws_Imspost0
        ws.DliGu = "GU "
        ws.DliGnp = "GNP "
        ws.DliRepl = "REPL"
        ws.SsaAcctUnqual = "ACCTSEG "
        ws.WsTotalBal = 0
        ws.BankPcb.PcbDbdName = "BANKDB "
        ws.BankPcb.PcbSegLevel = "00"
        ws.BankPcb.PcbStatusCode = " "
        ws.BankPcb.PcbProcOpts = "A "
        ws.BankPcb.PcbSegName = ""
        ws.BankPcb.PcbKeyFbLen = 0
        ws.BankPcb.PcbNumSensSegs = 3
        ws.BankPcb.PcbKeyFb = ""
        _ = ws
    }
    ws := &ws_Imspost0
    _ = ws
    var returnCode int64; _ = returnCode
    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_mainLogic, para_doSumCust, para_doCreditAcct func()
    _ = para_mainLogic
    _ = para_doSumCust
    _ = para_doCreditAcct
    para_mainLogic = func() {
        (*lsOutStatus) = "00"
        (*lsOutTotal) = 0
        switch (*lsOp) {
        case "SUM ":
            para_doSumCust()
            if goback { return }
        case "CRED":
            para_doCreditAcct()
            if goback { return }
        default:
            (*lsOutStatus) = "99"
        }
        goback = true; return
    }
    para_doSumCust = func() {
        ws.WsTotalBal = 0
        ws.SsaCustQual = "CUSTSEG (CUSTID  =" + fmt.Sprint((*lsCustId)) + ")"
        cobolCall("CBLTDLI", &ws.DliGu, &ws.BankPcb, &ws.CustSegIo, &ws.SsaCustQual)
        if strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") != strings.TrimRight("  ", " ") {
            (*lsOutStatus) = ws.BankPcb.PcbStatusCode
            return
        }
        for !(strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") != strings.TrimRight("  ", " ")) {
            cobolCall("CBLTDLI", &ws.DliGnp, &ws.BankPcb, &ws.AcctSegIo, &ws.SsaAcctUnqual)
            if strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") == strings.TrimRight("  ", " ") {
                ws.WsTotalBal = cToInt(cRatAdd(cRat(ws.WsTotalBal, 2), cRat(ws.AcctSegIo.AsAcctBal, 2)), 2, false, 999999999999999, &cobolSizeErr)
            }
        }
        (*lsOutTotal) = ws.WsTotalBal
        (*lsOutStatus) = "00"
    }
    para_doCreditAcct = func() {
        ws.SsaCustQual = "CUSTSEG (CUSTID  =" + fmt.Sprint((*lsCustId)) + ")"
        ws.SsaAcctQual = "ACCTSEG (ACCTID  =" + fmt.Sprint((*lsAcctId)) + ")"
        cobolCall("CBLTDLI", &ws.DliGu, &ws.BankPcb, &ws.AcctSegIo, &ws.SsaCustQual, &ws.SsaAcctQual)
        if strings.TrimRight(ws.BankPcb.PcbStatusCode, " ") != strings.TrimRight("  ", " ") {
            (*lsOutStatus) = ws.BankPcb.PcbStatusCode
            return
        }
        ws.AcctSegIo.AsAcctBal += ((*lsDeltaAmt))
        cobolCall("CBLTDLI", &ws.DliRepl, &ws.BankPcb, &ws.AcctSegIo)
        (*lsOutStatus) = ws.BankPcb.PcbStatusCode
        (*lsOutTotal) = ws.AcctSegIo.AsAcctBal
    }
    para_mainLogic()
}
