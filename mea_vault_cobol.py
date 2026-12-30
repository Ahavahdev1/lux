# -*- coding: utf-8 -*-
import ast as py_ast
import re
import time
from decimal import Decimal
from pathlib import Path


def to_go_ident(name: str, export: bool = True) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "-", name.strip()).strip("-")
    parts = [p for p in clean.split("-") if p]
    if not parts:
        return "CobolField"
    camel = "".join(p[:1].upper() + p[1:].lower() for p in parts)
    if camel[0].isdigit():
        camel = "F" + camel
    if not export:
        camel = camel[0].lower() + camel[1:]
    return camel


def expand_pic(pic_str: str) -> str:
    p = (pic_str or "").upper().strip()
    return re.sub(r"([9XASVPZ$*,+.\-/B0])\((\d+)\)", lambda m: m.group(1) * int(m.group(2)), p)

def is_edited_pic(pic_str: str) -> bool:
    if not pic_str:
        return False
    exp = expand_pic(pic_str)
    if "X" in exp or "A" in exp:
        return False
    if re.search(r"[Z$*,./B]", exp):
        return True
    if ("+" in exp or "-" in exp) and ("9" in exp or "Z" in exp):
        return True
    return False

def parse_pic(pic_str: str) -> tuple[str, int]:
    p = pic_str.upper().strip()
    expanded = expand_pic(p)
    if is_edited_pic(expanded):
        return "string", 0
    if "X" in expanded or "A" in expanded:
        return "string", 0
    if "P" in expanded:
        idx_9 = expanded.find("9")
        idx_p = expanded.find("P")
        if idx_9 == -1 or idx_p < idx_9:
            return "int64", expanded.count("P") + expanded.count("9")
        return "int64", -expanded.count("P")
    if "V" in expanded:
        frac = expanded.split("V", 1)[1]
        return "int64", frac.count("9")
    return "int64", 0


def parse_pic_layout(pic_str: str) -> tuple[int, bool]:
    if not pic_str:
        return 0, False
    expanded = expand_pic(pic_str)
    if is_edited_pic(expanded):
        phys = re.sub(r"[SVP]", "", expanded)
        return len(phys), ("-" in expanded or "+" in expanded or "CR" in expanded or "DB" in expanded)
    blen = expanded.count("9") + expanded.count("X") + expanded.count("A")
    return blen, ("S" in expanded)

def parse_pic_max_abs(pic_str: str) -> int:
    if not pic_str:
        return 0
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASVP])\((\d+)\)", lambda m: m.group(1) * int(m.group(2)), p)
    digits = expanded.count("9")
    return (10 ** min(digits, 18)) - 1 if digits > 0 else 0


def parse_pic_usage(rest_str: str) -> str:
    no_q = re.sub(r'"[^"]*"|\'[^\']*\'', " ", rest_str or "")
    if re.search(r"\b(?:COMP-3|COMPUTATIONAL-3|PACKED-DECIMAL)\b", no_q, re.I):
        return "P"
    if re.search(r"\b(?:COMP-4|COMP-5|COMPUTATIONAL-4|COMPUTATIONAL-5|COMP|COMPUTATIONAL|BINARY)\b", no_q, re.I):
        return "B"
    return "D"


class FieldDef:
    def __init__(self, level: int, cobol_name: str, pic: str = "", value: str = "", occurs: int = 1, redefines: str = "", usage: str = "D"):
        self.level = level
        self.cobol_name = cobol_name.upper()
        self.go_name = to_go_ident(cobol_name, export=True)
        self.pic = pic
        self.value = value
        self.occurs = occurs
        self.redefines = redefines.upper() if redefines else ""
        self.usage = usage or "D"
        self.children: list["FieldDef"] = []
        self.cond_values: list[str] = []
        self.go_type, self.scale = parse_pic(pic) if pic else ("struct", 0)
        self.max_abs = parse_pic_max_abs(pic)
        self.pic_digits = len(str(self.max_abs)) if self.max_abs > 0 else 0
        blen, is_sig = parse_pic_layout(pic)
        if self.usage == "B" and blen > 0:
            blen = 2 if blen <= 4 else (4 if blen <= 9 else 8)
        elif self.usage == "P" and blen > 0:
            blen = (blen // 2) + 1
        self.pic_byte_len, self.is_signed = blen, is_sig
        self.edited_pic = expand_pic(pic) if is_edited_pic(pic) else ""


SCOPE_TERMINATORS = {
    "END-IF", "END-EVALUATE", "END-PERFORM", "END-ADD", "END-SUBTRACT",
    "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE", "END-READ", "END-WRITE",
    "END-REWRITE", "END-DELETE", "END-START", "END-STRING", "END-UNSTRING",
    "END-CALL", "GOBACK", "CONTINUE", "EXIT", "ELSE", "STOP",
}


def carregar_vault_cbs_cofre(ia, vault_dir: Path = Path("bankPoC/cobol-banking-system"), max_arquivos: int = 1000) -> tuple[int, int, float]:
    t0 = time.perf_counter()
    cpy_dir = vault_dir / "copybooks"
    if not cpy_dir.exists():
        return 0, 0, 0.0
    lote, n_arqs = [], 0
    for arq in sorted(cpy_dir.glob("*"))[:max_arquivos]:
        n_arqs += 1
        txt = arq.read_text(encoding="utf-8", errors="ignore")
        blocos = [b.strip() for b in re.split(r"(?m)^(?=\s*0[15]\s+)", txt) if b.strip()]
        for idx, blk in enumerate(blocos):
            lote.append((f"vault_cbs/copybooks/{arq.name}#b{idx}", blk, "vault_cbs"))
        ia.ensinar(f"copybook {arq.stem} do vault cbs define estruturas de dados bancarias em cobol", categoria="vault_cbs")
    readme = vault_dir / "README.md"
    if readme.exists():
        rtxt = readme.read_text(encoding="utf-8", errors="ignore")
        for idx, sec in enumerate([s.strip() for s in rtxt.split("\n## ") if s.strip()][:15]):
            lote.append((f"vault_cbs/README.md#s{idx}", sec[:1200], "vault_cbs"))
    if lote:
        ia.qrag.remember_batch(lote, auto_save=False)
    return n_arqs, len(lote), (time.perf_counter() - t0) * 1000.0


RUNTIME_GO = '''package main

import (
    "encoding/json"
    "fmt"
    "math"
    "math/big"
    "os"
    "reflect"
    "sort"
    "strconv"
    "strings"
    "time"
)

var (
    _ = fmt.Sprint
    _ = math.Abs
    _ = os.ReadFile
    _ = big.NewRat
    _ = reflect.ValueOf
    _ = sort.Strings
    _ = strconv.Atoi
    _ = strings.TrimSpace
    _ = time.Now
)

type CobolModFunc func(args ...interface{})

var cobolRegistry = map[string]CobolModFunc{}

func cobolRegister(name string, fn CobolModFunc) {
    cobolRegistry[strings.ToUpper(name)] = fn
}

func cobolFormatEdited(val int64, srcScale int, picMask string) string {
    // Escala para centavos (ou escala do pic decimal)
    decDigits := 0
    if idx := strings.Index(picMask, "."); idx >= 0 {
        for _, ch := range picMask[idx+1:] {
            if ch == '9' || ch == 'Z' { decDigits++ }
        }
    }
    // Re-escala valor de srcScale para decDigits
    v := val
    if srcScale < decDigits {
        for i := 0; i < decDigits-srcScale; i++ { v *= 10 }
    } else if srcScale > decDigits {
        for i := 0; i < srcScale-decDigits; i++ { v /= 10 }
    }
    neg := v < 0
    av := v
    if neg { av = -av }

    div := int64(1)
    for i := 0; i < decDigits; i++ { div *= 10 }
    intPart := av / div
    fracPart := av % div

    hasComma := strings.Contains(picMask, ",")
    dStr := strconv.FormatInt(intPart, 10)
    if hasComma {
        var parts []string
        for i := len(dStr); i > 0; i -= 3 {
            st := i - 3
            if st < 0 { st = 0 }
            parts = append([]string{dStr[st:i]}, parts...)
        }
        dStr = strings.Join(parts, ",")
    }
    numStr := dStr
    if decDigits > 0 {
        numStr = fmt.Sprintf("%s.%0*d", dStr, decDigits, fracPart)
    }

    totalLen := len(picMask)
    hasPlus := strings.Contains(picMask, "+")
    hasMinus := strings.Contains(picMask, "-")
    if hasPlus || hasMinus {
        sign := " "
        if hasPlus {
            if neg { sign = "-" } else { sign = "+" }
        } else if neg {
            sign = "-"
        }
        rem := totalLen - 1
        if len(numStr) > rem { numStr = numStr[len(numStr)-rem:] }
        return sign + strings.Repeat(" ", rem-len(numStr)) + numStr
    }
    if len(numStr) > totalLen { numStr = numStr[len(numStr)-totalLen:] }
    return strings.Repeat(" ", totalLen-len(numStr)) + numStr
}

func cobolHexEq(v interface{}, hexStr string) bool {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(v), &leaves)
    h := strings.ToUpper(strings.TrimSpace(hexStr))
    if len(leaves) >= 2 && leaves[0].Kind() == reflect.Int64 && leaves[1].Kind() == reflect.Int64 && len(h) >= 8 {
        sevHex, err1 := strconv.ParseInt(h[0:4], 16, 64)
        msgHex, err2 := strconv.ParseInt(h[4:8], 16, 64)
        if err1 == nil && err2 == nil {
            return leaves[0].Int() == sevHex && leaves[1].Int() == msgHex
        }
    }
    return false
}

func cobolCeedays(args ...interface{}) {
    if len(args) < 4 { return }
    extractStr := func(p interface{}) string {
        if p == nil { return "" }
        var leaves []reflect.Value
        collectLeafVals(reflect.ValueOf(p), &leaves)
        var best string
        for _, l := range leaves {
            if l.Kind() == reflect.String {
                s := strings.TrimSpace(l.String())
                if s != "" { best = s }
            }
        }
        return best
    }
    d := extractStr(args[0])
    m := strings.ToUpper(extractStr(args[1]))
    if m == "" { m = "YYYYMMDD" }

    var sev, msgNo int64 = 0, 0
    if d == "" {
        sev, msgNo = 3, 2507
    } else {
        soDig := true
        for _, ch := range d {
            if (ch < '0' || ch > '9') && ch != '-' && ch != '/' { soDig = false; break }
        }
        if !soDig {
            sev, msgNo = 3, 2520
        } else {
            goLayout := strings.ReplaceAll(strings.ReplaceAll(strings.ReplaceAll(strings.ReplaceAll(m, "YYYY", "2006"), "YY", "06"), "MM", "01"), "DD", "02")
            t, err := time.Parse(goLayout, d)
            if err != nil {
                sev, msgNo = 3, 2508
                if m == "YYYYMMDD" && len(d) >= 6 {
                    if mm, _ := strconv.Atoi(d[4:6]); mm < 1 || mm > 12 { msgNo = 2517 }
                } else if m == "YYYY-MM-DD" && len(d) >= 7 {
                    if mm, _ := strconv.Atoi(d[5:7]); mm < 1 || mm > 12 { msgNo = 2517 }
                }
            } else if t.Year() < 1600 || t.Year() > 3000 {
                sev, msgNo = 3, 2513
            }
        }
    }
    var fbLeaves []reflect.Value
    collectLeafVals(reflect.ValueOf(args[3]), &fbLeaves)
    if len(fbLeaves) >= 2 && fbLeaves[0].CanSet() && fbLeaves[1].CanSet() {
        fbLeaves[0].SetInt(sev)
        fbLeaves[1].SetInt(msgNo)
    }
}

func init() { cobolRegister("CEEDAYS", cobolCeedays) }


func cobolMod(a, b int64) int64 {
    if b == 0 { return 0 }
    r := a % b
    if r < 0 && b > 0 { r += b }
    return r
}
func cobolAbs(a int64) int64 { if a < 0 { return -a }; return a }
func cobolMax(a, b int64) int64 { if a > b { return a }; return b }
func cobolMin(a, b int64) int64 { if a < b { return a }; return b }
func cobolIdx(i int64, n int) int {
    if n <= 0 { return 0 }
    if i < 1 { return 0 }
    idx := int(i - 1)
    if idx >= n { return n - 1 }
    return idx
}
func cobolSubstr(s string, start, length int64) string {
    st := int(start) - 1
    if st < 0 { st = 0 }
    if st >= len(s) { return "" }
    if length <= 0 { return s[st:] }
    end := st + int(length)
    if end > len(s) { end = len(s) }
    return s[st:end]
}
func cobolNumval(s string) int64 {
    v, _ := strconv.ParseInt(strings.TrimSpace(s), 10, 64)
    return v
}
func cobolIsNumeric(v interface{}) bool {
    switch x := v.(type) {
    case int64:
        return true
    case string:
        t := strings.TrimSpace(x)
        if t == "" { return false }
        _, err := strconv.ParseInt(t, 10, 64)
        return err == nil
    }
    return false
}
func cobolCurrentDate() string { return time.Now().Format("2006010215040500") }
func cobolDateAddDays(curDate int64, daysToAdd int64, holidays ...int64) int64 {
    t, err := time.Parse("20060102", fmt.Sprintf("%08d", curDate))
    if err != nil { return curDate }
    hset := map[int64]bool{}
    for _, h := range holidays {
        if h > 0 { hset[h] = true }
    }
    rem := daysToAdd
    for rem > 0 {
        t = t.AddDate(0, 0, 1)
        dInt, _ := strconv.ParseInt(t.Format("20060102"), 10, 64)
        if t.Weekday() != time.Sunday && t.Weekday() != time.Saturday && !hset[dInt] {
            rem--
        }
    }
    v, _ := strconv.ParseInt(t.Format("20060102"), 10, 64)
    return v
}
func cobolSetSubstr(dst interface{}, start, length int64, val string) {
    if sp, ok := dst.(*string); ok {
        st := int(start) - 1
        if st < 0 { st = 0 }
        end := st + int(length)
        if length <= 0 { end = st + len(val) }
        b := []byte(*sp)
        for len(b) < end { b = append(b, ' ') }
        for i := 0; i < end-st; i++ {
            if i < len(val) { b[st+i] = val[i] } else { b[st+i] = ' ' }
        }
        *sp = string(b)
        return
    }
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(dst), &leaves)
    if len(leaves) == 0 || !leaves[0].CanSet() { return }
    if leaves[0].Kind() == reflect.String {
        s := leaves[0].String()
        cobolSetSubstr(&s, start, length, val)
        leaves[0].SetString(s)
    } else if leaves[0].Kind() == reflect.Int64 {
        v, _ := strconv.ParseInt(strings.TrimSpace(val), 10, 64)
        leaves[0].SetInt(v)
    }
}
func cobolFillCurrentDate(dstPtr interface{}, widths ...int) {
    s := time.Now().Format("2006010215040500") + "+0000"
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(dstPtr), &leaves)
    pos := 0
    for i := 0; i < len(leaves); i++ {
        w := 0
        if i < len(widths) && widths[i] > 0 { w = widths[i] }
        if w <= 0 {
            if len(leaves) == 1 { w = 8 } else if i == 0 { w = 4 } else { w = 2 }
        }
        if pos >= len(s) { break }
        end := pos + w
        if end > len(s) { end = len(s) }
        chunk := s[pos:end]
        pos = end
        if leaves[i].CanSet() && leaves[i].Kind() == reflect.Int64 {
            v, _ := strconv.ParseInt(strings.TrimSpace(chunk), 10, 64)
            leaves[i].SetInt(v)
        } else if leaves[i].CanSet() && leaves[i].Kind() == reflect.String {
            leaves[i].SetString(chunk)
        }
    }
}

func cobolIntOfDate(d int64) int64 {
    if d <= 0 { return 0 }
    y := d / 10000
    m := (d / 100) % 100
    day := d % 100
    if m < 1 || m > 12 || day < 1 || day > 31 { return 0 }
    if m <= 2 { y-- }
    era := y / 400
    if y < 0 && y%400 != 0 { era-- }
    yoe := y - era*400
    mp := m - 3
    if m <= 2 { mp = m + 9 }
    doy := (153*mp+2)/5 + day - 1
    doe := yoe*365 + yoe/4 - yoe/100 + doy
    return era*146097 + doe - 719468 + 134775
}
func cobolDateOfInt(n int64) int64 {
    if n <= 0 { return 0 }
    z := (n - 134775) + 719468
    era := z / 146097
    if z < 0 && z%146097 != 0 { era-- }
    doe := z - era*146097
    yoe := (doe - doe/1460 + doe/36524 - doe/146096) / 365
    y := yoe + era*400
    doy := doe - (365*yoe + yoe/4 - yoe/100)
    mp := (5*doy + 2) / 153
    day := doy - (153*mp+2)/5 + 1
    m := mp + 3
    if mp >= 10 { m = mp - 9 }
    if m <= 2 { y++ }
    return y*10000 + m*100 + day
}

// --- Fixed-point big.Rat math ---
func cPow10(s int) *big.Int {
    p := big.NewInt(1)
    ten := big.NewInt(10)
    for i := 0; i < s; i++ { p.Mul(p, ten) }
    return p
}
func cRat(val int64, scale int) *big.Rat {
    if scale == 0 { return new(big.Rat).SetInt64(val) }
    if scale < 0 {
        return new(big.Rat).SetInt(new(big.Int).Mul(big.NewInt(val), cPow10(-scale)))
    }
    return new(big.Rat).SetFrac(big.NewInt(val), cPow10(scale))
}
func cRatLit(lit string) *big.Rat {
    r, ok := new(big.Rat).SetString(strings.TrimSpace(lit))
    if !ok { return new(big.Rat) }
    return r
}
func cRatAdd(a, b *big.Rat) *big.Rat { return new(big.Rat).Add(a, b) }
func cRatSub(a, b *big.Rat) *big.Rat { return new(big.Rat).Sub(a, b) }
func cRatMul(a, b *big.Rat) *big.Rat { return new(big.Rat).Mul(a, b) }
func cRatDiv(a, b *big.Rat) *big.Rat {
    if b.Sign() == 0 { return new(big.Rat) }
    return new(big.Rat).Quo(a, b)
}
func cRatNeg(a *big.Rat) *big.Rat { return new(big.Rat).Neg(a) }
func cToInt(r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) int64 {
    var scaled *big.Rat
    if targetScale >= 0 {
        scaled = new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))
    } else {
        scaled = new(big.Rat).Quo(r, new(big.Rat).SetInt(cPow10(-targetScale)))
    }
    num := new(big.Int).Set(scaled.Num())
    den := new(big.Int).Set(scaled.Denom())
    q, rem := new(big.Int), new(big.Int)
    q.QuoRem(num, den, rem)
    if rounded && rem.Sign() != 0 {
        absRem := new(big.Int).Abs(rem)
        absRem.Mul(absRem, big.NewInt(2))
        if absRem.Cmp(den) >= 0 {
            if scaled.Sign() >= 0 { q.Add(q, big.NewInt(1)) } else { q.Sub(q, big.NewInt(1)) }
        }
    }
    if !q.IsInt64() {
        *sizeErr = true
        return 0
    }
    v := q.Int64()
    if maxAbs > 0 && (v > maxAbs || v < -maxAbs) {
        *sizeErr = true
        return 0
    }
    *sizeErr = false
    return v
}
func cRescale(val int64, fromScale, toScale int) int64 {
    if fromScale == toScale { return val }
    var dummy bool
    return cToInt(cRat(val, fromScale), toScale, false, 0, &dummy)
}
func cAssignRat(dst *int64, r *big.Rat, targetScale int, rounded bool, maxAbs int64, sizeErr *bool) {
    var err bool
    v := cToInt(r, targetScale, rounded, maxAbs, &err)
    if err {
        *sizeErr = true
        return
    }
    *dst = v
}
func cAssignInt(dst *int64, newVal int64, maxAbs int64, sizeErr *bool) {
    if maxAbs > 0 && (newVal > maxAbs || newVal < -maxAbs) {
        *sizeErr = true
        return
    }
    *sizeErr = false
    *dst = newVal
}

// --- Reflect-based Cross-Module Marshaler ---
func collectLeafVals(v reflect.Value, out *[]reflect.Value) {
    for v.Kind() == reflect.Ptr { if v.IsNil() { return }; v = v.Elem() }
    switch v.Kind() {
    case reflect.Struct:
        t := v.Type()
        for i := 0; i < v.NumField(); i++ {
            if t.Field(i).Tag.Get("cobol") == "redefines" { continue }
            collectLeafVals(v.Field(i), out)
        }
    case reflect.Array, reflect.Slice:
        for i := 0; i < v.Len(); i++ { collectLeafVals(v.Index(i), out) }
    default:
        *out = append(*out, v)
    }
}

func cobolGroupStr(v interface{}) string {
    if s, ok := v.(string); ok { return s }
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(v), &leaves)
    var sb strings.Builder
    for _, lv := range leaves {
        sb.WriteString(fmt.Sprint(lv.Interface()))
    }
    return sb.String()
}
func cobolCopyStruct(srcPtr, dstPtr interface{}) {
    var sLeaves, dLeaves []reflect.Value
    collectLeafVals(reflect.ValueOf(srcPtr), &sLeaves)
    collectLeafVals(reflect.ValueOf(dstPtr), &dLeaves)
    n := len(sLeaves)
    if len(dLeaves) < n { n = len(dLeaves) }
    for i := 0; i < n; i++ {
        sv, dv := sLeaves[i], dLeaves[i]
        if dv.CanSet() && sv.Type() == dv.Type() {
            dv.Set(sv)
        }
    }
}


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
type imsFieldDTO struct {
    K string `json:"k"`
    S string `json:"s,omitempty"`
    I int64  `json:"i,omitempty"`
}
type imsNodeDTO struct {
    SegName  string        `json:"seg"`
    Key      string        `json:"key"`
    Fields   []imsFieldDTO `json:"f"`
    Children []imsNodeDTO  `json:"c"`
}
func imsDataDir() string {
    if d := os.Getenv("IMS_DB_DIR"); d != "" { return d }
    return "./ims_data"
}
func imsNodeToDTO(n *imsNode) imsNodeDTO {
    dto := imsNodeDTO{SegName: n.segName, Key: n.key}
    for _, f := range n.fields {
        switch v := f.(type) {
        case int64:
            dto.Fields = append(dto.Fields, imsFieldDTO{K: "i", I: v})
        case int:
            dto.Fields = append(dto.Fields, imsFieldDTO{K: "i", I: int64(v)})
        default:
            dto.Fields = append(dto.Fields, imsFieldDTO{K: "s", S: fmt.Sprint(v)})
        }
    }
    for _, ch := range n.children { dto.Children = append(dto.Children, imsNodeToDTO(ch)) }
    return dto
}
func imsDTOToNode(dto imsNodeDTO, parent *imsNode) *imsNode {
    n := &imsNode{segName: dto.SegName, key: dto.Key, parent: parent}
    for _, f := range dto.Fields {
        if f.K == "i" { n.fields = append(n.fields, f.I) } else { n.fields = append(n.fields, f.S) }
    }
    for _, ch := range dto.Children { n.children = append(n.children, imsDTOToNode(ch, n)) }
    return n
}
func imsSaveToDisk(dbName string, st *imsPCBState) {
    if st == nil || st.root == nil { return }
    dir := imsDataDir()
    _ = os.MkdirAll(dir, 0755)
    data, err := json.MarshalIndent(imsNodeToDTO(st.root), "", "  ")
    if err != nil { return }
    _ = os.WriteFile(dir+"/"+strings.ToUpper(dbName)+".json", data, 0644)
}
func imsLoadFromDisk(dbName string) *imsPCBState {
    data, err := os.ReadFile(imsDataDir() + "/" + strings.ToUpper(dbName) + ".json")
    if err != nil { return nil }
    var dto imsNodeDTO
    if err := json.Unmarshal(data, &dto); err != nil { return nil }
    return &imsPCBState{root: imsDTOToNode(dto, nil)}
}
func imsGetState(dbName string) *imsPCBState {
    key := strings.ToUpper(strings.TrimSpace(dbName))
    st, ok := imsDBMap[key]
    if !ok {
        if loaded := imsLoadFromDisk(key); loaded != nil { st = loaded } else { st = &imsPCBState{root: &imsNode{segName: "__ROOT__"}} }
        imsDBMap[key] = st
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
            sb.WriteString(fmt.Sprintln(fmt.Sprintf("%s[%s key=%s]", strings.Repeat("  ", depth), ch.segName, ch.key), ch.fields))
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
        if len(pcbLeaves) > 1 && pcbLeaves[1].CanSet() && pcbLeaves[1].Kind() == reflect.String { pcbLeaves[1].SetString(lvl) }
        if len(pcbLeaves) > 2 && pcbLeaves[2].CanSet() && pcbLeaves[2].Kind() == reflect.String { pcbLeaves[2].SetString(status) }
        if len(pcbLeaves) > 5 && pcbLeaves[5].CanSet() && pcbLeaves[5].Kind() == reflect.String { pcbLeaves[5].SetString(seg) }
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

    case "GU", "GHU":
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

    case "GNP", "GHNP":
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

    case "GN", "GHN":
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
    if op == "ISRT" || op == "REPL" || op == "DLET" { imsSaveToDisk(dbName, st) }
    imsTraceLog = append(imsTraceLog, fmt.Sprintf("[TRACE DLI] op=%-4s ssa=%v -> status=%q seg=%s", op, ssas, statusOut, segOut))
}
func cobolExecDli(op, dbName string, ioPtr interface{}, dibstatPtr *string, ssas ...string) {
    upOp := strings.ToUpper(strings.TrimSpace(op))
    if upOp == "CHKP" || upOp == "SYNC" || upOp == "XRST" {
        if dibstatPtr != nil { *dibstatPtr = "  " }
        return
    }
    if dbName == "" { dbName = "BANKDB" }
    pcb := struct{ Db, Lvl, St, Proc, Seg string }{Db: dbName}
    fn := upOp
    if fn == "GHU" { fn = "GU" }
    if fn == "GHN" { fn = "GN" }
    if fn == "GHNP" { fn = "GNP" }
    args := []interface{}{&fn, &pcb, ioPtr}
    for i := range ssas {
        s := ssas[i]
        args = append(args, &s)
    }
    cobolDliDispatch(args...)
    if dibstatPtr != nil { *dibstatPtr = pcb.St }
}
func init() { cobolRegister("CBLTDLI", cobolDliDispatch) }

func cobolAbend(code int, msg string) {
    exitCode := code
    if exitCode <= 0 || exitCode > 125 {
        exitCode = 1
    }
    fmt.Fprintln(os.Stderr, fmt.Sprintf("[COBOL ABEND %d] %s", code, msg))
    os.Exit(exitCode)
}
func cobolCall(mod string, args ...interface{}) {
    up := strings.ToUpper(mod)
    if up == "CEE3ABD" || up == "ILBOABN0" {
        code := 1
        for _, a := range args {
            if p, ok := a.(*int64); ok && p != nil && *p > 0 {
                code = int(*p)
                break
            }
        }
        cobolAbend(code, up + " called")
    }
    fn, ok := cobolRegistry[up]
    if !ok { return }
    fn(args...)
}

// --- In-Memory ISAM Store for FILEIO0 ---
type cobolIsamTable struct {
    rows   map[string]string
    keys   []string
    cursor int
}
var cobolIsamDB = map[string]*cobolIsamTable{}

var cobolWsResets []func()
func cobolRegisterReset(fn func()) { cobolWsResets = append(cobolWsResets, fn) }
func cobolIsamReset() { cobolIsamDB = map[string]*cobolIsamTable{}; for _, fn := range cobolWsResets { fn() } }
func getTable(name string) *cobolIsamTable {
    t, ok := cobolIsamDB[name]
    if !ok {
        t = &cobolIsamTable{rows: map[string]string{}, cursor: -1}
        cobolIsamDB[name] = t
    }
    return t
}
func rebuildKeys(t *cobolIsamTable) {
    t.keys = t.keys[:0]
    for k := range t.rows { t.keys = append(t.keys, k) }
    sort.Strings(t.keys)
}

// --- Generic COBOL File I/O + Zoned Decimal Overpunch Codec ---
func cobolParseZoned(s string) int64 {
    t := strings.TrimSpace(s)
    if t == "" { return 0 }
    sign := int64(1)
    b := []byte(t)
    last := b[len(b)-1]
    switch {
    case last == '{':
        b[len(b)-1] = '0'
    case last >= 'A' && last <= 'I':
        b[len(b)-1] = '1' + (last - 'A')
    case last == '}':
        b[len(b)-1] = '0'; sign = -1
    case last >= 'J' && last <= 'R':
        b[len(b)-1] = '1' + (last - 'J'); sign = -1
    }
    v, err := strconv.ParseInt(string(b), 10, 64)
    if err != nil { return 0 }
    return v * sign
}
func cobolFormatZoned(val int64, width int, signed bool) string {
    if width <= 0 { return fmt.Sprint(val) }
    neg := val < 0
    av := val
    if av < 0 { av = -av }
    s := fmt.Sprintf("%0*d", width, av)
    if len(s) > width { s = s[len(s)-width:] }
    if signed && len(s) > 0 {
        b := []byte(s)
        d := b[len(b)-1] - '0'
        if neg {
            if d == 0 { b[len(b)-1] = '}' } else { b[len(b)-1] = 'J' + (d - 1) }
        } else {
            if d == 0 { b[len(b)-1] = '{' } else { b[len(b)-1] = 'A' + (d - 1) }
        }
        return string(b)
    }
    return s
}
func cobolParseBinary(b []byte, signed bool) int64 {
    if len(b) == 0 { return 0 }
    var u uint64
    for _, by := range b { u = (u << 8) | uint64(by) }
    if signed && (b[0]&0x80) != 0 {
        switch len(b) {
        case 2:
            return int64(int16(uint16(u)))
        case 4:
            return int64(int32(uint32(u)))
        default:
            return int64(u)
        }
    }
    return int64(u)
}
func cobolFormatBinary(val int64, w int) []byte {
    if w <= 0 { return nil }
    out := make([]byte, w)
    u := uint64(val)
    for i := w - 1; i >= 0; i-- {
        out[i] = byte(u & 0xFF)
        u >>= 8
    }
    return out
}
func cobolParsePacked(b []byte) int64 {
    if len(b) == 0 { return 0 }
    var v int64
    for i := 0; i < len(b)-1; i++ {
        v = v*10 + int64((b[i]>>4)&0x0F)
        v = v*10 + int64(b[i]&0x0F)
    }
    last := b[len(b)-1]
    v = v*10 + int64((last>>4)&0x0F)
    if (last & 0x0F) == 0x0D { v = -v }
    return v
}
func cobolFormatPacked(val int64, w int, signed bool) []byte {
    if w <= 0 { return nil }
    neg := val < 0
    av := val
    if av < 0 { av = -av }
    out := make([]byte, w)
    var nib byte = 0x0F
    if signed {
        if neg { nib = 0x0D } else { nib = 0x0C }
    }
    out[w-1] = byte((av%10)<<4) | nib
    av /= 10
    for i := w - 2; i >= 0; i-- {
        lo := byte(av % 10); av /= 10
        hi := byte(av % 10); av /= 10
        out[i] = (hi << 4) | lo
    }
    return out
}
func cobolUnpackFixedEx(line string, dstPtr interface{}, widths []int, signed []bool, usages []string) {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(dstPtr), &leaves)
    pos := 0
    for i := 0; i < len(leaves) && i < len(widths); i++ {
        w := widths[i]
        if w <= 0 { continue }
        usg := "D"
        if i < len(usages) && usages[i] != "" { usg = usages[i] }
        sig := false
        if i < len(signed) { sig = signed[i] }
        chunk := ""
        if pos < len(line) {
            end := pos + w
            if end > len(line) {
                padCh := " "
                if usg != "D" { padCh = string([]byte{0}) }
                chunk = line[pos:] + strings.Repeat(padCh, end-len(line))
            } else {
                chunk = line[pos:end]
            }
        } else {
            if usg != "D" { chunk = strings.Repeat(string([]byte{0}), w) } else { chunk = strings.Repeat(" ", w) }
        }
        pos += w
        if !leaves[i].CanSet() { continue }
        if leaves[i].Kind() == reflect.Int64 {
            if usg == "B" {
                leaves[i].SetInt(cobolParseBinary([]byte(chunk), sig))
            } else if usg == "P" {
                leaves[i].SetInt(cobolParsePacked([]byte(chunk)))
            } else {
                leaves[i].SetInt(cobolParseZoned(chunk))
            }
        } else if leaves[i].Kind() == reflect.String {
            leaves[i].SetString(chunk)
        }
    }
}
func cobolPackFixedEx(srcPtr interface{}, widths []int, signed []bool, usages []string) string {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(srcPtr), &leaves)
    var sb strings.Builder
    for i := 0; i < len(leaves) && i < len(widths); i++ {
        w := widths[i]
        if w <= 0 { continue }
        sig := false
        if i < len(signed) { sig = signed[i] }
        usg := "D"
        if i < len(usages) && usages[i] != "" { usg = usages[i] }
        if leaves[i].Kind() == reflect.Int64 {
            if usg == "B" {
                sb.Write(cobolFormatBinary(leaves[i].Int(), w))
            } else if usg == "P" {
                sb.Write(cobolFormatPacked(leaves[i].Int(), w, sig))
            } else {
                sb.WriteString(cobolFormatZoned(leaves[i].Int(), w, sig))
            }
        } else if leaves[i].Kind() == reflect.String {
            s := leaves[i].String()
            if len(s) >= w { sb.WriteString(s[:w]) } else { sb.WriteString(s + strings.Repeat(" ", w-len(s))) }
        }
    }
    return sb.String()
}
func cobolUnpackFixed(line string, dstPtr interface{}, widths []int, signed []bool) {
    cobolUnpackFixedEx(line, dstPtr, widths, signed, nil)
}
func cobolPackFixed(srcPtr interface{}, widths []int, signed []bool) string {
    return cobolPackFixedEx(srcPtr, widths, signed, nil)
}
func cobolSetFileStatus(stPtr interface{}, code string) {
    if stPtr == nil { return }
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(stPtr), &leaves)
    if len(leaves) == 1 && leaves[0].CanSet() && leaves[0].Kind() == reflect.String {
        leaves[0].SetString(code)
    } else if len(leaves) >= 2 {
        if leaves[0].CanSet() && leaves[0].Kind() == reflect.String && len(code) >= 1 { leaves[0].SetString(code[0:1]) }
        if leaves[1].CanSet() && leaves[1].Kind() == reflect.String && len(code) >= 2 { leaves[1].SetString(code[1:2]) }
    }
}

type cobolGenFile struct {
    dd        string
    isIndexed bool
    isRandom  bool
    mode      string
    pkOff     int
    pkLen     int
    akOff     int
    akLen     int
    rows      []string
    usages    []string
    pkOrder   []int
    pkMap     map[string]int
    akMap     map[string][]int
    cursor    int
    lastIdx   int
    outFile   *os.File
}
var cobolGenFiles = map[string]*cobolGenFile{}

func cobolGenSetUsages(fileName string, usages []string) {
    if gf, ok := cobolGenFiles[fileName]; ok {
        gf.usages = usages
    }
}

func cobolSliceKey(line string, off, length int) string {
    if length <= 0 || off+length > len(line) { return "" }
    return line[off : off+length]
}
func cobolResolveOutPath(gf *cobolGenFile) string {
    outPath := os.Getenv("COBOL_OUT_" + strings.ToUpper(gf.dd))
    if outPath == "" && (gf.mode == "OUTPUT" || gf.mode == "EXTEND") {
        outPath = os.Getenv("COBOL_DD_" + strings.ToUpper(gf.dd))
    }
    return outPath
}
func cobolFlushGenFile(gf *cobolGenFile) {
    if gf.mode != "OUTPUT" && gf.mode != "I-O" && gf.mode != "EXTEND" {
        return
    }
    outPath := cobolResolveOutPath(gf)
    if outPath == "" {
        return
    }
    if len(gf.rows) == 0 {
        _ = os.WriteFile(outPath, []byte{}, 0644)
        return
    }
    _ = os.WriteFile(outPath, []byte(strings.Join(gf.rows, string([]byte{10}))+string([]byte{10})), 0644)
}
func cobolRebuildGenIdx(gf *cobolGenFile) {
    gf.pkMap = map[string]int{}
    gf.akMap = map[string][]int{}
    gf.pkOrder = gf.pkOrder[:0]
    for i, r := range gf.rows {
        gf.pkOrder = append(gf.pkOrder, i)
        if gf.pkLen > 0 {
            pk := cobolSliceKey(r, gf.pkOff, gf.pkLen)
            gf.pkMap[pk] = i
        }
        if gf.akLen > 0 {
            ak := cobolSliceKey(r, gf.akOff, gf.akLen)
            gf.akMap[ak] = append(gf.akMap[ak], i)
        }
    }
    if gf.isIndexed && gf.pkLen > 0 {
        sort.SliceStable(gf.pkOrder, func(a, b int) bool {
            ka := cobolSliceKey(gf.rows[gf.pkOrder[a]], gf.pkOff, gf.pkLen)
            kb := cobolSliceKey(gf.rows[gf.pkOrder[b]], gf.pkOff, gf.pkLen)
            return ka < kb
        })
    }
}
func cobolGenOpen(fileName, dd, mode string, isIndexed, isRandom bool, pkOff, pkLen, akOff, akLen int, statusPtr interface{}) {
    gf := &cobolGenFile{
        dd: dd, isIndexed: isIndexed, isRandom: isRandom, mode: mode,
        pkOff: pkOff, pkLen: pkLen, akOff: akOff, akLen: akLen,
        pkMap: map[string]int{}, akMap: map[string][]int{}, lastIdx: -1,
    }
    path := os.Getenv("COBOL_DD_" + strings.ToUpper(dd))
    if mode == "INPUT" || mode == "I-O" {
        if path == "" {
            cobolSetFileStatus(statusPtr, "35")
            cobolGenFiles[fileName] = gf
            return
        }
        if raw, err := os.ReadFile(path); err == nil {
            for _, ln := range strings.Split(strings.ReplaceAll(string(raw), string([]byte{13, 10}), string([]byte{10})), string([]byte{10})) {
                if ln != "" { gf.rows = append(gf.rows, ln) }
            }
            cobolRebuildGenIdx(gf)
        } else {
            cobolSetFileStatus(statusPtr, "35")
            cobolGenFiles[fileName] = gf
            return
        }
    } else if mode == "EXTEND" {
        if path != "" {
            if raw, err := os.ReadFile(path); err == nil {
                for _, ln := range strings.Split(strings.ReplaceAll(string(raw), string([]byte{13, 10}), string([]byte{10})), string([]byte{10})) {
                    if ln != "" { gf.rows = append(gf.rows, ln) }
                }
                cobolRebuildGenIdx(gf)
            }
        }
        if outPath := cobolResolveOutPath(gf); outPath != "" && !gf.isIndexed {
            if f, err := os.OpenFile(outPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0644); err == nil {
                gf.outFile = f
            }
        } else {
            cobolFlushGenFile(gf)
        }
    } else if mode == "OUTPUT" {
        if outPath := cobolResolveOutPath(gf); outPath != "" && !gf.isIndexed {
            if f, err := os.Create(outPath); err == nil {
                gf.outFile = f
            }
        } else {
            cobolFlushGenFile(gf)
        }
    }
    cobolGenFiles[fileName] = gf
    cobolSetFileStatus(statusPtr, "00")
}
func cobolGenClose(fileName string, statusPtr interface{}) {
    gf, ok := cobolGenFiles[fileName]
    if !ok { cobolSetFileStatus(statusPtr, "00"); return }
    if gf.outFile != nil {
        _ = gf.outFile.Close()
        gf.outFile = nil
    } else {
        cobolFlushGenFile(gf)
    }
    cobolSetFileStatus(statusPtr, "00")
}
func cobolGenRead(fileName string, dstPtr interface{}, widths []int, signed []bool, keyPtr interface{}, kWidths []int, kSigned []bool, useAlt bool, statusPtr interface{}, ioErr *bool) {
    gf, ok := cobolGenFiles[fileName]
    if !ok { cobolSetFileStatus(statusPtr, "47"); *ioErr = true; return }
    *ioErr = false
    if gf.isIndexed && (gf.isRandom || useAlt) && keyPtr != nil {
        kStr := cobolPackFixed(keyPtr, kWidths, kSigned)
        idx := -1
        if useAlt {
            if lst := gf.akMap[kStr]; len(lst) > 0 { idx = lst[0] }
        } else {
            if i, exists := gf.pkMap[kStr]; exists { idx = i }
        }
        if idx < 0 || idx >= len(gf.rows) {
            cobolSetFileStatus(statusPtr, "23"); *ioErr = true; return
        }
        gf.lastIdx = idx
        for pos, rIdx := range gf.pkOrder {
            if rIdx == idx {
                gf.cursor = pos + 1
                break
            }
        }
        cobolUnpackFixedEx(gf.rows[idx], dstPtr, widths, signed, gf.usages)
        cobolSetFileStatus(statusPtr, "00")
        return
    }
    if gf.cursor >= len(gf.rows) {
        cobolSetFileStatus(statusPtr, "10"); *ioErr = true; return
    }
    physIdx := gf.cursor
    if gf.isIndexed && gf.pkLen > 0 && len(gf.pkOrder) == len(gf.rows) {
        physIdx = gf.pkOrder[gf.cursor]
    }
    gf.lastIdx = physIdx
    cobolUnpackFixedEx(gf.rows[physIdx], dstPtr, widths, signed, gf.usages)
    gf.cursor++
    cobolSetFileStatus(statusPtr, "00")
}
func cobolGenWrite(fileName string, srcPtr interface{}, widths []int, signed []bool, isRewrite bool, statusPtr interface{}, ioErr *bool) {
    gf, ok := cobolGenFiles[fileName]
    if !ok { cobolSetFileStatus(statusPtr, "48"); *ioErr = true; return }
    *ioErr = false
    rec := cobolPackFixedEx(srcPtr, widths, signed, gf.usages)
    if gf.isIndexed && gf.pkLen > 0 {
        pk := cobolSliceKey(rec, gf.pkOff, gf.pkLen)
        if isRewrite {
            if idx, exists := gf.pkMap[pk]; exists {
                gf.rows[idx] = rec
                cobolRebuildGenIdx(gf)
                cobolFlushGenFile(gf)
                cobolSetFileStatus(statusPtr, "00")
                return
            }
            cobolSetFileStatus(statusPtr, "23"); *ioErr = true; return
        }
        if _, exists := gf.pkMap[pk]; exists {
            cobolSetFileStatus(statusPtr, "22"); *ioErr = true; return
        }
        gf.rows = append(gf.rows, rec)
        cobolRebuildGenIdx(gf)
        cobolFlushGenFile(gf)
        cobolSetFileStatus(statusPtr, "00")
        return
    }
    gf.rows = append(gf.rows, rec)
    if gf.outFile != nil {
        _, _ = gf.outFile.WriteString(rec + string([]byte{10}))
    } else {
        cobolFlushGenFile(gf)
    }
    cobolSetFileStatus(statusPtr, "00")
}

func cobolIsamOp(op, table, key string, data *string, status *string, ioErr *bool, keyOut ...*string) {
    t := getTable(table)
    *ioErr = false
    switch op {
    case "OPEN":
        *status = "00"
    case "CLOSE":
        *status = "00"
    case "WRITE":
        if _, exists := t.rows[key]; exists {
            *status = "22"; *ioErr = true; return
        }
        t.rows[key] = *data
        *status = "00"
    case "REWRITE":
        if _, exists := t.rows[key]; !exists {
            *status = "23"; *ioErr = true; return
        }
        t.rows[key] = *data
        *status = "00"
    case "DELETE":
        if _, exists := t.rows[key]; !exists {
            *status = "23"; *ioErr = true; return
        }
        delete(t.rows, key)
        *status = "00"
    case "READ":
        val, exists := t.rows[key]
        if !exists {
            *status = "23"; *ioErr = true; return
        }
        *data = val
        *status = "00"
    case "START":
        rebuildKeys(t)
        t.cursor = -1
        for i, k := range t.keys {
            if k >= key {
                t.cursor = i
                *status = "00"
                return
            }
        }
        *status = "23"; *ioErr = true
    case "READ_NEXT":
        if t.cursor < 0 || t.cursor >= len(t.keys) {
            *status = "10"; *ioErr = true; return
        }
        k := t.keys[t.cursor]
        t.cursor++
        *data = t.rows[k]
        *status = "00"
        if len(keyOut) > 0 && keyOut[0] != nil { *keyOut[0] = k }
    }
}
'''


class CobolToGoMotorMEA:
    def __init__(self, copybooks_dir: Path):
        self.copybooks_dir = copybooks_dir
        self.copy_cache: dict[str, str] = {}
        self._filler_seq = 0
        self._digits_map: dict[str, int] = {}
        self._scalar_redef_sync = {}
        self._scalar_alias_sync = {}
        self._layout_map: dict[str, tuple[list[int], list[bool]]] = {}
        self._layout_ex_map: dict[str, tuple[list[int], list[bool], list[str]]] = {}
        self._redef_hooks: dict[str, list[str]] = {}
        self._file_ctrl: dict = {}
        self._rec_to_file: dict[str, str] = {}
        for f in copybooks_dir.glob("*"):
            txt = f.read_text(encoding="utf-8", errors="ignore")
            self.copy_cache[f.stem.upper()] = txt
            self.copy_cache[f.name.upper()] = txt

    def strip_comments(self, text: str) -> str:
        raw_lines = text.splitlines()
        non_empty = [ln for ln in raw_lines if ln.strip()]
        is_fixed = False
        if non_empty:
            fixed_hits = sum(
                1 for ln in non_empty
                if len(ln) >= 7
                and (ln[:6].isspace() or ln[:6].isdigit())
                and ln[6] in (" ", "*", "/", "-", "D", "d")
            )
            seq72_hits = sum(1 for ln in non_empty if len(ln) >= 73 and ln[72:].strip())
            star7_hits = sum(
                1 for ln in non_empty
                if len(ln) >= 7
                and (ln[:6].isspace() or ln[:6].isdigit())
                and ln[6] in ("*", "/")
            )
            is_fixed = (fixed_hits / len(non_empty) >= 0.70) and (seq72_hits >= 1 or star7_hits >= 2)
        out_lines = []
        for line in raw_lines:
            is_cont = False
            if is_fixed:
                if len(line) >= 7 and line[6] in ("*", "/"):
                    continue
                is_cont = (len(line) >= 7 and line[6] == "-")
                line = line[7:72] if len(line) >= 7 else line
            in_q, res, i = None, [], 0
            while i < len(line):
                ch = line[i]
                if ch in ('"', "'"):
                    in_q = None if in_q == ch else (ch if in_q is None else in_q)
                    res.append(ch)
                elif in_q is None and line[i:i+2] == "*>":
                    break
                else:
                    res.append(ch)
                i += 1
            s = "".join(res).rstrip()
            if not s.strip():
                continue
            if is_cont and out_lines:
                cont = s.lstrip()
                prev = out_lines[-1]
                if cont and cont[0] in ("'", '"'):
                    q = cont[0]
                    if prev.count(q) % 2 == 1:
                        out_lines[-1] = prev + cont[1:]
                    else:
                        out_lines[-1] = prev + " " + cont
                else:
                    out_lines[-1] = prev + cont
            else:
                out_lines.append(s)
        return "\n".join(out_lines)

    def expand_copies(self, text: str) -> str:
        def _repl(m):
            name = m.group(1).upper().strip()
            repl_clause = m.group(2) or ""
            raw = self.copy_cache.get(name) or self.copy_cache.get(name + ".CPY", "")
            expanded = self.strip_comments(raw)
            if repl_clause:
                for old_t, new_t in re.findall(r"==([^=]+)==\s+BY\s+==([^=]+)==", repl_clause, re.I):
                    expanded = expanded.replace(old_t.strip(), new_t.strip())
                for old_t, new_t in re.findall(r"\b([A-Za-z0-9_-]+)\s+BY\s+([A-Za-z0-9_-]+)\b", repl_clause, re.I):
                    if old_t.upper() not in ("LEADING", "TRAILING"):
                        expanded = re.sub(rf"\b{re.escape(old_t)}\b", new_t, expanded, flags=re.I)
            return self.expand_copies(expanded)
        return re.sub(r"(?ims)^\s*COPY\s+([A-Za-z0-9_-]+)(?:\s+REPLACING\s+([^.]+))?\s*\.", _repl, text)

    def tokenize_sentences(self, text: str) -> list[str]:
        sentences, buf, in_q, i = [], [], None, 0
        while i < len(text):
            ch = text[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                buf.append(ch)
            elif ch == "." and in_q is None:
                nxt = text[i+1:i+2]
                prv = text[i-1:i] if i > 0 else ""
                if nxt and not nxt.isspace():
                    buf.append(ch)
                else:
                    stmt = " ".join("".join(buf).split())
                    if stmt:
                        sentences.append(stmt)
                    buf = []
            else:
                buf.append(ch)
            i += 1
        tail = " ".join("".join(buf).split())
        if tail:
            sentences.append(tail)
        return sentences

    def parse_data_items(self, section_text: str) -> list[FieldDef]:
        sentences = self.tokenize_sentences(section_text)
        roots, stack = [], []
        for s in sentences:
            m = re.match(r"^(\d{2})\s+([A-Za-z0-9_-]+)(.*)$", s)
            if not m:
                continue
            lvl = int(m.group(1))
            name = m.group(2).upper()
            rest = m.group(3)
            if name == "FILLER":
                self._filler_seq += 1
                name = f"FILLER-{self._filler_seq}"
            if lvl == 88:
                if stack:
                    vals = re.findall(r"[Xx]'[0-9A-Fa-f]+'|\"[^\"]*\"|'[^']*'|[+-]?(?:\d+(?:\.\d+)?|\.\d+)", rest)
                    c = FieldDef(88, name)
                    c.cond_values = vals
                    stack[-1].children.append(c)
                continue
            pic_m = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?([^\s]+)", rest, re.I)
            val_m = re.search(r"\bVALUE\s+(?:IS\s+)?(\"[^\"]*\"|'[^']*'|[+-]?\.\d+|[A-Za-z0-9_+-]+(?:\.\d+)?)", rest, re.I)
            odo_m = re.search(r"\bOCCURS\s+\d+\s+TO\s+(\d+)\s+TIMES?", rest, re.I)
            occ_m = None if odo_m else re.search(r"\bOCCURS\s+(\d+)\s+TIMES?", rest, re.I)
            red_m = re.search(r"\bREDEFINES\s+([A-Za-z0-9_-]+)", rest, re.I)
            node = FieldDef(
                lvl, name,
                pic=pic_m.group(1) if pic_m else "",
                value=val_m.group(1) if val_m else "",
                occurs=int(occ_m.group(1)) if occ_m else 1,
                redefines=red_m.group(1) if red_m else "",
                usage=parse_pic_usage(rest),
            )
            if odo_m and node.go_type == "string" and node.pic_byte_len == 1:
                node.pic_byte_len = int(odo_m.group(1))
            while stack and stack[-1].level >= lvl:
                stack.pop()
            if stack:
                stack[-1].children.append(node)
            else:
                roots.append(node)
            stack.append(node)
        return roots

    def emit_structs(self, roots: list[FieldDef], structs_out: list[str], sym_map: dict,
                     used_structs: set[str], root_var: str = "", is_linkage: bool = False,
                     struct_prefix: str = ""):
        def _unique_sname(base: str) -> str:
            cand, idx = base, 2
            while cand in used_structs:
                cand = f"{base}_{idx}"
                idx += 1
            used_structs.add(cand)
            return cand

        def _build_struct(node: FieldDef, struct_name: str, access_prefix: str, root_cobol_name: str = ''):
            lines = [f"type {struct_name} struct {{"]
            seen_fields = set()
            for ch in node.children:
                if ch.level == 88:
                    continue
                fname = ch.go_name
                if fname in seen_fields:
                    self._filler_seq += 1
                    fname = f"{fname}_{self._filler_seq}"
                seen_fields.add(fname)
                if ch.children and any(x.level != 88 for x in ch.children):
                    sub_type = _unique_sname(f"{struct_name}_{fname}")
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    r_tag = ' `cobol:"redefines"`' if ch.redefines else ""
                    lines.append(f"    {fname} {arr}{sub_type}{r_tag}")
                    sub_prefix = f"{access_prefix}.{fname}" if access_prefix else fname
                    if ch.occurs > 1:
                        sub_prefix += "[_OCC_]"
                    _build_struct(ch, sub_type, sub_prefix, root_cobol_name)
                    g_entry = (sub_prefix, "struct", 0, sub_type, ch.occurs > 1, sub_prefix, 0)
                    sym_map[ch.cobol_name] = g_entry
                    sym_map[f"{node.cobol_name}__OF__{ch.cobol_name}"] = g_entry
                    if root_cobol_name:
                        sym_map[f"{root_cobol_name}__OF__{ch.cobol_name}"] = g_entry
                    for sub in ch.children:
                        if sub.level == 88 and sub.cond_values:
                            cmp_parts = []
                            for v in sub.cond_values:
                                mv = re.match(r"^[Xx]'([0-9A-Fa-f]+)'$", v.strip())
                                if mv:
                                    cmp_parts.append(f'cobolHexEq(&{sub_prefix}, "{mv.group(1)}")')
                                else:
                                    cmp_parts.append(f"(cobolGroupStr({sub_prefix}) == {self._literal_to_go(v, 'string')})")
                            sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, sub_prefix, "")
                else:
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    ch_gt = "int64" if ch.go_type == "struct" else ch.go_type
                    r_tag = ' `cobol:"redefines"`' if ch.redefines else ""
                    lines.append(f"    {fname} {arr}{ch_gt}{r_tag}")
                    full = f"{access_prefix}.{fname}" if access_prefix else fname
                    if ch.occurs > 1:
                        full += "[_OCC_]"
                    entry = (full, ch.go_type, ch.scale, "", ch.occurs > 1 or ("[_OCC_]" in full), full, ch.max_abs)
                    sym_map[ch.cobol_name] = entry
                    sym_map[f"{node.cobol_name}__OF__{ch.cobol_name}"] = entry
                    if root_cobol_name:
                        sym_map[f"{root_cobol_name}__OF__{ch.cobol_name}"] = entry
                    self._digits_map[full] = ch.pic_digits
                    if getattr(ch, "edited_pic", ""):
                        self._edited_pics_map[full] = ch.edited_pic
                    for sub in ch.children:
                        if sub.level == 88 and sub.cond_values:
                            cmp_parts = [f"({full} == {self._literal_to_go(v, ch.go_type)})" for v in sub.cond_values]
                            v0 = re.split(r"\s+THRU\s+", str(sub.cond_values[0]), maxsplit=1, flags=re.I)[0].strip()
                            sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, full, self._literal_to_go(v0, ch.go_type))
            lines.append("}")
            structs_out.append("\n".join(lines))

        for r in roots:
            var_name = root_var or to_go_ident(r.cobol_name, export=False)
            if r.children and any(x.level != 88 for x in r.children):
                sname = _unique_sname(f"{struct_prefix}{r.go_name}")
                _build_struct(r, sname, var_name, r.cobol_name)
                sym_map[r.cobol_name] = (var_name, "struct", 0, sname, r.occurs > 1, var_name, 0)
            else:
                if is_linkage:
                    full_sc = f"(*{var_name})"
                else:
                    full_sc = f"ws.{r.go_name}" if root_var == "ws" else var_name
                sym_map[r.cobol_name] = (full_sc, r.go_type, r.scale, "", r.occurs > 1, var_name, r.max_abs)
                for sub in r.children:
                    if sub.level == 88 and sub.cond_values:
                        cmp_parts = [f"({full_sc} == {self._literal_to_go(v, r.go_type)})" for v in sub.cond_values]
                        v0 = re.split(r"\s+THRU\s+", str(sub.cond_values[0]), maxsplit=1, flags=re.I)[0].strip()
                        sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, full_sc, self._literal_to_go(v0, r.go_type))

    def _parse_file_control(self, code: str) -> dict:
        fc = {}
        m_env = re.search(r"(?is)FILE-CONTROL\.(.*?)(?:DATA\s+DIVISION|WORKING-STORAGE|PROCEDURE\s+DIVISION)", code)
        if not m_env:
            return fc
        for sent in self.tokenize_sentences(m_env.group(1)):
            m_sel = re.match(r"^SELECT\s+([A-Za-z0-9_-]+)\s+(.+)$", sent, re.I)
            if not m_sel:
                continue
            fname = m_sel.group(1).upper()
            rest = m_sel.group(2)
            m_dd = re.search(r"ASSIGN\s+(?:TO\s+)?(?:UT-S-)?([A-Za-z0-9_-]+)", rest, re.I)
            m_org = re.search(r"ORGANIZATION\s+(?:IS\s+)?(INDEXED|SEQUENTIAL)", rest, re.I)
            m_acc = re.search(r"ACCESS\s+(?:MODE\s+)?(?:IS\s+)?(RANDOM|DYNAMIC|SEQUENTIAL)", rest, re.I)
            m_pk = re.search(r"(?<!ALTERNATE\s)RECORD\s+KEY\s+(?:IS\s+)?([A-Za-z0-9_-]+)", rest, re.I)
            m_ak = re.search(r"ALTERNATE\s+RECORD\s+KEY\s+(?:IS\s+)?([A-Za-z0-9_-]+)", rest, re.I)
            m_st = re.search(r"FILE\s+STATUS\s+(?:IS\s+)?([A-Za-z0-9_-]+)", rest, re.I)
            fc[fname] = {
                "dd": (m_dd.group(1).upper() if m_dd else fname),
                "indexed": bool(m_org and m_org.group(1).upper() == "INDEXED"),
                "random": bool(m_acc and m_acc.group(1).upper() in ("RANDOM", "DYNAMIC")),
                "pk": m_pk.group(1).upper() if m_pk else "",
                "ak": m_ak.group(1).upper() if m_ak else "",
                "status": m_st.group(1).upper() if m_st else "",
                "fd_recs": [],
            }
        return fc

    def _parse_fd_map(self, file_sec: str, fc: dict) -> dict:
        rec_to_file = {}
        parts = re.split(r"(?im)^\s*FD\s+([A-Za-z0-9_-]+)\b", file_sec)
        for i in range(1, len(parts), 2):
            fd_name = parts[i].upper().strip()
            body = parts[i + 1] if i + 1 < len(parts) else ""
            # Pula clausulas da FD (ate primeiro 01)
            m_01 = re.search(r"(?m)^\s*01\s+", body)
            if not m_01:
                continue
            items = self.parse_data_items(body[m_01.start():])
            for it in items:
                rec_to_file[it.cobol_name] = fd_name
                if fd_name in fc:
                    fc[fd_name]["fd_recs"].append(it.cobol_name)
        return rec_to_file

    def _extract_layout_ex(self, node: FieldDef) -> tuple[list[int], list[bool], list[str]]:
        widths, signed, usages = [], [], []
        def _walk(n: FieldDef, is_root: bool = False):
            if n.level == 88: return
            if not is_root and n.redefines: return
            reps = 1 if is_root else n.occurs
            if n.children and any(x.level != 88 for x in n.children):
                for _ in range(reps):
                    for ch in n.children:
                        _walk(ch, False)
            else:
                for _ in range(reps):
                    widths.append(n.pic_byte_len)
                    signed.append(n.is_signed)
                    usages.append(n.usage)
        _walk(node, True)
        return widths, signed, usages

    def _extract_layout(self, node: FieldDef) -> tuple[list[int], list[bool]]:
        w, s, _ = self._extract_layout_ex(node)
        return w, s

    def _pack_args_for(self, cob_name: str) -> tuple[str, str, str, bool]:
        k = re.sub(r"\([^)]*\)$", "", cob_name.strip()).upper()
        ex = self._layout_ex_map.get(k)
        if not ex and "__OF__" in k:
            ex = self._layout_ex_map.get(k.split("__OF__", 1)[1])
        if ex and ex[0]:
            w, s, u = ex
        else:
            w, s = self._layout_map.get(k, ([], []))
            u = ["D"] * len(w)
        if not w:
            return "", "", "", False
        w_go = "[]int{" + ", ".join(str(x) for x in w) + "}"
        s_go = "[]bool{" + ", ".join("true" if b else "false" for b in s) + "}"
        has_bin = any(x != "D" for x in u)
        u_go = "[]string{" + ", ".join(f'"{x}"' for x in u) + "}" if has_bin else ""
        return w_go, s_go, u_go, has_bin

    def _group_pack_expr(self, cob_name: str, go_ref: str) -> str:
        w_go, s_go, u_go, has_bin = self._pack_args_for(cob_name)
        if w_go:
            if has_bin:
                return f"cobolPackFixedEx(&{go_ref}, {w_go}, {s_go}, {u_go})"
            return f"cobolPackFixed(&{go_ref}, {w_go}, {s_go})"
        return f"cobolGroupStr({go_ref})"

    def _emit_redef_hooks(self, ref: str, out: list[str], pad: str):
        if not ref:
            return
        seen = set()
        pref = ref + "."
        for k, hooks in self._redef_hooks.items():
            if k == ref or k.startswith(pref):
                for h in hooks:
                    if h not in seen:
                        seen.add(h)
                        out.append(f"{pad}{h}")

    def _field_offset_in_fd(self, fd_nodes: list[FieldDef], target_name: str) -> tuple[int, int]:
        for root in fd_nodes:
            off = 0
            found = None
            def _walk(n: FieldDef):
                nonlocal off, found
                if n.level == 88 or found is not None: return
                if n.cobol_name == target_name:
                    # Calcula largura total desse no
                    w_list, _ = self._extract_layout(n)
                    found = (off, sum(w_list))
                    return
                if n.children and any(x.level != 88 for x in n.children):
                    for _ in range(n.occurs):
                        for ch in n.children:
                            _walk(ch)
                else:
                    off += n.pic_byte_len * n.occurs
            _walk(root)
            if found is not None:
                return found
        return 0, 0

    def _split_sections(self, code: str) -> dict[str, str]:
        marks = list(re.finditer(
            r"(?is)^\s*(IDENTIFICATION\s+DIVISION|ENVIRONMENT\s+DIVISION|DATA\s+DIVISION|"
            r"FILE\s+SECTION|WORKING-STORAGE\s+SECTION|LOCAL-STORAGE\s+SECTION|LINKAGE\s+SECTION|"
            r"PROCEDURE\s+DIVISION\b[^.]*)\.",
            code, re.M,
        ))
        secs = {}
        for i, m in enumerate(marks):
            hdr = re.sub(r"\s+", " ", m.group(1)).strip()
            up_hdr = hdr.upper()
            key = "PROCEDURE DIVISION" if up_hdr.startswith("PROCEDURE DIVISION") else up_hdr
            start = m.end()
            end = marks[i + 1].start() if i + 1 < len(marks) else len(code)
            secs[key] = code[start:end]
            if key == "PROCEDURE DIVISION":
                secs["PROCEDURE_HEADER"] = hdr
        return secs

    def _strip_leading_zeros(self, num_str: str) -> str:
        sign = ""
        s = num_str
        if s.startswith(("+", "-")):
            sign = "-" if s[0] == "-" else ""
            s = s[1:]
        s = s.lstrip("0") or "0"
        return sign + s

    def _scaled_int_literal(self, num_str: str, scale: int) -> str:
        try:
            d = Decimal(num_str) * (Decimal(10) ** scale)
            return str(int(d))
        except Exception:
            return self._strip_leading_zeros(num_str.split(".")[0]) if "." in num_str else self._strip_leading_zeros(num_str)

    def _collect_ws_inits(self, nodes: list[FieldDef], sym_map: dict, out_inits: list[str], redef_pairs: list):
        by_name = {}
        def _index(ns):
            for x in ns:
                by_name[x.cobol_name] = x
                if x.children: _index(x.children)
        _index(nodes)

        def _leaf_paths(n: FieldDef, prefix: str = "") -> list[tuple[str, str, int]]:
            if n.level == 88:
                return []
            if n.children and any(x.level != 88 for x in n.children):
                res = []
                for idx in range(n.occurs):
                    suf = f"[{idx}]" if n.occurs > 1 else ""
                    for ch in n.children:
                        if ch.level == 88: continue
                        p_ch = f"{prefix}.{ch.go_name}" if prefix else ch.go_name
                        if ch.children and any(y.level != 88 for y in ch.children):
                            for sub_p, st, sc in _leaf_paths(ch, p_ch):
                                res.append((sub_p.replace(p_ch, p_ch + suf, 1), st, sc))
                        else:
                            if ch.occurs > 1:
                                for k in range(ch.occurs):
                                    res.append((f"{p_ch}[{k}]", ch.go_type, ch.scale))
                            else:
                                res.append((p_ch, ch.go_type, ch.scale))
                return res
            v = sym_map.get(n.cobol_name, ("", n.go_type, n.scale))[0]
            return [(v, n.go_type, n.scale)]

        def _walk(ns: list[FieldDef]):
            for n in ns:
                if n.level == 88: continue
                if n.redefines and n.redefines in by_name:
                    redef_pairs.append((n, by_name[n.redefines]))
                if n.children and any(x.level != 88 for x in n.children):
                    _walk(n.children)
                elif n.value and n.cobol_name in sym_map:
                    vpath, gtype, scale, _, is_arr, _, _ = sym_map[n.cobol_name]
                    if not is_arr and "[_OCC_]" not in vpath:
                        if gtype == "int64" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", n.value.strip()):
                            out_inits.append(f"    {vpath} = {self._scaled_int_literal(n.value.strip(), scale)}")
                        else:
                            out_inits.append(f"    {vpath} = {self._val_expr(n.value, sym_map, gtype)}")
        _walk(nodes)

        # Popula tabelas REDEFINES estaticas e registra sync generico escalar <-> struct
        for dst_n, src_n in redef_pairs:
            if dst_n.cobol_name in sym_map and src_n.cobol_name in sym_map:
                dst_base = sym_map[dst_n.cobol_name][0]
                src_base = sym_map[src_n.cobol_name][0]
                if not src_n.children and not dst_n.children and src_n.go_type == "int64" and dst_n.go_type == "int64":
                    self._scalar_alias_sync.setdefault(src_base, []).append(dst_base)
                    self._scalar_alias_sync.setdefault(dst_base, []).append(src_base)
                if not src_n.children and src_n.go_type == "int64" and dst_n.children:
                    kids = [c for c in dst_n.children if c.level != 88 and c.go_type == "int64" and c.pic_digits > 0]
                    if kids and sum(c.pic_digits for c in kids) == src_n.pic_digits:
                        total_d = src_n.pic_digits
                        pos_d = 0
                        entries = []
                        for c in kids:
                            rem_after = total_d - (pos_d + c.pic_digits)
                            entries.append((f"{dst_base}.{c.go_name}", 10 ** rem_after, 10 ** c.pic_digits, c.pic_digits))
                            pos_d += c.pic_digits
                        self._scalar_redef_sync[src_base] = entries
                if src_n.children and dst_n.children:
                    # Coleta folhas reais com paths completos
                    d_leaves, s_leaves = [], []
                    def _collect(node, cur_p, acc):
                        for ch in node.children:
                            if ch.level == 88: continue
                            if ch.occurs > 1:
                                for i in range(ch.occurs):
                                    np = f"{cur_p}.{ch.go_name}[{i}]"
                                    if ch.children and any(x.level != 88 for x in ch.children):
                                        _collect(ch, np, acc)
                                    else:
                                        acc.append((np, ch.go_type))
                            else:
                                np = f"{cur_p}.{ch.go_name}"
                                if ch.children and any(x.level != 88 for x in ch.children):
                                    _collect(ch, np, acc)
                                else:
                                    acc.append((np, ch.go_type))
                    _collect(dst_n, dst_base, d_leaves)
                    _collect(src_n, src_base, s_leaves)
                    for (dp, dt), (sp, st) in zip(d_leaves, s_leaves):
                        if dt == st:
                            out_inits.append(f"    {dp} = {sp}")
                    dw, ds, du, db = self._pack_args_for(dst_n.cobol_name)
                    sw, ss, su, sb = self._pack_args_for(src_n.cobol_name)
                    if dw and sw:
                        pack_s = f"cobolPackFixedEx(&{src_base}, {sw}, {ss}, {su})" if sb else f"cobolPackFixed(&{src_base}, {sw}, {ss})"
                        pack_d = f"cobolPackFixedEx(&{dst_base}, {dw}, {ds}, {du})" if db else f"cobolPackFixed(&{dst_base}, {dw}, {ds})"
                        to_d = f"cobolUnpackFixedEx({pack_s}, &{dst_base}, {dw}, {ds}, {du})" if db else f"cobolUnpackFixed({pack_s}, &{dst_base}, {dw}, {ds})"
                        to_s = f"cobolUnpackFixedEx({pack_d}, &{src_base}, {sw}, {ss}, {su})" if sb else f"cobolUnpackFixed({pack_d}, &{src_base}, {sw}, {ss})"
                        self._redef_hooks.setdefault(src_base, []).append(to_d)
                        self._redef_hooks.setdefault(dst_base, []).append(to_s)
                        for sp, _ in s_leaves:
                            self._redef_hooks.setdefault(sp, []).append(to_d)
                        for dp, _ in d_leaves:
                            self._redef_hooks.setdefault(dp, []).append(to_s)
                # Sincronizacao bidirecional scalar string <-> struct (ex: DB2-FORMAT-TS <-> FILLER REDEFINES)
                if ((not src_n.children and src_n.go_type == "string" and dst_n.children) or
                        (not dst_n.children and dst_n.go_type == "string" and src_n.children)):
                    sc_base = src_base if not src_n.children else dst_base
                    st_node = dst_n if not src_n.children else src_n
                    st_base = dst_base if not src_n.children else src_base
                    st_w, st_s, st_u, st_b = self._pack_args_for(st_node.cobol_name)
                    if st_w:
                        pack_e = f"cobolPackFixedEx(&{st_base}, {st_w}, {st_s}, {st_u})" if st_b else f"cobolPackFixed(&{st_base}, {st_w}, {st_s})"
                        unpack_e = f"cobolUnpackFixedEx({sc_base}, &{st_base}, {st_w}, {st_s}, {st_u})" if st_b else f"cobolUnpackFixed({sc_base}, &{st_base}, {st_w}, {st_s})"
                        self._redef_hooks.setdefault(sc_base, []).append(unpack_e)
                        self._redef_hooks.setdefault(st_base, []).append(f"{sc_base} = {pack_e}")
                        st_leaves = []
                        def _collect_s(node, cur_p, acc):
                            for ch in node.children:
                                if ch.level == 88: continue
                                if ch.occurs > 1:
                                    for i in range(ch.occurs):
                                        np = f"{cur_p}.{ch.go_name}[{i}]"
                                        if ch.children and any(x.level != 88 for x in ch.children):
                                            _collect_s(ch, np, acc)
                                        else:
                                            acc.append(np)
                                else:
                                    np = f"{cur_p}.{ch.go_name}"
                                    if ch.children and any(x.level != 88 for x in ch.children):
                                        _collect_s(ch, np, acc)
                                    else:
                                        acc.append(np)
                        _collect_s(st_node, st_base, st_leaves)
                        for lp in st_leaves:
                            self._redef_hooks.setdefault(lp, []).append(f"{sc_base} = {pack_e}")
                # Sincronizacao scalar string <-> scalar int64 (ex: WS-ID-X REDEFINES WS-ID-N)
                if not src_n.children and not dst_n.children and src_n.go_type != dst_n.go_type:
                    s_ref = src_base if src_n.go_type == "string" else dst_base
                    n_ref = dst_base if src_n.go_type == "string" else src_base
                    n_node = dst_n if src_n.go_type == "string" else src_n
                    w_n = max(1, n_node.pic_digits or n_node.pic_byte_len)
                    sig_n = "true" if n_node.is_signed else "false"
                    self._redef_hooks.setdefault(s_ref, []).append(f"{n_ref} = cobolNumval({s_ref})")
                    self._redef_hooks.setdefault(n_ref, []).append(f"{s_ref} = cobolFormatZoned({n_ref}, {w_n}, {sig_n})")

    def _literal_to_go(self, tok: str, target_type: str = "int64") -> str:
        up = tok.upper()
        if up in ("SPACES", "SPACE"):
            return '""' if target_type == "string" else "0"
        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"
        if up in ("LOW-VALUE", "LOW-VALUES", "HIGH-VALUE", "HIGH-VALUES"):
            return '""' if target_type == "string" else "0"
        if tok.startswith('"') or tok.startswith("'"):
            return '"' + tok[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '"'
        if re.match(r"^[+-]?\d+$", tok):
            return self._strip_leading_zeros(tok)
        return tok

    def _normalize_qualified(self, text: str) -> str:
        def _nq_seg(seg: str) -> str:
            seg = re.sub(r"\bLENGTH\s+OF\s+([A-Za-z0-9_-]+)\b", "0", seg, flags=re.I)
            seg = re.sub(r"\bADDRESS\s+OF\s+([A-Za-z0-9_-]+)\b", "0", seg, flags=re.I)
            return re.sub(r"\b([A-Za-z0-9_-]+)\s+(?:OF|IN)\s+([A-Za-z0-9_-]+)\b", r"\2__OF__\1", seg, flags=re.I)
        return "".join(part if part.startswith(('"', chr(39))) else _nq_seg(part) for part in re.split(r'("[^"]*"|\x27[^\x27]*\x27)', text))

    def _resolve_ref(self, ref: str, sym_map: dict) -> tuple[str, str]:
        ref = self._normalize_qualified(ref)
        up_raw = ref.strip().upper()
        if up_raw == "RETURN-CODE":
            return "returnCode", "int64"
        m_sub = re.match(r"^([A-Za-z0-9_-]+)\s*\((.+)\)$", ref.strip())
        if m_sub:
            base = m_sub.group(1).upper()
            inner = m_sub.group(2).strip()
            if base in sym_map:
                vpath, gtype, _, _, is_arr, _, _ = sym_map[base]
                if ":" in inner:
                    a, b = [x.strip() for x in inner.split(":", 1)]
                    ga = self._arith_expr(a, sym_map)
                    gb = self._arith_expr(b, sym_map) if b else "0"
                    return f"cobolSubstr({vpath}, {ga}, {gb})", "string"
                if is_arr or "[_OCC_]" in vpath:
                    subs = [x.strip() for x in re.split(r"[\s,]+", inner) if x.strip()]
                    cur_p = vpath
                    for s_idx in subs:
                        gi = self._arith_expr(s_idx, sym_map)
                        if "[_OCC_]" in cur_p:
                            arr_base = cur_p.split("[_OCC_]", 1)[0]
                            cur_p = cur_p.replace("[_OCC_]", f"[cobolIdx({gi}, len({arr_base}))]", 1)
                        elif is_arr:
                            cur_p = f"{cur_p}[cobolIdx({gi}, len({cur_p}))]"
                    cur_p = cur_p.replace("[_OCC_]", "[0]")
                    return cur_p, gtype
                return vpath, gtype
        if up_raw in sym_map:
            vp, gt = sym_map[up_raw][0], sym_map[up_raw][1]
            return (vp.replace("[_OCC_]", "[0]") if "[_OCC_]" in vp else vp), gt
        return "", ""

    def _val_expr(self, tok: str, sym_map: dict, target_type: str = "") -> str:
        t = tok.strip()
        up = t.upper()
        if up in ("SPACES", "SPACE"):
            return "0" if target_type == "int64" else '""'
        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"
        if up in ("LOW-VALUE", "LOW-VALUES", "HIGH-VALUE", "HIGH-VALUES", "QUOTE", "QUOTES"):
            return "0" if target_type == "int64" else '""'
        if up == "TRUE":
            return "true"
        if up == "FALSE":
            return "false"
        if t.startswith('"') or t.startswith("'"):
            return '"' + t[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '"'
        if re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", t):
            if target_type == "int64" or "." not in t:
                return self._scaled_int_literal(t, 0)
            return t
        if up.startswith("FUNCTION "):
            fres = self._expand_functions(t, sym_map)
            if target_type == "int64" and ("cobolSubstr(" in fres or "cobolCurrentDate(" in fres or "strings." in fres):
                return f"cobolNumval({fres})"
            return fres
        resolved, rtype = self._resolve_ref(t, sym_map)
        if resolved:
            if rtype == "struct" and target_type in ("string", "int64"):
                packed = self._group_pack_expr(t, resolved)
                return f"cobolNumval({packed})" if target_type == "int64" else packed
            if target_type == "int64" and rtype == "string":
                return f"cobolNumval({resolved})"
            if target_type == "string" and rtype == "int64":
                return f"fmt.Sprint({resolved})"
            return resolved
        return "0" if target_type == "int64" else '""'

    def _expand_functions(self, text: str, sym_map: dict) -> str:
        s = re.sub(r"\bFUNCTION\s+CURRENT-DATE\s*\(\s*([^:)]+)\s*:\s*([^)]+)\s*\)", r"cobolSubstr(cobolCurrentDate(), \1, \2)", text, flags=re.I)
        s = re.sub(r"\bFUNCTION\s+CURRENT-DATE\b", "cobolCurrentDate()", s, flags=re.I)
        pat = re.compile(r"\bFUNCTION\s+([A-Za-z0-9-]+)\s*\(", re.I)
        while True:
            matches = list(pat.finditer(s))
            if not matches:
                break
            m = matches[-1]
            fn = m.group(1).upper()
            start_paren = m.end() - 1
            depth, i, in_q, end_paren = 0, start_paren, None, -1
            while i < len(s):
                ch = s[i]
                if ch in ('"', "'"):
                    in_q = None if in_q == ch else (ch if in_q is None else in_q)
                elif in_q is None:
                    if ch == "(": depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            end_paren = i; break
                i += 1
            if end_paren == -1:
                break
            arg_str = s[start_paren + 1:end_paren]
            args, cur, d, iq = [], [], 0, None
            for ch in arg_str:
                if ch in ('"', "'"):
                    iq = None if iq == ch else (ch if iq is None else iq)
                elif iq is None:
                    if ch == "(": d += 1
                    elif ch == ")": d -= 1
                    elif ch == "," and d == 0:
                        args.append("".join(cur).strip()); cur = []; continue
                cur.append(ch)
            if cur:
                args.append("".join(cur).strip())
            if len(args) == 1 and fn in ("MOD", "REM", "MAX", "MIN"):
                parts_sp = [x for x in args[0].split() if x]
                if len(parts_sp) == 2:
                    args = parts_sp
            gargs = [self._arith_expr(a, sym_map) for a in args]
            if fn in ("MOD", "REM") and len(gargs) >= 2:
                rep = f"cobolMod({gargs[0]}, {gargs[1]})"
            elif fn in ("INTEGER", "INTEGER-PART") and len(gargs) >= 1:
                rep = f"int64({gargs[0]})"
            elif fn == "ABS" and len(gargs) >= 1:
                rep = f"cobolAbs({gargs[0]})"
            elif fn == "MAX" and len(gargs) >= 2:
                rep = f"cobolMax({gargs[0]}, {gargs[1]})"
            elif fn == "MIN" and len(gargs) >= 2:
                rep = f"cobolMin({gargs[0]}, {gargs[1]})"
            elif fn == "LENGTH" and len(gargs) >= 1:
                rep = f"int64(len({gargs[0]}))"
            elif fn == "NUMVAL" and len(gargs) >= 1:
                rep = f"cobolNumval({gargs[0]})"
            elif fn == "INTEGER-OF-DATE" and len(gargs) >= 1:
                rep = f"cobolIntOfDate({gargs[0]})"
            elif fn == "DATE-OF-INTEGER" and len(gargs) >= 1:
                rep = f"cobolDateOfInt({gargs[0]})"
            elif fn == "TRIM" and len(gargs) >= 1:
                rep = f"strings.TrimSpace({gargs[0]})"
            elif fn == "UPPER-CASE" and len(gargs) >= 1:
                rep = f"strings.ToUpper({gargs[0]})"
            elif fn == "LOWER-CASE" and len(gargs) >= 1:
                rep = f"strings.ToLower({gargs[0]})"
            else:
                rep = gargs[0] if gargs else "0"
            s = s[:m.start()] + rep + s[end_paren + 1:]
        return s

    def _arith_expr(self, expr_str: str, sym_map: dict) -> str:
        s = self._expand_functions(self._normalize_qualified(expr_str.strip()), sym_map)
        out, i, in_q = [], 0, None
        while i < len(s):
            ch = s[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                out.append(ch); i += 1; continue
            if in_q is not None:
                out.append(ch); i += 1; continue
            m_go = re.match(r"(?:ws|[a-z][A-Za-z0-9_]*)(?:\.[A-Z][A-Za-z0-9_]*(?:\[[^\]]+\])?)+", s[i:])
            if m_go:
                out.append(m_go.group(0)); i += len(m_go.group(0)); continue
            m = re.match(r"[A-Za-z][A-Za-z0-9_-]*(?:\([^)]*\))?", s[i:])
            if m and not (i > 0 and s[i-1] == "."):
                tok = m.group(0)
                if tok.startswith(("cobol", "strings.", "int64", "fmt.")):
                    out.append(tok); i += len(tok); continue
                up = tok.upper()
                if up in ("ZERO", "ZEROS", "ZEROES", "LOW-VALUE", "LOW-VALUES"):
                    out.append("0")
                elif up in ("SPACE", "SPACES"):
                    out.append('""')
                else:
                    ref, _ = self._resolve_ref(tok, sym_map)
                    out.append(ref if ref else "0")
                i += len(tok); continue
            m_num = re.match(r"\d+(?:\.\d+)?", s[i:])
            if m_num:
                num = m_num.group(0)
                out.append(num if "." in num else self._strip_leading_zeros(num))
                i += len(num); continue
            out.append(ch); i += 1
        return "".join(out).replace("**", "*")

    def _rat_expr(self, expr_str: str, sym_map: dict) -> str | None:
        """Converte expressao aritmetica em *big.Rat via Python AST para precisao multi-escala."""
        go_expr = self._arith_expr(expr_str, sym_map)
        path_scale = {v[0]: v[2] for v in sym_map.values() if v[0]}
        # Mapeia caminhos de array substituindo [...] se necessario
        try:
            tree = py_ast.parse(go_expr, mode="eval")
        except Exception:
            return None

        def _node_to_rat(node) -> str:
            if isinstance(node, py_ast.Expression):
                return _node_to_rat(node.body)
            if isinstance(node, py_ast.Constant) and isinstance(node.value, (int, float)):
                return f'cRatLit("{node.value}")'
            if isinstance(node, py_ast.UnaryOp):
                sub = _node_to_rat(node.operand)
                return f"cRatNeg({sub})" if isinstance(node.op, py_ast.USub) else sub
            if isinstance(node, py_ast.BinOp):
                L, R = _node_to_rat(node.left), _node_to_rat(node.right)
                if isinstance(node.op, py_ast.Add): return f"cRatAdd({L}, {R})"
                if isinstance(node.op, py_ast.Sub): return f"cRatSub({L}, {R})"
                if isinstance(node.op, py_ast.Mult): return f"cRatMul({L}, {R})"
                if isinstance(node.op, (py_ast.Div, py_ast.FloorDiv)): return f"cRatDiv({L}, {R})"
                raise ValueError("op")
            if isinstance(node, py_ast.Call):
                # cobolMod / cobolAbs / int64 / etc. -> resultado inteiro escala 0
                src = py_ast.unparse(node)
                return f"cRat(int64({src}), 0)"
            if isinstance(node, (py_ast.Attribute, py_ast.Name, py_ast.Subscript)):
                src = py_ast.unparse(node)
                # Procura scale exato no sym_map
                sc = path_scale.get(src, 0)
                if sc == 0 and "[" in src:
                    base_p = re.sub(r"\[[^\]]+\]", "[_OCC_]", src)
                    sc = path_scale.get(base_p, 0)
                return f"cRat({src}, {sc})"
            raise ValueError("node")

        try:
            return _node_to_rat(tree)
        except Exception:
            return None

    def _split_bool_clauses(self, s: str) -> list[str]:
        parts, cur, depth, in_q, i = [], [], 0, None, 0
        while i < len(s):
            ch = s[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                cur.append(ch); i += 1; continue
            if in_q is None:
                if ch == "(": depth += 1
                elif ch == ")": depth = max(0, depth - 1)
                elif depth == 0:
                    m_op = re.match(r"(AND|OR)(?![A-Za-z0-9_-])", s[i:], re.I)
                    if m_op and (i == 0 or (not s[i-1].isalnum() and s[i-1] not in ("-", "_"))):
                        parts.append("".join(cur).strip())
                        parts.append(m_op.group(1).upper())
                        cur = []; i += len(m_op.group(0)); continue
            cur.append(ch); i += 1
        tail = "".join(cur).strip()
        if tail:
            parts.append(tail)
        return parts

    def _atomic_cond_to_go(self, atom: str, sym_map: dict, last_lhs: str, last_op: str) -> tuple[str, str, str]:
        s = atom.strip()
        while s.startswith("(") and s.endswith(")"):
            d, ok, iq = 0, True, None
            for idx, c in enumerate(s):
                if c in ('"', "'"):
                    iq = None if iq == c else (c if iq is None else iq)
                elif iq is None:
                    if c == "(": d += 1
                    elif c == ")": d -= 1
                    if d == 0 and idx < len(s) - 1: ok = False; break
            if ok:
                return f"({self._cond_to_go(s[1:-1], sym_map)})", last_lhs, last_op
            break

        if re.match(r"^NOT\s*\(", s, re.I):
            return f"!({self._cond_to_go(s[3:].strip(), sym_map)})", last_lhs, last_op

        m_not = re.match(r"^NOT\s+(.+)$", s, re.I)
        if m_not and not re.search(r"\bIS\s+NOT\b", s, re.I):
            inner = m_not.group(1).strip()
            up_in = inner.upper()
            if not re.search(r"(?:>=|<=|<>|!=|=|>|<|\bEQUAL\b|\bNUMERIC\b)", inner, re.I):
                g, ll, lo = self._atomic_cond_to_go(inner, sym_map, last_lhs, last_op)
                return f"!({g})", ll, lo

        m_num = re.match(r"^(.+?)\s+(?:IS\s+)?(NOT\s+)?NUMERIC$", s, re.I)
        if m_num:
            lhs = self._arith_expr(m_num.group(1), sym_map)
            neg = "!" if m_num.group(2) else ""
            return f"{neg}cobolIsNumeric({lhs})", lhs, "=="

        def _clean_unquoted(seg: str) -> str:
            seg = re.sub(r"(?<![A-Za-z0-9-])(?:IS|ARE|THAN|TO)(?![A-Za-z0-9-])", " ", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\s*(?:=|EQUAL(?![A-Za-z0-9-]))", "!=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\s*>", "<=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])NOT\s*<", ">=", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])EQUAL(?![A-Za-z0-9-])", "==", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])GREATER(?![A-Za-z0-9-])", ">", seg, flags=re.I)
            seg = re.sub(r"(?<![A-Za-z0-9-])LESS(?![A-Za-z0-9-])", "<", seg, flags=re.I)
            return seg
        s_clean = "".join(part if part.startswith(('"', "'")) else _clean_unquoted(part) for part in re.split(r'("[^"]*"|\'[^\']*\')', s))

        m_cmp = re.match(r"^(.+?)\s*(>=|<=|<>|!=|==|=|>|<)\s*(.+)$", s_clean)
        if m_cmp:
            lhs_raw, op_raw, rhs_raw = m_cmp.group(1).strip(), m_cmp.group(2), m_cmp.group(3).strip()
            go_op = {"=": "==", "<>": "!="}.get(op_raw, op_raw)
            _is_arith = lambda ex: bool(re.search(r"(\s[+\-*/]\s|[+*/]|cobol[A-Za-z]+\()", ex))
            lhs_go = self._arith_expr(lhs_raw, sym_map) if _is_arith(lhs_raw) else self._val_expr(lhs_raw, sym_map)
            lhs_type, lhs_scale = "", 0
            for v in sym_map.values():
                if v[0] == lhs_go:
                    lhs_type, lhs_scale = v[1], v[2]; break
            if lhs_type == "int64" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", rhs_raw):
                rhs_go = self._scaled_int_literal(rhs_raw, lhs_scale)
            elif lhs_type == "string" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", rhs_raw):
                rhs_go = f'"{rhs_raw}"'
            else:
                rhs_go = self._arith_expr(rhs_raw, sym_map) if _is_arith(rhs_raw) else self._val_expr(rhs_raw, sym_map, lhs_type)
            rhs_type = ""
            for v in sym_map.values():
                if v[0] == rhs_go:
                    rhs_type = v[1]; break
            if lhs_type == "struct" and (rhs_type == "string" or rhs_go.startswith('"')):
                lhs_go = f"cobolGroupStr({lhs_go})"
                lhs_type = "string"
            elif lhs_type == "int64" and rhs_type == "string":
                rhs_go = f"cobolNumval({rhs_go})"
            elif lhs_type == "string" and rhs_type == "int64":
                lhs_go = f"cobolNumval({lhs_go})"
            if go_op in ("==", "!=") and (lhs_type == "string" or rhs_go.startswith('"')):
                return f"strings.TrimRight({lhs_go}, \" \") {go_op} strings.TrimRight({rhs_go}, \" \")", lhs_go, go_op
            return f"{lhs_go} {go_op} {rhs_go}", lhs_go, go_op

        if last_lhs:
            lhs_type, lhs_scale = "", 0
            for v in sym_map.values():
                if v[0] == last_lhs:
                    lhs_type, lhs_scale = v[1], v[2]; break
            if re.match(r'^(".*"|\'.*\'|[+-]?(?:\d+(?:\.\d+)?|\.\d+)|SPACES?|ZEROS?|ZEROES?|LOW-VALUES?)$', s, re.I):
                if lhs_type == "int64" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", s):
                    return f"{last_lhs} {last_op} {self._scaled_int_literal(s, lhs_scale)}", last_lhs, last_op
                if lhs_type == "string" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", s):
                    return f"strings.TrimRight({last_lhs}, \" \") {last_op} \"{s}\"", last_lhs, last_op
                if last_op in ("==", "!=") and lhs_type == "string":
                    return f"strings.TrimRight({last_lhs}, \" \") {last_op} strings.TrimRight({self._val_expr(s, sym_map, lhs_type)}, \" \")", last_lhs, last_op
                return f"{last_lhs} {last_op} {self._val_expr(s, sym_map, lhs_type)}", last_lhs, last_op

        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op

        return "true", last_lhs, last_op

    def _cond_to_go(self, cond_str: str, sym_map: dict) -> str:
        expanded = self._expand_functions(self._normalize_qualified(cond_str.strip()), sym_map)
        parts = self._split_bool_clauses(expanded)
        out, last_lhs, last_op = [], "", "=="
        for p in parts:
            if p == "AND": out.append("&&")
            elif p == "OR": out.append("||")
            elif p:
                g, last_lhs, last_op = self._atomic_cond_to_go(p, sym_map, last_lhs, last_op)
                out.append(g)
        return " ".join(out) or "true"

    def _build_module_ast(self, cob_path: Path, shared_struct_names: set[str] | None = None, mod_prefix: str = ""):
        self._filler_seq = 0
        self._digits_map = {}
        self._edited_pics_map = {}
        self._scalar_redef_sync = {}
        self._scalar_alias_sync = {}
        self._layout_map = {}
        self._layout_ex_map = {}
        self._redef_hooks = {}
        raw = cob_path.read_text(encoding="utf-8", errors="ignore")
        mod_name = cob_path.stem.upper()
        cleaned = self.expand_copies(self.strip_comments(raw))
        secs = self._split_sections(cleaned)

        structs, used_structs = [], set(shared_struct_names or set())
        sym_map = {}

        self._file_ctrl = self._parse_file_control(cleaned)
        file_sec_txt = secs.get("FILE SECTION", "")
        self._rec_to_file = self._parse_fd_map(file_sec_txt, self._file_ctrl)
        file_items = self.parse_data_items(file_sec_txt)
        for fname, finfo in self._file_ctrl.items():
            finfo["pk_off"], finfo["pk_len"] = self._field_offset_in_fd(file_items, finfo["pk"]) if finfo["pk"] else (0, 0)
            finfo["ak_off"], finfo["ak_len"] = self._field_offset_in_fd(file_items, finfo["ak"]) if finfo["ak"] else (0, 0)
        ws_items = (
            file_items +
            self.parse_data_items(secs.get("WORKING-STORAGE SECTION", "")) +
            self.parse_data_items(secs.get("LOCAL-STORAGE SECTION", ""))
        )
        ws_struct_name = f"{mod_prefix}WorkingStorage"
        ws_fields_lines = [f"type {ws_struct_name} struct {{"]
        ws_inits, seen_ws, ws_valid_items = [], set(), []
        for item in ws_items:
            fname = item.go_name
            if fname in seen_ws: continue
            seen_ws.add(fname)
            ws_valid_items.append(item)
            def _reg_lay(n):
                if n.level != 88:
                    w_ex, s_ex, u_ex = self._extract_layout_ex(n)
                    self._layout_map[n.cobol_name] = (w_ex, s_ex)
                    self._layout_ex_map[n.cobol_name] = (w_ex, s_ex, u_ex)
                    for ch in n.children:
                        _reg_lay(ch)
            _reg_lay(item)
            if item.children and any(x.level != 88 for x in item.children):
                is_shared = bool(shared_struct_names and item.go_name in shared_struct_names)
                item_structs = []
                tmp_used = set() if is_shared else used_structs
                self.emit_structs([item], item_structs, sym_map, tmp_used, root_var=f"ws.{fname}", struct_prefix="" if is_shared else mod_prefix)
                if not is_shared:
                    structs.extend(item_structs)
                ws_fields_lines.append(f"    {fname} {sym_map[item.cobol_name][3]}")
            else:
                g_t = "int64" if item.go_type == "struct" else item.go_type
                ws_fields_lines.append(f"    {fname} {g_t}")
                full_ws = f"ws.{fname}"
                sym_map[item.cobol_name] = (full_ws, item.go_type, item.scale, "", False, full_ws, item.max_abs)
                for sub in item.children:
                    if sub.level == 88 and sub.cond_values:
                        cmp_parts = [f"({full_ws} == {self._literal_to_go(v, item.go_type)})" for v in sub.cond_values]
                        v0 = re.split(r"\s+THRU\s+", str(sub.cond_values[0]), maxsplit=1, flags=re.I)[0].strip()
                        sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, full_ws, self._literal_to_go(v0, item.go_type))
        ws_fields_lines.append("}")
        structs.insert(0, "\n".join(ws_fields_lines))
        redef_pairs = []
        self._collect_ws_inits(ws_valid_items, sym_map, ws_inits, redef_pairs)

        ls_items = self.parse_data_items(secs.get("LINKAGE SECTION", ""))
        for item in ls_items:
            def _reg_ls(n):
                if n.level != 88:
                    w_ex, s_ex, u_ex = self._extract_layout_ex(n)
                    self._layout_map[n.cobol_name] = (w_ex, s_ex)
                    self._layout_ex_map[n.cobol_name] = (w_ex, s_ex, u_ex)
                    for ch in n.children:
                        _reg_ls(ch)
            _reg_ls(item)
            var_n = to_go_ident(item.cobol_name, export=False)
            is_shared = bool(shared_struct_names and item.go_name in shared_struct_names)
            item_structs = []
            tmp_used = set() if is_shared else used_structs
            self.emit_structs([item], item_structs, sym_map, tmp_used, root_var=var_n, is_linkage=True, struct_prefix="" if is_shared else mod_prefix)
            if not is_shared:
                structs.extend(item_structs)

        proc_hdr = secs.get("PROCEDURE_HEADER", "")
        using_m = re.search(r"USING\s+(.+)$", proc_hdr, re.I)
        params_go, param_inits_main, call_args_main, seen_params, param_types = [], [], [], set(), []
        if using_m:
            for p_raw in using_m.group(1).split():
                p_cob = p_raw.strip(" ,;").upper()
                if p_cob in sym_map and p_cob not in seen_params:
                    seen_params.add(p_cob)
                    _, gtype, _, sname, _, raw_p, _ = sym_map[p_cob]
                    t_ref = sname if sname else gtype
                    params_go.append(f"{raw_p} *{t_ref}")
                    param_inits_main.append(f"    var arg_{raw_p} {t_ref}")
                    call_args_main.append(f"&arg_{raw_p}")
                    param_types.append(t_ref)

        local_linkage_decls = []
        for item in ls_items:
            if item.cobol_name not in seen_params and item.cobol_name in sym_map:
                _, gtype, _, sname, _, raw_p, _ = sym_map[item.cobol_name]
                t_ref = sname if sname else ("int64" if gtype == "struct" else gtype)
                local_linkage_decls.append(f"    var {raw_p} {t_ref}; _ = {raw_p}")
        proc_body = secs.get("PROCEDURE DIVISION", "")
        self._warnings = []
        if "DIBSTAT" not in sym_map and re.search(r"\bDIBSTAT\b", proc_body, re.I):
            local_linkage_decls.append('    var cobolDibstat string = "  "; _ = cobolDibstat')
            sym_map["DIBSTAT"] = ("cobolDibstat", "string", 2, "", False, "cobolDibstat", 0)
        lines = self._tokenize_proc_lines(proc_body, sym_map=sym_map)
        body_go = self._emit_proc_go(lines, sym_map, mod_name=mod_name)
        fn_name = f"Executar_{to_go_ident(mod_name)}"

        clean_id = to_go_ident(mod_name)
        is_core_module = bool(mod_prefix and not mod_prefix.startswith("Tst_"))
        ws_var_decl = (
            f"var ws_{clean_id} {ws_struct_name}\n"
            f"var wsInit_{clean_id} bool\n"
            f"func init() {{ cobolRegisterReset(func() {{ ws_{clean_id} = {ws_struct_name}{{}}; wsInit_{clean_id} = false }}) }}"
        ) if is_core_module else ""
        ws_local_or_static = (
            f"    if !wsInit_{clean_id} {{\n        wsInit_{clean_id} = true\n        ws := &ws_{clean_id}\n"
            + ("\n".join("    " + l for l in ws_inits) + "\n" if ws_inits else "")
            + "        _ = ws\n    }\n    ws := &ws_" + clean_id
        ) if is_core_module else (
            f"    var ws {ws_struct_name}\n" + ("\n".join(ws_inits) if ws_inits else "")
        )
        func_src = "\n".join([
            ws_var_decl,
            f"func {fn_name}({', '.join(params_go)}) (returnCode int64) {{",
            ws_local_or_static,
            "    _ = ws",
            "\n".join(local_linkage_decls) if local_linkage_decls else "",
            "    goback := false; _ = goback",
            "    cobolSizeErr := false; _ = cobolSizeErr",
            "    cobolIoErr := false; _ = cobolIoErr",
            body_go,
            "    return returnCode",
            "}",
        ])
        return {
            "mod_name": mod_name,
            "fn_name": fn_name,
            "structs": structs,
            "func_src": func_src,
            "param_inits_main": param_inits_main,
            "call_args_main": call_args_main,
            "param_types": param_types,
            "sym_map": sym_map,
        }


    def _emit_main_parm_bind(self, info: dict) -> str:
        inits = "\n".join(info.get("param_inits_main", []))
        if "ExternalParms" in inits or "ParmDate" in "\n".join(info.get("structs", [])):
            return """    {
        parm := ""
        if len(os.Args) > 1 && strings.TrimSpace(os.Args[1]) != "" {
            parm = strings.TrimSpace(os.Args[1])
        } else if ep := os.Getenv("COBOL_PARM"); ep != "" {
            parm = strings.TrimSpace(ep)
        } else if ep := os.Getenv("PARM"); ep != "" {
            parm = strings.TrimSpace(ep)
        }
        if parm == "" { parm = "2022071800" }
        if len(parm) < 10 { parm = parm + strings.Repeat("0", 10-len(parm)) } else if len(parm) > 10 { parm = parm[:10] }
        arg_externalParms.ParmLength = int64(len(parm))
        arg_externalParms.ParmDate = parm
    }"""
        return ""

    def transpile_module(self, cob_path: Path) -> tuple[str, str]:
        info = self._build_module_ast(cob_path)
        code_parts = [
            RUNTIME_GO,
            "\n\n".join(info["structs"]),
            "",
            info["func_src"],
            "",
            "func main() {",
            "\n".join(info["param_inits_main"]),
            self._emit_main_parm_bind(info),
            f"    rc := {info['fn_name']}({', '.join(info['call_args_main'])})",
            f'    fmt.Println("[CERTIFICADO GO] {info["mod_name"]} OK")',
            "    if rc != 0 { os.Exit(int(rc)) }",
            "}",
        ]
        if getattr(self, "_warnings", None):
            import sys as _sys
            print(f"[MEA WARN] {info['mod_name']}: {len(self._warnings)} statement(s) nao tratados/avisos: {self._warnings[:3]}", file=_sys.stderr)
        return info["mod_name"], "\n".join(p for p in code_parts if p is not None)

    def _split_inline_clauses(self, line: str) -> list[str]:
        line = line.strip()
        if not line:
            return []

        # 1) Quebra múltiplas sentenças terminadas por '.' na mesma linha (fora de aspas e decimais)
        sents, buf, in_q, i = [], [], None, 0
        while i < len(line):
            ch = line[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                buf.append(ch)
            elif ch == "." and in_q is None:
                prv = line[i-1] if i > 0 else ""
                nxt = line[i+1] if i + 1 < len(line) else ""
                if nxt.isdigit():
                    buf.append(ch)
                elif nxt == " " and i + 2 < len(line):
                    buf.append(".")
                    s_part = "".join(buf).strip()
                    if s_part:
                        sents.append(s_part)
                    buf = []
                else:
                    buf.append(ch)
            else:
                buf.append(ch)
            i += 1
        tail = "".join(buf).strip()
        if tail:
            sents.append(tail)
        if len(sents) > 1:
            out_s = []
            for st in sents:
                out_s.extend(self._split_inline_clauses(st))
            return out_s

        # 2) ELSE inline
        m_else = re.match(r"^ELSE\s+(.+)$", line, re.I)
        if m_else:
            return ["ELSE"] + self._split_inline_clauses(m_else.group(1).strip())

        # 3) Cláusulas de erro no início
        up_exact = line.upper().strip()
        if up_exact in ("NOT ON SIZE ERROR", "ON SIZE ERROR", "NOT AT END", "AT END", "NOT INVALID KEY", "INVALID KEY"):
            return [up_exact]
        for kw in ("NOT ON SIZE ERROR", "ON SIZE ERROR", "NOT AT END", "AT END", "NOT INVALID KEY", "INVALID KEY"):
            m_err = re.match(rf"^({kw})\s+(.+)$", line, re.I)
            if m_err:
                return [m_err.group(1).upper()] + self._split_inline_clauses(m_err.group(2).strip())

        # 4) Cláusulas WHEN inline
        m_when = re.match(
            r"^(WHEN\s+(?:OTHER|.+?))\s+"
            r"((?:MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|CONTINUE|READ|WRITE|REWRITE|DELETE|OPEN|CLOSE|STRING|DISPLAY|EXEC)\b.+)$",
            line, re.I,
        )
        if m_when:
            return [m_when.group(1).strip()] + self._split_inline_clauses(m_when.group(2).strip())

        # 5) Scan fora de aspas para cláusulas de erro no meio da linha, IF inline ou múltiplos verbos
        verb_pat = re.compile(
            r"(?:NOT\s+ON\s+SIZE\s+ERROR|ON\s+SIZE\s+ERROR|NOT\s+AT\s+END|AT\s+END|NOT\s+INVALID\s+KEY|INVALID\s+KEY|"
            r"MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|ELSE|END-IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|"
            r"STOP\s+RUN|DISPLAY|GO\s+TO|CONTINUE|NEXT\s+SENTENCE|END-MULTIPLY|END-ADD|END-SUBTRACT|END-DIVIDE|END-COMPUTE|EXEC|END-EXEC)(?![A-Za-z0-9_-])",
            re.I
        )
        up_line = line.upper()
        is_if = up_line.startswith("IF ")
        is_exit_perf = up_line.startswith("EXIT PERFORM")

        in_q, idx = None, 0
        while idx < len(line):
            c = line[idx]
            if c in ('"', "'"):
                in_q = None if in_q == c else (c if in_q is None else in_q)
                idx += 1
                continue
            if in_q is None and idx > 0 and line[idx - 1].isspace():
                mv = verb_pat.match(line, idx)
                if mv:
                    kw_found = mv.group(0).upper()
                    if is_exit_perf and kw_found == "PERFORM":
                        idx += len(mv.group(0))
                        continue
                    left = line[:idx].strip()
                    if is_if and left.upper().endswith(" THEN"):
                        left = left[:-5].strip()
                    right = line[idx:].strip()
                    if left and right:
                        return [left] + self._split_inline_clauses(right)
            idx += 1

        return [line]

    def _tokenize_proc_lines(self, proc_text: str, sym_map: dict | None = None) -> list[str]:
        raw_lines = [ln.strip() for ln in proc_text.splitlines() if ln.strip()]
        merged = []
        starters = (
            "MOVE ", "IF ", "ELSE", "END-IF", "EVALUATE ", "WHEN ", "END-EVALUATE",
            "PERFORM ", "END-PERFORM", "ADD ", "SUBTRACT ", "MULTIPLY ", "DIVIDE ",
            "COMPUTE ", "INITIALIZE ", "GOBACK", "EXIT", "STOP ", "CALL ",
            "OPEN ", "CLOSE ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ",
            "STRING ", "END-STRING", "UNSTRING ", "SET ", "DISPLAY ", "CONTINUE",
            "GO TO ", "ALTER ", "NEXT SENTENCE", "EXIT PERFORM", "INSPECT ", "ACCEPT ", "ENTRY ",
            "ON SIZE ERROR", "NOT ON SIZE ERROR", "END-ADD", "END-SUBTRACT",
            "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE", "END-READ", "END-WRITE",
            "END-REWRITE", "END-DELETE", "END-START", "END-CALL", "AT END", "NOT AT END",
            "INVALID KEY", "NOT INVALID KEY", "EXEC ", "END-EXEC",
        )
        expanded_raw = []
        for ln in raw_lines:
            m_ps = re.match(r"^([A-Za-z0-9_-]+)\.\s+(.+)$", ln)
            if m_ps and m_ps.group(1).upper() not in SCOPE_TERMINATORS:
                expanded_raw.append(m_ps.group(1) + ".")
                expanded_raw.append(m_ps.group(2))
            else:
                expanded_raw.append(ln)
        for ln in expanded_raw:
            up = ln.upper()
            cand_name = up[:-1].strip()
            prev_up = merged[-1].upper().rstrip() if merged else ""
            in_open_call = (
                prev_up.startswith("CALL ")
                and not prev_up.endswith(".")
                and "END-CALL" not in prev_up
            )
            prev_toks = prev_up.split() if prev_up and not prev_up.endswith(".") else []
            prev_last = prev_toks[-1] if prev_toks else ""
            prev_dangling = prev_last in (
                "TO", "FROM", "INTO", "BY", "GIVING", "USING", "THAN", "AND", "OR",
                "OF", "IN", "ON", "AT", "WITH", "THRU", "THROUGH", "UNTIL", "VARYING",
                "=", "+", "-", "*", "/", ",",
            )
            in_sym_map = bool(sym_map) and (cand_name in sym_map)
            is_para = (
                bool(re.match(r"^[A-Z0-9_-]+\.$", up))
                and cand_name not in SCOPE_TERMINATORS
                and not in_open_call
                and not prev_dangling
                and not in_sym_map
            )
            if is_para or up.startswith(starters) or up.rstrip(".") in SCOPE_TERMINATORS or not merged:
                merged.append(ln)
            else:
                merged[-1] += " " + ln
        final_lines = []
        for m in merged:
            final_lines.extend(self._split_inline_clauses(m))
        return final_lines

    def _emit_display(self, rest: str, sym_map: dict, pad: str) -> str:
        rest = self._normalize_qualified(rest)
        toks = re.findall(r'"[^"]*"|\'[^\']*\'|[A-Za-z0-9_()>\-]+', rest)
        parts = []
        for t in toks:
            if t.startswith('"') or t.startswith("'"):
                parts.append('"' + t[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '"')
            else:
                ref, gtype = self._resolve_ref(t, sym_map)
                if ref:
                    parts.append(self._group_pack_expr(t, ref) if gtype == "struct" else ref)
        if not parts:
            return f"{pad}// DISPLAY: {rest}"
        return f"{pad}fmt.Println(" + ", ".join(parts) + ")"

    def _emit_file_io(self, ln: str, sym_map: dict, pad: str) -> str:
        up = ln.upper().strip()
        op = up.split()[0]
        if op == "READ" and " NEXT" in up:
            op = "READ_NEXT"

        # 1) Mantem FILEIO0 do VAULT-CBS 100% intacto com cobolIsamOp
        if "LS-RECORD-AREA" in sym_map:
            tbl_map = {
                "ACCT-FILE": ("ACCT", "ws.AfAcctRec.AfAcctNumber", "ws.AfAcctRec.AfAcctData", "ws.WsAcctStatus"),
                "AF-ACCT-REC": ("ACCT", "ws.AfAcctRec.AfAcctNumber", "ws.AfAcctRec.AfAcctData", "ws.WsAcctStatus"),
                "CIF-FILE": ("CIF", "ws.CfCifRec.CfCustId", "ws.CfCifRec.CfCifData", "ws.WsCifStatus"),
                "CF-CIF-REC": ("CIF", "ws.CfCifRec.CfCustId", "ws.CfCifRec.CfCifData", "ws.WsCifStatus"),
                "TXN-FILE": ("TXN", "fmt.Sprint(ws.TfTxnRec.TfTxnKey)", "ws.TfTxnRec.TfTxnData", "ws.WsTxnStatus"),
                "TF-TXN-REC": ("TXN", "fmt.Sprint(ws.TfTxnRec.TfTxnKey)", "ws.TfTxnRec.TfTxnData", "ws.WsTxnStatus"),
                "GL-FILE": ("GL", "fmt.Sprint(ws.GfGlRec.GfGlKey)", "ws.GfGlRec.GfGlData", "ws.WsGlStatus"),
                "GF-GL-REC": ("GL", "fmt.Sprint(ws.GfGlRec.GfGlKey)", "ws.GfGlRec.GfGlData", "ws.WsGlStatus"),
                "HOLD-FILE": ("HOLD", "fmt.Sprint(ws.HfHoldRec.HfHoldKey)", "ws.HfHoldRec.HfHoldData", "ws.WsHoldStatus"),
                "HF-HOLD-REC": ("HOLD", "fmt.Sprint(ws.HfHoldRec.HfHoldKey)", "ws.HfHoldRec.HfHoldData", "ws.WsHoldStatus"),
                "AUDIT-FILE": ("AUDIT", "fmt.Sprint(ws.XfAuditRec.XfAuditKey)", "ws.XfAuditRec.XfAuditData", "ws.WsAuditStatus"),
                "XF-AUDIT-REC": ("AUDIT", "fmt.Sprint(ws.XfAuditRec.XfAuditKey)", "ws.XfAuditRec.XfAuditData", "ws.WsAuditStatus"),
            }
            klen_map = {"ACCT": 12, "CIF": 10, "TXN": 20, "GL": 14, "HOLD": 17, "AUDIT": 20}
            for k, (tbl, kexpr, dexpr, stexpr) in tbl_map.items():
                if k in up and dexpr in str(sym_map):
                    klen = klen_map[tbl]
                    ls_rec_ref = sym_map["LS-RECORD-AREA"][0]
                    has_ls_req = "LS-FIO-KEY" in sym_map
                    ls_key_ref = sym_map["LS-FIO-KEY"][0] if has_ls_req else ""
                    lines_io = []
                    if op in ("WRITE", "REWRITE") and "FROM " in up:
                        lines_io.append(f"{pad}{dexpr} = {ls_rec_ref}")
                        if has_ls_req:
                            k_src_expr = f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \" \")"
                            if not kexpr.startswith("fmt."):
                                lines_io.append(f"{pad}{kexpr} = cobolNumval(cobolSubstr({ls_rec_ref}, 1, {klen}))")
                                lines_io.append(f"{pad}if {kexpr} == 0 {{ {kexpr} = cobolNumval({k_src_expr}) }}")
                                k_go_use = f"fmt.Sprint({kexpr})"
                            else:
                                lines_io.append(f"{pad}_ = {k_src_expr}")
                                k_go_use = f"strings.TrimRight(cobolSubstr({ls_rec_ref}, 1, {klen}), \" \")"
                        else:
                            k_go_use = f"strings.TrimRight(cobolSubstr({ls_rec_ref}, 1, {klen}), \" \")"
                        lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                    elif op in ("READ", "READ_NEXT"):
                        k_go_use = f"fmt.Sprint({kexpr})" if not kexpr.startswith("fmt.") else (f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \" \")" if has_ls_req else kexpr)
                        ko_arg = f", &{ls_key_ref}" if (op == "READ_NEXT" and has_ls_req) else ""
                        lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr{ko_arg})')
                        if "INTO " in up:
                            lines_io.append(f"{pad}if !cobolIoErr {{ {ls_rec_ref} = {dexpr} }}")
                    elif op in ("DELETE", "START"):
                        k_go_use = f"fmt.Sprint({kexpr})" if not kexpr.startswith("fmt.") else (f"strings.TrimRight(cobolSubstr({ls_key_ref}, 1, {klen}), \" \")" if has_ls_req else kexpr)
                        lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                    else:
                        k_go_use = kexpr if kexpr.startswith("fmt.") else f"fmt.Sprint({kexpr})"
                        lines_io.append(f'{pad}cobolIsamOp("{op}", "{tbl}", {k_go_use}, &{dexpr}, &{stexpr}, &cobolIoErr)')
                    return "\n".join(lines_io)

        # 2) Engine Generico FILE-CONTROL/FD (CardDemo e qualquer COBOL padrao)
        def _lay(cob_n):
            ws, sg = self._layout_map.get(cob_n, ([], []))
            if not ws and cob_n in sym_map:
                # Escalar (ex: PIC X(80))
                info = sym_map[cob_n]
                w0 = len(str(info[6])) if info[6] > 0 else 80
                return f"[]int{{{w0}}}", "[]bool{false}"
            return "[]int{" + ", ".join(str(x) for x in ws) + "}", "[]bool{" + ", ".join("true" if b else "false" for b in sg) + "}"

        if op == "OPEN":
            m_open = re.match(r"OPEN\s+(INPUT|OUTPUT|I-O|EXTEND)\s+(.+)$", up)
            if m_open:
                mode_o = m_open.group(1)
                out_o = []
                for fn in m_open.group(2).split():
                    if fn in self._file_ctrl:
                        fi = self._file_ctrl[fn]
                        st_ref = sym_map[fi["status"]][0] if fi["status"] in sym_map else ""
                        st_arg = f"&{st_ref}" if st_ref else "nil"
                        out_o.append(
                            f'{pad}cobolGenOpen("{fn}", "{fi["dd"]}", "{mode_o}", {"true" if fi["indexed"] else "false"}, '
                            f'{"true" if fi["random"] else "false"}, {fi["pk_off"]}, {fi["pk_len"]}, {fi["ak_off"]}, {fi["ak_len"]}, {st_arg})'
                        )
                        if fi["fd_recs"]:
                            _, _, _u_go, _has_b = self._pack_args_for(fi["fd_recs"][0])
                            if _has_b:
                                out_o.append(f'{pad}cobolGenSetUsages("{fn}", {_u_go})')
                if out_o: return "\n".join(out_o)
        elif op == "CLOSE":
            out_c = []
            for fn in up[5:].split():
                if fn in self._file_ctrl:
                    fi = self._file_ctrl[fn]
                    st_ref = sym_map[fi["status"]][0] if fi["status"] in sym_map else ""
                    st_arg = f"&{st_ref}" if st_ref else "nil"
                    out_c.append(f'{pad}cobolGenClose("{fn}", {st_arg})')
            if out_c: return "\n".join(out_c)
        elif op in ("READ", "READ_NEXT"):
            m_rd = re.match(r"READ\s+([A-Za-z0-9_-]+)(?:\s+NEXT)?(?:\s+RECORD)?(?:\s+INTO\s+([A-Za-z0-9_-]+))?(?:.*?\bKEY\s+(?:IS\s+)?([A-Za-z0-9_-]+))?", up)
            if m_rd and m_rd.group(1) in self._file_ctrl:
                fn = m_rd.group(1)
                fi = self._file_ctrl[fn]
                dst_cob = m_rd.group(2) or (fi["fd_recs"][0] if fi["fd_recs"] else "")
                if dst_cob in sym_map:
                    dst_ref = sym_map[dst_cob][0]
                    w_go, s_go = _lay(dst_cob)
                    key_cob = m_rd.group(3) or fi["pk"]
                    use_alt = bool(m_rd.group(3) and fi["ak"] and m_rd.group(3) == fi["ak"])
                    if key_cob and key_cob in sym_map:
                        k_ref = sym_map[key_cob][0]
                        k_info = sym_map[key_cob]
                        if k_info[1] == "struct":
                            kw_go, ks_go = _lay(key_cob)
                        else:
                            kl = fi["ak_len"] if use_alt else fi["pk_len"]
                            kw_go, ks_go = f"[]int{{{kl or 16}}}", "[]bool{false}"
                        k_arg, kw_a, ks_a = f"&{k_ref}", kw_go, ks_go
                    else:
                        k_arg, kw_a, ks_a = "nil", "nil", "nil"
                    st_ref = sym_map[fi["status"]][0] if fi["status"] in sym_map else ""
                    st_arg = f"&{st_ref}" if st_ref else "nil"
                    rd_lines = [f'{pad}cobolGenRead("{fn}", &{dst_ref}, {w_go}, {s_go}, {k_arg}, {kw_a}, {ks_a}, {"true" if use_alt else "false"}, {st_arg}, &cobolIoErr)']
                    self._emit_redef_hooks(dst_ref, rd_lines, pad)
                    return "\n".join(rd_lines)
        elif op in ("WRITE", "REWRITE"):
            m_wr = re.match(r"(?:WRITE|REWRITE)\s+([A-Za-z0-9_-]+)(?:\s+FROM\s+([A-Za-z0-9_-]+))?", up)
            if m_wr and m_wr.group(1) in self._rec_to_file:
                rec_cob = m_wr.group(1)
                fn = self._rec_to_file[rec_cob]
                fi = self._file_ctrl[fn]
                src_cob = m_wr.group(2) or rec_cob
                if src_cob in sym_map:
                    src_ref = sym_map[src_cob][0]
                    w_go, s_go = _lay(src_cob)
                    st_ref = sym_map[fi["status"]][0] if fi["status"] in sym_map else ""
                    st_arg = f"&{st_ref}" if st_ref else "nil"
                    is_rw = "true" if op == "REWRITE" else "false"
                    return f'{pad}cobolGenWrite("{fn}", &{src_ref}, {w_go}, {s_go}, {is_rw}, {st_arg}, &cobolIoErr)'

        return f"{pad}// FILEIO: {ln}"


    def _emit_proc_go(self, lines: list[str], sym_map: dict, mod_name: str = "") -> str:
        out = []
        paras, cur_para, cur_lines = [], "entry", []
        for ln in lines:
            m_sec = re.match(r"^([A-Za-z0-9_-]+)(?:\s+SECTION)?\.$", ln, re.I)
            up_base = m_sec.group(1).upper() if m_sec else ""
            if m_sec and up_base not in SCOPE_TERMINATORS:
                paras.append((cur_para, cur_lines))
                cur_para = to_go_ident(m_sec.group(1), export=False)
                cur_lines = []
            else:
                cur_lines.append(ln)
        paras.append((cur_para, cur_lines))

        para_names = []
        for p, _ in paras:
            if p != "entry" and p not in para_names:
                para_names.append(p)
        para_idx = {p: i for i, p in enumerate(para_names)}
        if para_names:
            out.append("    var " + ", ".join(f"para_{p}" for p in para_names) + " func()")
            for p in para_names:
                out.append(f"    _ = para_{p}")
            out.append(f"    cobolParas := make([]func() int, {len(para_names)})")
            out.append("    var cobolRunRange func(startPC, stopAfterPC int)")
            out.append("    cobolRunRange = func(startPC, stopAfterPC int) {")
            out.append("        for pc := startPC; pc >= 0 && pc < len(cobolParas) && !goback; {")
            out.append("            next := cobolParas[pc]()")
            out.append("            if goback { return }")
            out.append("            if next >= 0 { pc = next; continue }")
            out.append("            if pc == stopAfterPC { return }")
            out.append("            pc++")
            out.append("        }")
            out.append("    }")
            out.append("    _ = cobolRunRange")

        alter_map: dict[str, int] = {}
        for _, _pl in paras:
            for _rln in _pl:
                _ma = re.match(r"^ALTER\s+([A-Za-z0-9_-]+)\s+TO\s+PROCEED\s+TO\s+([A-Za-z0-9_-]+)", _rln.rstrip(".").strip(), re.I)
                if _ma:
                    _ap = to_go_ident(_ma.group(1), export=False)
                    if _ap in para_idx and _ap not in alter_map:
                        alter_map[_ap] = para_idx[_ap]
        for _ap, _def_idx in alter_map.items():
            out.append(f"    alterTarget_{_ap} := {_def_idx}; _ = alterTarget_{_ap}")
        ordered_paras = [p for p in paras if p[0] != "entry"] + [p for p in paras if p[0] == "entry" and p[1]]
        for pname, plines in ordered_paras:
            base_indent = 2 if pname != "entry" else 1
            indent = base_indent
            block_stack: list[str] = []
            eval_modes: list[tuple[bool, str]] = []
            ret_val = " -1" if pname != "entry" else ""

            if pname != "entry":
                out.append(f"    cobolParas[{para_idx[pname]}] = func() int {{")

            for raw_ln in plines:
                ln = raw_ln.rstrip(".")
                up = ln.upper().strip()
                pad = "    " * indent

                if up in ("ON SIZE ERROR",):
                    out.append(f"{pad}if cobolSizeErr {{")
                    block_stack.append("ERRBLK"); indent += 1; continue
                if up in ("AT END", "INVALID KEY"):
                    out.append(f"{pad}if cobolIoErr {{")
                    block_stack.append("ERRBLK"); indent += 1; continue
                if up in ("NOT ON SIZE ERROR", "NOT AT END", "NOT INVALID KEY"):
                    if block_stack and block_stack[-1] == "ERRBLK":
                        indent -= 1; out.append(f"{'    ' * indent}}} else {{"); indent += 1
                    continue
                if up in ("END-ADD", "END-SUBTRACT", "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE",
                          "END-READ", "END-WRITE", "END-REWRITE", "END-DELETE", "END-START",
                          "END-STRING", "END-CALL"):
                    while block_stack and block_stack[-1] == "ERRBLK":
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                    continue

                if up in ("GOBACK", "EXIT PROGRAM") or re.match(r"^STOP\s+RUN$", up):
                    out.append(f"{pad}goback = true; return{ret_val}")
                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    out.append(f"{pad}// {up}")
                elif up in ("EXIT PARAGRAPH", "EXIT SECTION"):
                    out.append(f"{pad}return{ret_val}")
                elif up == "EXIT PERFORM":
                    out.append(f"{pad}break")
                elif up.startswith("ALTER "):
                    m_alt = re.match(r"^ALTER\s+([A-Za-z0-9_-]+)\s+TO\s+PROCEED\s+TO\s+([A-Za-z0-9_-]+)", ln.strip(), re.I)
                    if m_alt:
                        _ap = to_go_ident(m_alt.group(1), export=False)
                        _tp = to_go_ident(m_alt.group(2), export=False)
                        if _ap in alter_map and _tp in para_idx:
                            out.append(f"{pad}alterTarget_{_ap} = {para_idx[_tp]}")
                elif re.match(r"^GO\s+TO\s+", up):
                    tgt_p = to_go_ident(re.sub(r"^GO\s+TO\s+", "", ln.strip(), flags=re.I).split()[0], export=False)
                    if tgt_p in alter_map:
                        if pname != "entry":
                            out.append(f"{pad}return alterTarget_{tgt_p}")
                        else:
                            out.append(f"{pad}cobolRunRange(alterTarget_{tgt_p}, -1); return")
                    elif tgt_p in para_idx:
                        if pname != "entry":
                            out.append(f"{pad}return {para_idx[tgt_p]}")
                        else:
                            out.append(f"{pad}cobolRunRange({para_idx[tgt_p]}, -1); return")
                elif up.startswith("INITIALIZE "):
                    tgt = ln[11:].strip().upper()
                    if tgt in sym_map:
                        v, gtype, _, sname, _, _, _ = sym_map[tgt]
                        if sname:
                            out.append(f"{pad}{v} = {sname}{{}}" if v.startswith("ws.") else f"{pad}*{v} = {sname}{{}}")
                        else:
                            out.append(f"{pad}{v} = " + ('""' if gtype == "string" else "0"))
                elif up.startswith("DISPLAY "):
                    out.append(self._emit_display(ln[8:].strip(), sym_map, pad))
                elif up.startswith("SET "):
                    m_addr = re.match(r"SET\s+ADDRESS\s+OF\s+([A-Za-z0-9_-]+)\s+TO\s+(.+)$", ln, re.I)
                    m = re.match(r"SET\s+(.+?)\s+TO\s+(.+)$", ln, re.I) if not m_addr else None
                    if m_addr:
                        self._warnings.append(f"SET ADDRESS OF (MVS pointer): {m_addr.group(1)}")
                        out.append(f"{pad}// MVS POINTER (sem suporte direto em Go): {ln}")
                    elif m:
                        targets_raw = [t.strip() for t in re.split(r"[\s,]+", m.group(1).strip()) if t.strip()]
                        rhs_raw = m.group(2).strip()
                        rhs_up = rhs_raw.upper()
                        for t_name in targets_raw:
                            t_up = t_name.upper()
                            if t_up in sym_map:
                                tgt, gtype, _, _, _, set_tgt, set_val = sym_map[t_up]
                                if gtype == "cond88":
                                    if rhs_up == "TRUE" and set_tgt and set_val != "" and set_val is not None:
                                        out.append(f"{pad}{set_tgt} = {set_val}")
                                    else:
                                        self._warnings.append(f"SET {t_name} TO {rhs_raw}")
                                        out.append(f"{pad}// UNHANDLED SET: {ln}")
                                elif gtype == "struct":
                                    self._warnings.append(f"SET em struct nao suportado: {t_name}")
                                    out.append(f"{pad}// UNHANDLED SET: {ln}")
                                else:
                                    out.append(f"{pad}{tgt} = {self._val_expr(rhs_raw, sym_map, gtype)}")
                            else:
                                self._warnings.append(f"SET alvo desconhecido: {t_name}")
                                out.append(f"{pad}// UNHANDLED SET: {ln}")
                    else:
                        self._warnings.append(f"SET: {ln}")
                        out.append(f"{pad}// UNHANDLED: {ln}")
                elif up.startswith("MOVE "):
                    m = re.match(r"MOVE\s+(?:CORRESPONDING\s+)?(.+?)\s+TO\s+(.+)$", self._normalize_qualified(ln), re.I)
                    if m:
                        src_raw = m.group(1).strip()
                        src_info = sym_map.get(src_raw.upper())
                        if src_info is None:
                            _sref, _stype = self._resolve_ref(src_raw, sym_map)
                            if _sref:
                                _sbase = re.sub(r"\([^)]*\)$", "", src_raw).upper()
                                _binfo = sym_map.get(_sbase, ("", _stype, 0, "", False, "", 0))
                                src_info = (_sref, _stype or _binfo[1], _binfo[2], _binfo[3], False, _binfo[5], _binfo[6])
                        for t in [re.sub(r"\s+\(", "(", x.strip()) for x in re.findall(r"[A-Za-z0-9_-]+(?:\s*\([^)]*\))?", m.group(2))]:
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype == "struct" and "CURRENT-DATE" in src_raw.upper():
                                pref_dot = ref + "."
                                widths_list = [str(w) for k, w in self._digits_map.items() if k.startswith(pref_dot)]
                                w_args = (", " + ", ".join(widths_list)) if widths_list else ""
                                out.append(f"{pad}cobolFillCurrentDate(&{ref}{w_args})")
                                self._emit_redef_hooks(ref, out, pad)
                            elif ref and ref.startswith("cobolSubstr(") and ref.endswith(")"):
                                inner_ss = ref[len("cobolSubstr("):-1]
                                p_ss = [x.strip() for x in inner_ss.split(",", 2)]
                                if len(p_ss) == 3:
                                    if src_info and src_info[1] == "struct":
                                        val_go = self._group_pack_expr(src_raw, src_info[0])
                                    else:
                                        val_go = self._val_expr(src_raw, sym_map, "string")
                                        if not val_go.startswith('"') and not val_go.startswith("cobolPackFixed"):
                                            val_go = f"fmt.Sprint({val_go})"
                                    out.append(f"{pad}cobolSetSubstr(&{p_ss[0]}, {p_ss[1]}, {p_ss[2]}, {val_go})")
                                    self._emit_redef_hooks(p_ss[0], out, pad)
                            elif ref and gtype == "struct" and src_info and src_info[1] == "struct":
                                _sbase_k = re.sub(r"\([^)]*\)$", "", src_raw).strip().upper()
                                _tbase_k = re.sub(r"\([^)]*\)$", "", t).strip().upper()
                                _sl = self._layout_map.get(_sbase_k)
                                _tl = self._layout_map.get(_tbase_k)
                                if _sl and _tl and _sl[0] and _tl[0] and _sl[0] != _tl[0]:
                                    _sw = "[]int{" + ", ".join(str(x) for x in _sl[0]) + "}"
                                    _ss = "[]bool{" + ", ".join("true" if b else "false" for b in _sl[1]) + "}"
                                    _tw = "[]int{" + ", ".join(str(x) for x in _tl[0]) + "}"
                                    _ts = "[]bool{" + ", ".join("true" if b else "false" for b in _tl[1]) + "}"
                                    out.append(f"{pad}cobolUnpackFixed(cobolPackFixed(&{src_info[0]}, {_sw}, {_ss}), &{ref}, {_tw}, {_ts})")
                                else:
                                    out.append(f"{pad}cobolCopyStruct(&{src_info[0]}, &{ref})")
                                self._emit_redef_hooks(ref, out, pad)
                            elif ref and gtype == "struct" and (not src_info or src_info[1] != "struct"):
                                _t_w, _t_s, _t_u, _t_b = self._pack_args_for(t)
                                if _t_w:
                                    if re.match(r"^[+-]?\d+$", src_raw.strip()):
                                        _tw_len = sum((self._layout_map.get(re.sub(r"\([^)]*\)$", "", t).upper()) or self._layout_map.get(re.sub(r"\([^)]*\)$", "", t).upper().split("__OF__", 1)[-1], ([], [])))[0])
                                        val_s = f'fmt.Sprintf("%0{_tw_len}d", {src_raw.strip()})' if _tw_len > 0 else f'"{src_raw.strip()}"'
                                    else:
                                        val_s = self._val_expr(src_raw, sym_map, "string")
                                        if not val_s.startswith('"') and not val_s.startswith("cobol"):
                                            val_s = f"fmt.Sprint({val_s})"
                                    if _t_b:
                                        out.append(f"{pad}cobolUnpackFixedEx({val_s}, &{ref}, {_t_w}, {_t_s}, {_t_u})")
                                    else:
                                        out.append(f"{pad}cobolUnpackFixed({val_s}, &{ref}, {_t_w}, {_t_s})")
                                    self._emit_redef_hooks(ref, out, pad)
                            elif ref and gtype != "struct":
                                tgt_base = re.sub(r"\([^)]*\)$", "", t).upper()
                                tgt_info = sym_map.get(tgt_base, ("", "", 0, "", False, "", 0))
                                scale_t = tgt_info[2]
                                if gtype == "int64" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", src_raw):
                                    val_go = self._scaled_int_literal(src_raw, scale_t)
                                elif gtype == "int64" and src_raw[:1] in (chr(34), chr(39)) and src_raw[-1:] == src_raw[:1] and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", src_raw[1:-1]):
                                    num_in = src_raw[1:-1]
                                    val_go = self._scaled_int_literal(num_in, scale_t)
                                elif gtype == "string" and re.match(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$", src_raw):
                                    val_go = f'"{src_raw}"' 
                                elif gtype == "int64" and src_info and src_info[1] == "int64" and src_info[2] != scale_t:
                                    val_go = f"cRescale({src_info[0]}, {src_info[2]}, {scale_t})"
                                elif ref in self._edited_pics_map and src_info and src_info[1] == "int64":
                                    val_go = f'cobolFormatEdited({src_info[0]}, {src_info[2]}, "{self._edited_pics_map[ref]}")'
                                elif gtype == "string" and src_info and src_info[1] == "struct":
                                    val_go = self._group_pack_expr(src_raw, src_info[0])
                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)
                                out.append(f"{pad}{ref} = {val_go}")
                                for _al in self._scalar_alias_sync.get(ref, []):
                                    out.append(f"{pad}{_al} = {ref}")
                                if ref in self._scalar_redef_sync:
                                    parts_s = [f"{cp} = ({ref} / {dv}) % {md}" if dv > 1 else f"{cp} = {ref} % {md}" for cp, dv, md, _ in self._scalar_redef_sync[ref]]
                                    out.append(f"{pad}" + "; ".join(parts_s))
                                if val_go in self._scalar_redef_sync:
                                    sum_s = " + ".join(f"{cp} * {dv}" if dv > 1 else cp for cp, dv, _, _ in self._scalar_redef_sync[val_go])
                                    out.insert(-1, f"{pad}{val_go} = {sum_s}")
                                self._emit_redef_hooks(ref, out, pad)
                elif up.startswith("ADD "):
                    m_giv = re.match(r"ADD\s+(.+?)\s+TO\s+(.+?)\s+GIVING\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    m_to = re.match(r"ADD\s+(.+?)\s+TO\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    if m_giv:
                        tgt_tok = m_giv.group(3).split()[0]
                        c, _ = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({m_giv.group(1)}) + ({m_giv.group(2)})", sym_map)
                        if c and rat_e:
                            out.append(f"{pad}cAssignInt(&{c}, cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr), {t_info[6]}, &cobolSizeErr)")
                        elif c:
                            out.append(f"{pad}{c} = ({self._arith_expr(m_giv.group(1), sym_map)}) + ({self._arith_expr(m_giv.group(2), sym_map)})")
                    elif m_to:
                        tgt_tok = m_to.group(2).split()[0]
                        b, _ = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({tgt_tok}) + ({m_to.group(1)})", sym_map)
                        if b and rat_e:
                            out.append(f"{pad}{b} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr)")
                        elif b:
                            out.append(f"{pad}{b} += ({self._arith_expr(m_to.group(1), sym_map)})")
                elif up.startswith("SUBTRACT "):
                    m_giv = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+(.+?)\s+GIVING\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    m_fr = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    if m_giv:
                        tgt_tok = m_giv.group(3).split()[0]
                        c, _ = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({m_giv.group(2)}) - ({m_giv.group(1)})", sym_map)
                        if c and rat_e:
                            out.append(f"{pad}{c} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr)")
                        elif c:
                            out.append(f"{pad}{c} = ({self._arith_expr(m_giv.group(2), sym_map)}) - ({self._arith_expr(m_giv.group(1), sym_map)})")
                    elif m_fr:
                        tgt_tok = m_fr.group(2).split()[0]
                        b, _ = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({tgt_tok}) - ({m_fr.group(1)})", sym_map)
                        if b and rat_e:
                            out.append(f"{pad}{b} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr)")
                        elif b:
                            out.append(f"{pad}{b} -= ({self._arith_expr(m_fr.group(1), sym_map)})")
                elif up.startswith("MULTIPLY "):
                    m_giv = re.match(r"MULTIPLY\s+(.+?)\s+BY\s+(.+?)\s+GIVING\s+(.+)$", ln, re.I)
                    m_by = re.match(r"MULTIPLY\s+(.+?)\s+BY\s+(.+)$", ln, re.I)
                    if m_giv:
                        src1, src2, tgts_raw = m_giv.group(1).strip(), m_giv.group(2).strip(), m_giv.group(3).strip()
                        rat_e = self._rat_expr(f"({src1}) * ({src2})", sym_map)
                        toks_t = re.findall(r"[A-Za-z0-9_-]+(?:\s*\([^)]*\))?", tgts_raw)
                        pairs = []
                        for tk in toks_t:
                            if tk.upper() == "ROUNDED" and pairs:
                                pairs[-1] = (pairs[-1][0], True)
                            else:
                                pairs.append((tk, False))
                        if rat_e and pairs:
                            out.append(f"{pad}cobolSizeErr = false")
                            for tgt_tok, is_rnd in pairs:
                                c, _ = self._resolve_ref(tgt_tok, sym_map)
                                t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                                if c:
                                    r_s = "true" if is_rnd else "false"
                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")
                                for _al in self._scalar_alias_sync.get(c, []):
                                    out.append(f"{pad}{_al} = {c}")
                    elif m_by:
                        src1, tgts_raw = m_by.group(1).strip(), m_by.group(2).strip()
                        toks_t = re.findall(r"[A-Za-z0-9_-]+(?:\s*\([^)]*\))?", tgts_raw)
                        pairs = []
                        for tk in toks_t:
                            if tk.upper() == "ROUNDED" and pairs:
                                pairs[-1] = (pairs[-1][0], True)
                            else:
                                pairs.append((tk, False))
                        if pairs:
                            out.append(f"{pad}cobolSizeErr = false")
                            for tgt_tok, is_rnd in pairs:
                                c, _ = self._resolve_ref(tgt_tok, sym_map)
                                t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                                rat_e = self._rat_expr(f"({src1}) * ({tgt_tok})", sym_map)
                                if c and rat_e:
                                    r_s = "true" if is_rnd else "false"
                                    out.append(f"{pad}cAssignRat(&{c}, {rat_e}, {t_info[2]}, {r_s}, {t_info[6]}, &cobolSizeErr)")
                                for _al in self._scalar_alias_sync.get(c, []):
                                    out.append(f"{pad}{_al} = {c}")
                elif up.startswith("DIVIDE "):
                    m_by = re.match(r"DIVIDE\s+(.+?)\s+BY\s+(.+?)\s+GIVING\s+([A-Za-z0-9_-]+)(?:\s+REMAINDER\s+([A-Za-z0-9_-]+))?", ln, re.I)
                    m_in = re.match(r"DIVIDE\s+(.+?)\s+INTO\s+(.+?)(?:\s+GIVING\s+([A-Za-z0-9_-]+))?(?:\s+REMAINDER\s+([A-Za-z0-9_-]+))?$", ln, re.I)
                    if m_by:
                        a, b = self._arith_expr(m_by.group(1), sym_map), self._arith_expr(m_by.group(2), sym_map)
                        c, _ = self._resolve_ref(m_by.group(3), sym_map)
                        t_info = sym_map.get(m_by.group(3).upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({m_by.group(1)}) / ({m_by.group(2)})", sym_map)
                        if c and rat_e:
                            out.append(f"{pad}if ({b}) != 0 {{ {c} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr) }} else {{ cobolSizeErr = true }}")
                        elif c:
                            out.append(f"{pad}if ({b}) != 0 {{ {c} = ({a}) / ({b}) }}")
                        if m_by.group(4):
                            r, _ = self._resolve_ref(m_by.group(4), sym_map)
                            if r: out.append(f"{pad}if ({b}) != 0 {{ {r} = ({a}) % ({b}) }}")
                    elif m_in:
                        a, b = self._arith_expr(m_in.group(1), sym_map), self._arith_expr(m_in.group(2), sym_map)
                        c_tok = m_in.group(3) or m_in.group(2).strip()
                        c, _ = self._resolve_ref(c_tok, sym_map)
                        t_info = sym_map.get(c_tok.upper(), ("", "", 0, "", False, "", 0))
                        rat_e = self._rat_expr(f"({m_in.group(2)}) / ({m_in.group(1)})", sym_map)
                        if c and rat_e:
                            out.append(f"{pad}if ({a}) != 0 {{ {c} = cToInt({rat_e}, {t_info[2]}, false, {t_info[6]}, &cobolSizeErr) }} else {{ cobolSizeErr = true }}")
                        elif c:
                            out.append(f"{pad}if ({a}) != 0 {{ {c} = ({b}) / ({a}) }}")
                elif up.startswith("COMPUTE "):
                    m = re.match(r"COMPUTE\s+([A-Za-z0-9_() :-]+?)(\s+ROUNDED)?\s*=\s*(.+)$", ln, re.I)
                    if m:
                        tgt_tok = self._normalize_qualified(m.group(1).strip())
                        is_round = bool(m.group(2))
                        tgt, gtype = self._resolve_ref(tgt_tok, sym_map)
                        t_info = sym_map.get(tgt_tok.upper(), ("", "", 0, "", False, "", 0))
                        rhs = re.split(r"\bON\s+SIZE\s+ERROR\b", m.group(3), flags=re.I)[0]
                        if tgt and gtype == "int64":
                            rat_e = self._rat_expr(rhs, sym_map)
                            if rat_e:
                                r_str = "true" if is_round else "false"
                                out.append(f"{pad}{tgt} = cToInt({rat_e}, {t_info[2]}, {r_str}, {t_info[6]}, &cobolSizeErr)")
                            else:
                                out.append(f"{pad}{tgt} = int64({self._arith_expr(rhs, sym_map)})")
                elif up.startswith("IF "):
                    cond = self._cond_to_go(ln[3:], sym_map)
                    out.append(f"{pad}if {cond} {{")
                    block_stack.append("IF"); indent += 1
                elif up == "ELSE":
                    if block_stack and block_stack[-1] == "IF":
                        indent -= 1; out.append(f"{'    ' * indent}}} else {{"); indent += 1
                elif up == "END-IF":
                    while block_stack and block_stack[-1] == "ERRBLK":
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                    if block_stack and block_stack[-1] == "IF":
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                elif up.startswith("EVALUATE "):
                    expr = ln[9:].strip()
                    if expr.upper() == "TRUE":
                        out.append(f"{pad}switch {{"); eval_modes.append((True, ""))
                    else:
                        ref_sw, sw_type = self._resolve_ref(expr, sym_map)
                        sw_go = ref_sw if ref_sw else self._val_expr(expr, sym_map)
                        if sw_type == "struct":
                            sw_go = f"cobolGroupStr({sw_go})"
                            sw_type = "string"
                        out.append(f"{pad}switch {sw_go} {{"); eval_modes.append((False, sw_type))
                    block_stack.append("EVAL"); indent += 1
                elif up.startswith("WHEN "):
                    while block_stack and block_stack[-1] in ("IF", "ERRBLK"):
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                    w = ln[5:].strip()
                    if w.upper() == "OTHER":
                        out.append(f"{'    ' * (indent - 1)}default:")
                    else:
                        is_true, sw_type = eval_modes[-1] if eval_modes else (True, "")
                        if is_true:
                            out.append(f"{'    ' * (indent - 1)}case {self._cond_to_go(w, sym_map)}:")
                        else:
                            vals = []
                            for v in re.split(r"\bOR\b", w, flags=re.I):
                                v = v.strip()
                                m_thru = re.match(r"^(\d+)\s+THRU\s+(\d+)$", v, re.I)
                                if m_thru and int(m_thru.group(2)) - int(m_thru.group(1)) <= 31:
                                    vals.extend(str(n) for n in range(int(m_thru.group(1)), int(m_thru.group(2)) + 1))
                                elif v:
                                    vals.append(self._val_expr(v, sym_map, sw_type))
                            out.append(f"{'    ' * (indent - 1)}case {', '.join(vals)}:")
                elif up == "END-EVALUATE":
                    while block_stack and block_stack[-1] in ("IF", "ERRBLK"):
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                    if block_stack and block_stack[-1] == "EVAL":
                        block_stack.pop()
                        if eval_modes: eval_modes.pop()
                        indent -= 1; out.append(f"{'    ' * indent}}}")
                elif up.startswith("PERFORM "):
                    rest_p = ln[8:].strip()
                    m_var = re.match(r"(?:([A-Za-z0-9_-]+)(?:\s+(?:THRU|THROUGH)\s+([A-Za-z0-9_-]+))?\s+)?(?:WITH\s+TEST\s+(?:BEFORE|AFTER)\s+)?VARYING\s+([A-Za-z0-9_-]+)\s+FROM\s+(\S+)\s+BY\s+(\S+)\s+UNTIL\s+(.+)$", rest_p, re.I)
                    m_unt = re.match(r"(?:([A-Za-z0-9_-]+)(?:\s+(?:THRU|THROUGH)\s+([A-Za-z0-9_-]+))?\s+)?(?:WITH\s+TEST\s+(?:BEFORE|AFTER)\s+)?UNTIL\s+(.+)$", rest_p, re.I)
                    m_tms = re.match(r"(?:([A-Za-z0-9_-]+)(?:\s+(?:THRU|THROUGH)\s+([A-Za-z0-9_-]+))?\s+)?(\S+)\s+TIMES$", rest_p, re.I)
                    m_thru = re.match(r"^([A-Za-z0-9_-]+)\s+(?:THRU|THROUGH)\s+([A-Za-z0-9_-]+)$", rest_p, re.I)
                    def _emit_perf_target(p1, p2):
                        t1 = to_go_ident(p1, export=False)
                        if p2:
                            t2 = to_go_ident(p2, export=False)
                            if t1 in para_idx and t2 in para_idx:
                                out.append(f"{pad}    cobolRunRange({para_idx[t1]}, {para_idx[t2]})")
                                out.append(f"{pad}    if goback {{ return{ret_val} }}")
                            else:
                                self._warnings.append(f"PERFORM THRU alvo ausente: {p1} THRU {p2}")
                                out.append(f"{pad}    // UNHANDLED PERFORM: {ln}")
                        elif t1 in para_names:
                            out.append(f"{pad}    para_{t1}()")
                            out.append(f"{pad}    if goback {{ return{ret_val} }}")
                        else:
                            self._warnings.append(f"PERFORM alvo ausente: {p1}")
                            out.append(f"{pad}    // UNHANDLED PERFORM: {ln}")
                    if m_var:
                        p_target, p_thru, var_n, frm, by, unt = m_var.groups()
                        vref, _ = self._resolve_ref(var_n, sym_map)
                        cond_u = self._cond_to_go(unt, sym_map)
                        if vref:
                            out.append(f"{pad}for {vref} = {self._val_expr(frm, sym_map, 'int64')}; !({cond_u}); {vref} += {self._val_expr(by, sym_map, 'int64')} {{")
                            if p_target:
                                _emit_perf_target(p_target, p_thru)
                                out.append(f"{pad}}}")
                            else:
                                block_stack.append("PERF"); indent += 1
                    elif m_unt:
                        p_target, p_thru, unt = m_unt.groups()
                        out.append(f"{pad}for !({self._cond_to_go(unt, sym_map)}) {{")
                        if p_target:
                            _emit_perf_target(p_target, p_thru)
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF"); indent += 1
                    elif m_tms:
                        p_target, p_thru, cnt = m_tms.groups()
                        out.append(f"{pad}for _i := int64(0); _i < {self._val_expr(cnt, sym_map, 'int64')}; _i++ {{")
                        if p_target:
                            _emit_perf_target(p_target, p_thru)
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF"); indent += 1
                    elif m_thru:
                        t1 = to_go_ident(m_thru.group(1), export=False)
                        t2 = to_go_ident(m_thru.group(2), export=False)
                        if t1 in para_idx and t2 in para_idx:
                            out.append(f"{pad}cobolRunRange({para_idx[t1]}, {para_idx[t2]})")
                            out.append(f"{pad}if goback {{ return{ret_val} }}")
                        else:
                            self._warnings.append(f"PERFORM THRU alvo ausente: {m_thru.group(1)} THRU {m_thru.group(2)}")
                            out.append(f"{pad}// UNHANDLED PERFORM: {ln}")
                    else:
                        target = rest_p.split()[0].upper()
                        t_go = to_go_ident(target, export=False)
                        if t_go in para_names:
                            out.append(f"{pad}para_{t_go}()")
                            out.append(f"{pad}if goback {{ return{ret_val} }}")
                        else:
                            self._warnings.append(f"PERFORM alvo ausente: {target}")
                            out.append(f"{pad}// UNHANDLED PERFORM: {ln}")
                elif up == "END-PERFORM":
                    while block_stack and block_stack[-1] in ("IF", "ERRBLK"):
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                    if block_stack and block_stack[-1] == "PERF":
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
                elif up.startswith("CALL "):
                    m_c = re.match(r"CALL\s+[\"']([A-Za-z0-9_-]+)[\"'](?:\s+USING\s+(.+))?", ln, re.I)
                    if m_c:
                        sub = m_c.group(1)
                        args = []
                        for a_raw in (m_c.group(2) or "").split():
                            a = a_raw.strip(" ,;")
                            if not a or a.upper() in ("BY", "REFERENCE", "CONTENT", "VALUE"): continue
                            ref, gtype = self._resolve_ref(a, sym_map)
                            if ref:
                                args.append(ref[2:-1] if ref.startswith("(*") else f"&{ref}")
                            else:
                                args.append("nil")
                        out.append(f'{pad}cobolCall("{sub}"' + (", " + ", ".join(args) if args else "") + ")")
                elif up.startswith(("OPEN ", "CLOSE ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ")):
                    out.append(self._emit_file_io(ln, sym_map, pad))
                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\s+(.+?)\s+INTO\s+([A-Za-z0-9_-]+)", self._normalize_qualified(ln), re.I)
                    if m_st:
                        raw_srcs = re.split(r'\bDELIMITED\s+BY\s+(?:SIZE|SPACES?|"[^"]*"|\'[^\']*\'|\S+)', m_st.group(1), flags=re.I)
                        src_exprs = []
                        for chunk in raw_srcs:
                            for tok in re.findall(r'"[^"]*"|\'[^\']*\'|[A-Za-z0-9_-]+', chunk):
                                if tok.upper() in ("DELIMITED", "BY", "SIZE", "WITH", "POINTER"):
                                    continue
                                if tok.startswith(('"', "'")):
                                    src_exprs.append('"' + tok[1:-1].replace('\\', '\\\\').replace('"', '\\"') + '"')
                                else:
                                    r_s, t_s = self._resolve_ref(tok, sym_map)
                                    if r_s:
                                        if t_s == "int64":
                                            dig = self._digits_map.get(r_s, 0)
                                            src_exprs.append(f'fmt.Sprintf("%0{dig}d", {r_s})' if dig > 0 else f'fmt.Sprint({r_s})')
                                        else:
                                            src_exprs.append(r_s)
                        tgt, tgt_type = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt and src_exprs:
                            joined = " + ".join(src_exprs)
                            if tgt_type == "int64":
                                out.append(f'{pad}{tgt} = cobolNumval({joined})')
                            else:
                                out.append(f'{pad}{tgt} = {joined}')
                elif up.startswith("ACCEPT "):
                    m_ac = re.match(r"ACCEPT\s+([A-Za-z0-9_-]+)\s+FROM\s+(.+)$", ln, re.I)
                    if m_ac:
                        tgt, gt = self._resolve_ref(m_ac.group(1), sym_map)
                        src_f = m_ac.group(2).upper().strip()
                        if tgt:
                            if "YYYYMMDD" in src_f:
                                val = 'time.Now().Format("20060102")'
                            elif "DATE" in src_f:
                                val = 'time.Now().Format("060102")'
                            elif "TIME" in src_f:
                                val = 'time.Now().Format("15040500")'
                            elif "DAY" in src_f:
                                val = 'fmt.Sprintf("%02d%03d", time.Now().Year()%100, time.Now().YearDay())'
                            else:
                                val = 'os.Getenv("COBOL_SYSIN")'
                            if gt == "struct":
                                tgt_base = m_ac.group(1).strip().upper()
                                ws_l, sg_l = self._layout_map.get(tgt_base, ([], []))
                                w_go = "[]int{" + ", ".join(str(x) for x in ws_l) + "}"
                                s_go = "[]bool{" + ", ".join("true" if b else "false" for b in sg_l) + "}"
                                out.append(f"{pad}cobolUnpackFixed({val}, &{tgt}, {w_go}, {s_go})")
                            elif gt == "int64":
                                out.append(f"{pad}{tgt} = cobolNumval({val})")
                            else:
                                out.append(f"{pad}{tgt} = {val}")
                elif up.startswith("EXEC "):
                    if up.startswith("EXEC DLI "):
                        m_op = re.match(r"EXEC\s+DLI\s+([A-Z]+)\b", up)
                        dli_op = m_op.group(1) if m_op else ""
                        m_pcb = re.search(r"\bPCB\s*\(\s*([^)]+)\s*\)", ln, re.I)
                        m_seg = re.search(r"\bSEGMENT\s*\(\s*([^)]+)\s*\)", ln, re.I)
                        m_io = re.search(r"\b(?:INTO|FROM)\s*\(\s*([^)]+)\s*\)", ln, re.I)
                        m_wh = re.search(r"\bWHERE\s*\(\s*(.+?)\s*\)(?=\s*(?:INTO|FROM|SEGMENT|PCB|END-EXEC|$))", ln, re.I)
                        io_arg = "nil"
                        if m_io:
                            io_ref, _ = self._resolve_ref(m_io.group(1).strip(), sym_map)
                            if io_ref:
                                io_arg = io_ref[2:-1] if io_ref.startswith("(*") else f"&{io_ref}"
                        ssa_args = []
                        if m_seg:
                            seg_n = m_seg.group(1).strip().upper()
                            if m_wh:
                                ssa_args.append(f'"{seg_n}({m_wh.group(1).strip()})"')
                            else:
                                ssa_args.append(f'"{seg_n}"')
                        db_expr = '""'
                        if m_pcb:
                            p_ref, _ = self._resolve_ref(m_pcb.group(1).strip(), sym_map)
                            if p_ref:
                                db_expr = f"fmt.Sprint({p_ref})"
                        dib_arg = "&cobolDibstat" if "DIBSTAT" in sym_map else "nil"
                        extra_s = (", " + ", ".join(ssa_args)) if ssa_args else ""
                        out.append(f'{pad}cobolExecDli("{dli_op}", {db_expr}, {io_arg}, {dib_arg}{extra_s})')
                    else:
                        self._warnings.append(ln)
                        out.append(f"{pad}// UNHANDLED EXEC: {ln}")
                elif up in ("END-EXEC", "END-EXEC."):
                    pass
                elif up.startswith("ENTRY "):
                    out.append(f"{pad}// {ln}")
                else:
                    self._warnings.append(ln)
                    out.append(f"{pad}// UNHANDLED: {ln}")

                if raw_ln.endswith("."):
                    while block_stack and block_stack[-1] in ("ERRBLK", "IF"):
                        block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")

            while block_stack:
                block_stack.pop(); indent -= 1; out.append(f"{'    ' * indent}}}")
            if pname != "entry":
                out.append("        return -1")
                out.append("    }")
                idx_p = para_idx[pname]
                out.append(f"    para_{pname} = func() {{ cobolRunRange({idx_p}, {idx_p}) }}")
        has_entry = any(p[0] == "entry" and p[1] for p in paras)
        if not has_entry and para_names:
            out.append("    cobolRunRange(0, -1)")
        merged_out = []
        i_m = 0
        while i_m < len(out):
            m_c1 = re.match(r"^(\s*)case\s+(.+):$", out[i_m])
            if m_c1:
                ind_c, vals_c = m_c1.group(1), [m_c1.group(2)]
                while i_m + 1 < len(out):
                    m_c2 = re.match(r"^\s*case\s+(.+):$", out[i_m + 1])
                    if m_c2:
                        vals_c.append(m_c2.group(1))
                        i_m += 1
                    else:
                        break
                merged_out.append(f"{ind_c}case {', '.join(vals_c)}:")
            else:
                merged_out.append(out[i_m])
            i_m += 1
        return "\n".join(merged_out)
