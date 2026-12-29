package main
import (
    "fmt"
    "strconv"
    "strings"
)

func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }
func cobolNumval(s string) int64 { v, _ := strconv.ParseInt(strings.TrimSpace(s), 10, 64); return v }
func cobolSubstr(s string, start, length int64) string {
    st := int(start) - 1
    if st < 0 { st = 0 }
    if st >= len(s) { return "" }
    end := st + int(length)
    if end > len(s) { end = len(s) }
    return s[st:end]
}

var (
    _ = fmt.Sprint
    _ = strconv.Atoi
    _ = strings.TrimSpace
)

func Executar_Luhnchk0(lsCardNum *string, lsIsValid *string, lsResultCode *string) {
    var wsSum int64 = 0
    var wsIdx int64 = 0
    var wsDigit int64 = 0
    var wsDoubled int64 = 0
    _ = wsSum; _ = wsIdx; _ = wsDigit; _ = wsDoubled
    *lsIsValid = "N"
    *lsResultCode = "E0000"
    wsSum = 0
    for wsIdx = 1; wsIdx <= 16; wsIdx++ {
        wsDigit = cobolNumval(cobolSubstr(*lsCardNum, wsIdx - 1, 1))
        if cobolMod(wsIdx, 2) == 1 {
            wsDoubled = wsDigit * 2
            if wsDoubled > 9 { wsDoubled -= 9 }
            wsSum += wsDoubled
        } else {
            wsSum += wsDigit
        }
    }
    if cobolMod(wsSum, 10) == 0 {
        *lsIsValid = "Y"
    } else {
        *lsResultCode = "E0099"
    }
}
