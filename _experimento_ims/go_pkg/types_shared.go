package main

type BankPcb struct {
    PcbDbdName string
    PcbSegLevel string
    PcbStatusCode string
    PcbProcOpts string
    PcbSegName string
    PcbKeyFbLen int64
    PcbNumSensSegs int64
    PcbKeyFb string
}

type CustSegIo struct {
    CsCustId int64
    CsCustName string
}

type AcctSegIo struct {
    AsAcctId int64
    AsAcctType string
    AsAcctBal int64
}

type TxnSegIo struct {
    TsTxnId int64
    TsTxnAmt int64
}
