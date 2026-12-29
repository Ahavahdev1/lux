package main

import (
    "strings"
    "testing"
)

func seedBankDB(t *testing.T) (BankPcb, CustSegIo, AcctSegIo, TxnSegIo) {
    t.Helper()
    imsReset()
    var pcb BankPcb
    pcb.PcbDbdName = "BANKDB "
    pcb.PcbSegLevel = "00"
    pcb.PcbStatusCode = "  "
    pcb.PcbProcOpts = "A "

    var c CustSegIo
    var a AcctSegIo
    var tx TxnSegIo

    isrt := "ISRT"
    ssaC := "CUSTSEG "
    ssaC1 := "CUSTSEG (CUSTID =1)"
    ssaC2 := "CUSTSEG (CUSTID =2)"
    ssaA := "ACCTSEG "
    ssaA102 := "ACCTSEG (ACCTID =102)"
    ssaT := "TXNSEG "

    c = CustSegIo{CsCustId: 1, CsCustName: "ALICE"}
    cobolCall("CBLTDLI", &isrt, &pcb, &c, &ssaC)
    a = AcctSegIo{AsAcctId: 101, AsAcctType: "CH", AsAcctBal: 100000}
    cobolCall("CBLTDLI", &isrt, &pcb, &a, &ssaC1, &ssaA)
    a = AcctSegIo{AsAcctId: 102, AsAcctType: "SV", AsAcctBal: 250050}
    cobolCall("CBLTDLI", &isrt, &pcb, &a, &ssaC1, &ssaA)
    tx = TxnSegIo{TsTxnId: 9001, TsTxnAmt: 50000}
    cobolCall("CBLTDLI", &isrt, &pcb, &tx, &ssaC1, &ssaA102, &ssaT)
    c = CustSegIo{CsCustId: 2, CsCustName: "BOB"}
    cobolCall("CBLTDLI", &isrt, &pcb, &c, &ssaC)
    a = AcctSegIo{AsAcctId: 201, AsAcctType: "CH", AsAcctBal: 999900}
    cobolCall("CBLTDLI", &isrt, &pcb, &a, &ssaC2, &ssaA)

    return pcb, c, a, tx
}

func TestIMS008_PosicaoAposGE(t *testing.T) {
    gu, gn, gnp, repl, isrt := "GU  ", "GN  ", "GNP ", "REPL", "ISRT"
    ssaC1 := "CUSTSEG (CUSTID =1)"
    ssaC0 := "CUSTSEG (CUSTID =0)"
    ssaC999 := "CUSTSEG (CUSTID =999)"
    ssaA := "ACCTSEG "
    ssaA102 := "ACCTSEG (ACCTID =102)"
    ssaA999 := "ACCTSEG (ACCTID =999)"

    // 8A: GU(1) -> GU(999)=GE -> GNP(ACCTSEG) deve dar GP (parentage cancelada!)
    {
        pcb, c, a, _ := seedBankDB(t)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC1)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC999)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GE" {
            t.Fatalf("[8A] esperado GE, got %q", st)
        }
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GP" {
            t.Fatalf("[8A] esperado GP apos GU->GE, got %q (acctId=%d)", st, a.AsAcctId)
        }
        t.Log("[PASS 8A] GU(1)->GU(999)=GE->GNP retornou GP (sem vazar CUSTSEG 1)")
    }

    // 8B: GU(1) -> GU(999)=GE -> GN() deve dar GB (nao rebobinar pro inicio!)
    {
        pcb, c, _, _ := seedBankDB(t)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC1)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC999)
        c = CustSegIo{}
        cobolCall("CBLTDLI", &gn, &pcb, &c)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GB" {
            t.Fatalf("[8B] esperado GB apos GU(999)=GE, got %q (custId=%d)", st, c.CsCustId)
        }
        t.Log("[PASS 8B] GU(1)->GU(999)=GE->GN retornou GB (sem rebobinar pro inicio)")
    }

    // 8C: GU(1) -> GNP(999)=GE -> GNP continua GE e GN salta para CUSTSEG(2)!
    {
        pcb, c, a, _ := seedBankDB(t)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC1)
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA999)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GE" {
            t.Fatalf("[8C] esperado GE, got %q", st)
        }
        a = AcctSegIo{}
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GE" {
            t.Fatalf("[8C] GNP seguinte deveria continuar GE, got %q (acctId=%d)", st, a.AsAcctId)
        }
        c = CustSegIo{}
        cobolCall("CBLTDLI", &gn, &pcb, &c)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "" || c.CsCustId != 2 {
            t.Fatalf("[8C] GN seguinte deveria cair em CUSTSEG(2), got st=%q custId=%d", st, c.CsCustId)
        }
        t.Log("[PASS 8C] GU(1)->GNP(999)=GE->GNP=GE e GN=CUSTSEG(2)")
    }

    // 8D: GU(0)=GE (chave menor que 1) -> GN() cai direto em CUSTSEG(1)
    {
        pcb, c, _, _ := seedBankDB(t)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC0)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GE" {
            t.Fatalf("[8D] esperado GE, got %q", st)
        }
        c = CustSegIo{}
        cobolCall("CBLTDLI", &gn, &pcb, &c)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "" || c.CsCustId != 1 {
            t.Fatalf("[8D] esperado CUSTSEG(1), got st=%q custId=%d", st, c.CsCustId)
        }
        t.Log("[PASS 8D] GU(0)=GE->GN parou antes de CUSTSEG(1) e retornou CUSTSEG(1)")
    }

    // 8E: Gap intermediario: contas 101 e 103, GNP(102)=GE -> GNP(ACCTSEG) cai em 103!
    {
        imsReset()
        var pcb BankPcb
        pcb.PcbDbdName = "BANKDB "
        pcb.PcbStatusCode = "  "
        ssaC := "CUSTSEG "
        c := CustSegIo{CsCustId: 1, CsCustName: "ALICE"}
        cobolCall("CBLTDLI", &isrt, &pcb, &c, &ssaC)
        a := AcctSegIo{AsAcctId: 101, AsAcctType: "CH", AsAcctBal: 100}
        cobolCall("CBLTDLI", &isrt, &pcb, &a, &ssaC1, &ssaA)
        a = AcctSegIo{AsAcctId: 103, AsAcctType: "SV", AsAcctBal: 300}
        cobolCall("CBLTDLI", &isrt, &pcb, &a, &ssaC1, &ssaA)

        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC1)
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA102)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "GE" {
            t.Fatalf("[8E] esperado GE, got %q", st)
        }
        a = AcctSegIo{}
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "" || a.AsAcctId != 103 {
            t.Fatalf("[8E] esperado ACCTSEG(103), got st=%q acctId=%d", st, a.AsAcctId)
        }
        t.Log("[PASS 8E] GNP(102)=GE entre 101 e 103 -> proximo GNP caiu exato em 103")
    }

    // 8F: REPL logo apos GE deve retornar DJ (nao alterar segmento errado!)
    {
        pcb, c, a, _ := seedBankDB(t)
        cobolCall("CBLTDLI", &gu, &pcb, &c, &ssaC1)
        cobolCall("CBLTDLI", &gnp, &pcb, &a, &ssaA999)
        cobolCall("CBLTDLI", &repl, &pcb, &a)
        if st := strings.TrimSpace(pcb.PcbStatusCode); st != "DJ" {
            t.Fatalf("[8F] esperado DJ apos GE, got %q", st)
        }
        t.Log("[PASS 8F] REPL apos GE bloqueado com DJ")
    }
}
