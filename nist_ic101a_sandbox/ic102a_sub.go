package main

// Gerado deterministicamente pela MEA a partir de IC102A.cbl (companion callee)
// Semantica ANSI COBOL-85: WORKING-STORAGE persistente entre chamadas (CALL)
type Ic102aWorkingStorage struct {
    CallCount int64
}

var wsIc102a = Ic102aWorkingStorage{CallCount: 0}

func Executar_Ic102a(dnLink *int64) {
    ws := &wsIc102a
    _ = ws
    var returnCode int64; _ = returnCode

    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_mainPara func()
    _ = para_mainPara
    cobolParas := make([]func() int, 1)
    var cobolRunRange func(startPC, stopAfterPC int)
    cobolRunRange = func(startPC, stopAfterPC int) {
        for pc := startPC; pc >= 0 && pc < len(cobolParas) && !goback; {
            next := cobolParas[pc]()
            if goback { return }
            if next >= 0 { pc = next; continue }
            if pc == stopAfterPC { return }
            pc++
        }
    }
    _ = cobolRunRange
    cobolParas[0] = func() int {
        ws.CallCount = cToInt(cRatAdd(cRat(ws.CallCount, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        (*dnLink) = ws.CallCount
        goback = true; return -1
        return -1
    }
    para_mainPara = func() { cobolRunRange(0, 0) }
    cobolRunRange(0, -1)
}

func init() {
    cobolRegister("IC102A", func(args ...interface{}) {
        if len(args) >= 1 {
            if p, ok := args[0].(*int64); ok {
                Executar_Ic102a(p)
            }
        }
    })
}
