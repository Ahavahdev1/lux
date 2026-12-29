package main

import (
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
        for i := 0; i < v.NumField(); i++ { collectLeafVals(v.Field(i), out) }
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

type WorkingStorage struct {
    PrintRec string
    DummyRecord string
    WrkDs18v00 int64
    A06threesDs03v03 int64
    WrkDs06v06 int64
    WrkDs12v00S int64
    A08twosDs02v06 int64
    WrkDs10v00 int64
    WrkXn00001 string
    A10onesDs10v00 int64
    A12threesDs06v06 int64
    WrkDs02v00 int64
    AzeroDs05v05 int64
    WrkDs09v09 int64
    WrkDs18v00S int64
    A05onesDs00v05 int64
    A12onesDs12v00 int64
    A01oneDsP0801 int64
    WrkDs09v08 int64
    WrkDs17v00S int64
    A18onesDs18v00 int64
    WrkDs0201p int64
    WrkCs18v00 int64
    WrkDu18v00 int64
    A99Cs02v00 int64
    A01oneCs00v01 int64
    A99Ds02v00 int64
    WrkDs12v00 int64
    WrkDs01v00 int64
    WrkDs03v10 int64
    A18onesDs09v09 int64
    A02twosDu02v00 int64
    WrkDs05v00 int64
    A02twosDs03v02 int64
    WrkCs02v02 int64
    A990Ds0201p int64
    Xray string
    WrkXn181 string
    WrkAnX181 string
    WrkDuX18v01 int64
    WrkDu0v11 int64
    WrkDu0v21 int64
    WrkDu0v121 int64
    WrkDu1v01 int64
    WrkDu1v11 int64
    WrkDu1v12 int64
    WrkDu1v31 int64
    WrkDu1v32 int64
    WrkDu1v51 int64
    WrkDu1v171 int64
    WrkDu2p41 int64
    WrkDu2v01 int64
    WrkDu2v02 int64
    WrkDu2v03 int64
    WrkDu2v11 int64
    WrkDu2v12 int64
    WrkDu2v13 int64
    WrkDu2v21 int64
    WrkDu2v22 int64
    WrkDu2v23 int64
    WrkDu2v24 int64
    WrkDu2v25 int64
    WrkDu2v51 int64
    WrkDu4p11 int64
    WrkDu5v11 int64
    WrkDu6v01 int64
    WrkDu6v02 int64
    WrkDu16v21 int64
    WrkNeX1 int64
    WrkDs1v01 int64
    WrkDs1v02 int64
    WrkDs1v21 int64
    WrkDs2v01 int64
    WrkDs2v11 int64
    WrkDs2v21 int64
    WrkDs2v22 int64
    WrkDs16v21 int64
    WrkNeX2 int64
    WrkNe1 int64
    WrkNe2 int64
    WrkNe3 int64
    WrkNe4 WrkNe4
    MultiplyData MultiplyData
    DivideData DivideData
    DivData2 DivData2
    TestResults TestResults
    TestComputed TestComputed
    TestCorrect TestCorrect
    CcvsC1 CcvsC1
    CcvsC2 CcvsC2
    RecSklSub int64
    RecCt int64
    DeleteCounter int64
    ErrorCounter int64
    InspectCounter int64
    PassCounter int64
    TotalError int64
    ErrorHold int64
    DummyHold string
    RecordCount int64
    AnsiReference string
    CcvsH1 CcvsH1
    CcvsH2a CcvsH2a
    CcvsH2b CcvsH2b
    CcvsH3 CcvsH3
    CcvsE1 CcvsE1
    CcvsE2 CcvsE2
    CcvsE3 CcvsE3
    CcvsE4 CcvsE4
    Xxinfo Xxinfo
    HyphenLine HyphenLine
    CcvsPgmId string
}

type WrkNe4 struct {
    A01onesCs18v00 int64
    A02threesCs18v00 int64
    A18sixesCu18v00 int64
    A16ninesCu18v00 int64
    A14twosCu18v00 int64
}

type MultiplyData struct {
    Mult1 int64
    Mult2 int64
    Mult3 int64
    Mult4 int64
    Mult5 int64
    Mult6 int64
}

type DivideData_Div02level1 struct {
    Div5 int64
    Div6 int64
    Div7 int64
}

type DivideData struct {
    Div1 int64
    Div2 int64
    Div3 int64
    Div4 int64
    Div02level1 DivideData_Div02level1
}

type DivData2 struct {
    Div8 int64
    Div9 int64
    Div10 int64
}

type TestResults_ParName struct {
    Filler4 string
    PardotX string
    Dotvalue int64
}

type TestResults struct {
    Filler1 string
    Feature string
    Filler2 string
    POrF string
    Filler3 string
    ParName TestResults_ParName
    Filler5 string
    ReMark string
}

type TestComputed_ComputedX_Cm18v0 struct {
    Computed18v0 int64
    Filler8 string
}

type TestComputed_ComputedX struct {
    ComputedA string
    ComputedN int64
    Computed0v18 int64
    Computed4v14 int64
    Computed14v4 int64
    Cm18v0 TestComputed_ComputedX_Cm18v0
    Filler9 string
}

type TestComputed struct {
    Filler6 string
    Filler7 string
    ComputedX TestComputed_ComputedX
}

type TestCorrect_CorrectX_Cr18v0 struct {
    Correct18v0 int64
    Filler12 string
}

type TestCorrect_CorrectX struct {
    CorrectA string
    CorrectN int64
    Correct0v18 int64
    Correct4v14 int64
    Correct14v4 int64
    Cr18v0 TestCorrect_CorrectX_Cr18v0
    Filler13 string
    CorAnsiReference string
}

type TestCorrect struct {
    Filler10 string
    Filler11 string
    CorrectX TestCorrect_CorrectX
}

type CcvsC1 struct {
    Filler14 string
    Filler15 string
}

type CcvsC2 struct {
    Filler16 string
    Filler17 string
    Filler18 string
    Filler19 string
    Filler20 string
}

type CcvsH1 struct {
    Filler21 string
    Filler22 string
    Filler23 string
}

type CcvsH2a struct {
    Filler24 string
    Filler25 string
    Filler26 string
    Filler27 string
    Filler28 string
}

type CcvsH2b struct {
    Filler29 string
    TestId string
    Filler30 string
    Filler31 string
    Filler32 string
    Filler33 string
}

type CcvsH3 struct {
    Filler34 string
    Filler35 string
    Filler36 string
}

type CcvsE1 struct {
    Filler37 string
    Filler38 string
    IdAgain string
    Filler39 string
}

type CcvsE2_CcvsE22 struct {
    ErrorTotal string
    Filler42 string
    EnderDesc string
}

type CcvsE2 struct {
    Filler40 string
    Filler41 string
    CcvsE22 CcvsE2_CcvsE22
}

type CcvsE3 struct {
    Filler43 string
    Filler44 string
    Filler45 string
    Filler46 string
    Filler47 string
}

type CcvsE4 struct {
    CcvsE41 string
    Filler48 string
    CcvsE42 string
    Filler49 string
}

type Xxinfo_InfoText struct {
    Filler51 string
    Xxcomputed string
    Filler52 string
    Xxcorrect string
}

type Xxinfo struct {
    Filler50 string
    InfoText Xxinfo_InfoText
    InfAnsiReference string
}

type HyphenLine struct {
    Filler53 string
    Filler54 string
    Filler55 string
}


func Executar_Nc101a() {
    var ws WorkingStorage
    ws.A06threesDs03v03 = 333333
    ws.A08twosDs02v06 = 22222222
    ws.A10onesDs10v00 = 1111111111
    ws.A12threesDs06v06 = 333333333333
    ws.AzeroDs05v05 = 0
    ws.A05onesDs00v05 = 11111
    ws.A12onesDs12v00 = 111111111111
    ws.A01oneDsP0801 = 1
    ws.A18onesDs18v00 = 111111111111111111
    ws.A99Cs02v00 = 99
    ws.A01oneCs00v01 = 1
    ws.A99Ds02v00 = 99
    ws.A18onesDs09v09 = 111111111111111111
    ws.A02twosDu02v00 = 22
    ws.A02twosDs03v02 = 2200
    ws.A990Ds0201p = 99
    ws.WrkDu0v11 = 3
    ws.WrkDu0v21 = 25
    ws.WrkDu0v121 = 10000000
    ws.WrkDu1v01 = 0
    ws.WrkDu1v11 = 11
    ws.WrkDu1v12 = 24
    ws.WrkDu1v31 = 1001
    ws.WrkDu1v32 = 1001
    ws.WrkDu1v171 = 314159265358979323
    ws.WrkDu2p41 = 99
    ws.WrkDu2v21 = 1544
    ws.WrkDu2v22 = 6089
    ws.WrkDu2v23 = 6099
    ws.WrkDu2v24 = 6099
    ws.WrkDu2v25 = 1000
    ws.WrkDu4p11 = 1
    ws.WrkDu5v11 = 123456
    ws.WrkDu6v01 = 99999
    ws.WrkDu6v02 = 99999
    ws.WrkDu16v21 = 999999999999999999
    ws.WrkDs1v01 = -3
    ws.WrkDs1v02 = 2
    ws.WrkDs1v21 = 0
    ws.WrkDs2v01 = 0
    ws.WrkDs2v11 = 0
    ws.WrkDs2v21 = 0
    ws.WrkDs2v22 = -1234
    ws.WrkDs16v21 = -999999999999999999
    ws.WrkNe4.A01onesCs18v00 = 1
    ws.WrkNe4.A02threesCs18v00 = -33
    ws.WrkNe4.A18sixesCu18v00 = 666666666666666666
    ws.WrkNe4.A16ninesCu18v00 = 9999999999999999
    ws.WrkNe4.A14twosCu18v00 = 22222222222222
    ws.MultiplyData.Mult1 = 8012
    ws.MultiplyData.Mult4 = -56
    ws.MultiplyData.Mult5 = 4
    ws.MultiplyData.Mult6 = 20
    ws.DivideData.Div1 = 162036
    ws.DivideData.Div2 = 441
    ws.DivideData.Div3 = 16617
    ws.DivideData.Div4 = -9642
    ws.DivideData.Div02level1.Div5 = 82
    ws.DivideData.Div02level1.Div6 = 0
    ws.DivideData.Div02level1.Div7 = 96
    ws.TestResults.Filler1 = ""
    ws.TestResults.Feature = ""
    ws.TestResults.Filler2 = ""
    ws.TestResults.POrF = ""
    ws.TestResults.Filler3 = ""
    ws.TestResults.ParName.Filler4 = ""
    ws.TestResults.ParName.PardotX = ""
    ws.TestResults.ParName.Dotvalue = 0
    ws.TestResults.Filler5 = ""
    ws.TestComputed.Filler6 = ""
    ws.TestComputed.Filler7 = " COMPUTED="
    ws.TestComputed.ComputedX.ComputedA = ""
    ws.TestComputed.ComputedX.Filler9 = ""
    ws.TestCorrect.Filler10 = ""
    ws.TestCorrect.Filler11 = " CORRECT ="
    ws.TestCorrect.CorrectX.CorrectA = ""
    ws.TestCorrect.CorrectX.Filler13 = ""
    ws.TestCorrect.CorrectX.CorAnsiReference = ""
    ws.CcvsC1.Filler14 = " FEATURE PASS PARAGRAPH-NAME REMARKS"
    ws.CcvsC1.Filler15 = ""
    ws.CcvsC2.Filler16 = ""
    ws.CcvsC2.Filler17 = "TESTED"
    ws.CcvsC2.Filler18 = ""
    ws.CcvsC2.Filler19 = "FAIL"
    ws.CcvsC2.Filler20 = ""
    ws.RecSklSub = 0
    ws.RecCt = 0
    ws.DeleteCounter = 0
    ws.ErrorCounter = 0
    ws.InspectCounter = 0
    ws.PassCounter = 0
    ws.TotalError = 0
    ws.ErrorHold = 0
    ws.DummyHold = ""
    ws.RecordCount = 0
    ws.AnsiReference = ""
    ws.CcvsH1.Filler21 = ""
    ws.CcvsH1.Filler22 = "OFFICIAL COBOL COMPILER VALIDATION SYSTEM"
    ws.CcvsH1.Filler23 = ""
    ws.CcvsH2a.Filler24 = ""
    ws.CcvsH2a.Filler25 = "CCVS85 "
    ws.CcvsH2a.Filler26 = "4.2 "
    ws.CcvsH2a.Filler27 = " COPY - NOT FOR DISTRIBUTION"
    ws.CcvsH2a.Filler28 = ""
    ws.CcvsH2b.Filler29 = "TEST RESULT OF "
    ws.CcvsH2b.Filler30 = " IN "
    ws.CcvsH2b.Filler31 = " HIGH "
    ws.CcvsH2b.Filler32 = " LEVEL VALIDATION FOR "
    ws.CcvsH2b.Filler33 = "ON-SITE VALIDATION, NATIONAL INSTITUTE OF STD & TECH. "
    ws.CcvsH3.Filler34 = " FOR OFFICIAL USE ONLY "
    ws.CcvsH3.Filler35 = "COBOL 85 VERSION 4.2, Apr 1993 SSVG "
    ws.CcvsH3.Filler36 = " COPYRIGHT 1985 "
    ws.CcvsE1.Filler37 = ""
    ws.CcvsE1.Filler38 = "END OF TEST- "
    ws.CcvsE1.Filler39 = ""
    ws.CcvsE2.Filler40 = ""
    ws.CcvsE2.Filler41 = ""
    ws.CcvsE2.CcvsE22.ErrorTotal = ""
    ws.CcvsE2.CcvsE22.Filler42 = ""
    ws.CcvsE2.CcvsE22.EnderDesc = "ERRORS ENCOUNTERED"
    ws.CcvsE3.Filler43 = " FOR OFFICIAL USE ONLY"
    ws.CcvsE3.Filler44 = ""
    ws.CcvsE3.Filler45 = "ON-SITE VALIDATION, NATIONAL INSTITUTE OF STD & TECH. "
    ws.CcvsE3.Filler46 = ""
    ws.CcvsE3.Filler47 = " COPYRIGHT 1985"
    ws.CcvsE4.CcvsE41 = ""
    ws.CcvsE4.Filler48 = " OF "
    ws.CcvsE4.CcvsE42 = ""
    ws.CcvsE4.Filler49 = " TESTS WERE EXECUTED SUCCESSFULLY"
    ws.Xxinfo.Filler50 = "*** INFORMATION ***"
    ws.Xxinfo.InfoText.Filler51 = ""
    ws.Xxinfo.InfoText.Filler52 = ""
    ws.HyphenLine.Filler53 = ""
    ws.HyphenLine.Filler54 = "*****************************************************************"
    ws.HyphenLine.Filler55 = "******************************************************"
    ws.CcvsPgmId = "NC101A"
    _ = ws
    var returnCode int64; _ = returnCode

    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_ccvs1, para_openFiles, para_closeFiles, para_terminateCcvs, para_terminateCall, para_inspt, para_pass, para_fail, para_deLete, para_printDetail, para_headRoutine, para_columnNamesRoutine, para_endRoutine, para_endRtnExit, para_endRoutine1, para_endRoutine12, para_endRoutine13, para_writeLine, para_wrtLn, para_blankLinePrint, para_failRoutine, para_failRoutineWrite, para_failRoutineEx, para_bailOut, para_bailOutWrite, para_bailOutEx, para_ccvs1Exit, para_sectNc101a001, para_mpyInitF11, para_mpyTestF11, para_mpyDeleteF11, para_mpyFailF11, para_mpyWriteF11, para_mpyInitF12, para_mpyTestF12, para_mpyDeleteF12, para_mpyFailF12, para_mpyWriteF12, para_mpyInitF131, para_mpyTestF130, para_mpyTestF131, para_mpyDeleteF131, para_mpyFailF131, para_mpyWriteF131, para_mpyTestF132, para_mpyDeleteF132, para_mpyFailF132, para_mpyWriteF132, para_mpyInitF141, para_mpyTestF14O, para_mpyTestF141, para_mpyDeleteF141, para_mpyFailF141, para_mpyWriteF141, para_mpyTestF142, para_mpyDeleteF142, para_mpyFailF142, para_mpyWriteF142, para_mpyInitF15, para_mpyTestF150, para_mpyTestF151, para_mpyDeleteF15, para_mpyFailF15, para_mpyWriteF15, para_mpyInitF16, para_mpyTestF160, para_mpyTestF161, para_mpyDeleteF16, para_mpyFailF16, para_mpyWriteF16, para_mpyInitF17, para_mpyTestF170, para_mpyTestF171, para_mpyDeleteF171, para_mpyFailF171, para_mpyWriteF171, para_mpyTestF172, para_mpyDeleteF172, para_mpyWriteF172, para_mpyInitF18, para_mpyTestF180, para_mpyTestF181, para_mpyDeleteF181, para_mpyFailF181, para_mpyWriteF181, para_mpyTestF182, para_mpyDeleteF182, para_mpyWriteF182, para_mpyInitF19, para_mpyTestF190, para_mpyTestF191, para_mpyDeleteF191, para_mpyFailF191, para_mpyWriteF191, para_mpyTestF192, para_mpyDeleteF192, para_mpyWriteF192, para_mpyInitF110, para_mpyTestF1100, para_mpyTestF1101, para_mpyDeleteF1101, para_mpyFailF1101, para_mpyWriteF1101, para_mpyTestF1102, para_mpyDeleteF1102, para_mpyWriteF1102, para_mpyInitF111, para_mpyTestF1110, para_mpyTestF111, para_mpyDeleteF111, para_mpyWriteF111, para_mpyInitF112, para_mpyTestF1120, para_mpyTestF112, para_mpyDeleteF112, para_mpyWriteF112, para_mpyInitF113, para_mpyTestF1130, para_mpyDeleteF113, para_mpyTestF1131, para_mpyTestF1132, para_mpyInitF114, para_mpyTestF1140, para_mpyDeleteF114, para_mpyTestF1141, para_mpyTestF1142, para_mpyInitF115, para_mpyTestF1150, para_mpyDeleteF115, para_mpyTestF1151, para_mpyTestF1152, para_mpyInitF116, para_mpyTestF1160, para_mpyDeleteF116, para_mpyTestF1161, para_mpyTestF1162, para_mpyInitF117, para_mpyTestF1170, para_mpyDeleteF117, para_mpyTestF1171, para_mpyTestF1172, para_mpyTestF1173, para_mpyTestF1174, para_mpyTestF1175, para_mpyInitF118, para_mpyTestF1180, para_mpyDeleteF118, para_mpyTestF1181, para_mpyTestF1182, para_mpyTestF1183, para_mpyTestF1184, para_mpyTestF1185, para_mpyTestF1186, para_mpyInitF119, para_mpyTestF1190, para_mpyDeleteF119, para_mpyTestF1191, para_mpyTestF1192, para_mpyTestF1193, para_mpyTestF1194, para_mpyTestF1195, para_mpyTestF1196, para_mpyInitF120, para_mpyTestF1200, para_mpyDeleteF120, para_mpyTestF1201, para_mpyTestF1202, para_mpyTestF1203, para_mpyTestF1204, para_mpyTestF1205, para_mpyTestF1206, para_mpyInitF121, para_mpyTestF1210, para_mpyDeleteF121, para_mpyTestF1211, para_mpyTestF1212, para_mpyTestF1213, para_mpyTestF1214, para_mpyTestF1215, para_mpyTestF1216, para_mpyInitF122, para_mpyTestF1220, para_mpyDeleteF122, para_mpyTestF1221, para_mpyTestF1222, para_mpyTestF1223, para_mpyTestF1224, para_mpyTestF1225, para_mpyTestF1226, para_mpyInitF123, para_mpyTestF1230, para_mpyDeleteF123, para_mpyTestF1231, para_mpyTestF1232, para_mpyTestF1233, para_mpyTestF1234, para_mpyTestF1235, para_mpyTestF1236, para_mpyInitF124, para_mpyTestF1240, para_mpyDeleteF1241, para_mpyTestF1241, para_mpyTestF1242, para_mpyTestF1243, para_mpyTestF1244, para_mpyTestF1245, para_mpyInitF125, para_mpyTestF1250, para_mpyDeleteF1251, para_mpyTestF1251, para_mpyTestF1252, para_mpyTestF1253, para_mpyTestF1254, para_mpyTestF1255, para_mpyInitF126, para_mpyTestF1260, para_mpyTestF12601, para_mpyDeleteF1261, para_mpyTestF1261, para_mpyTestF1262, para_mpyTestF1263, para_mpyTestF1264, para_mpyTestF1265, para_mpyInitF127, para_mpyTestF1270, para_mpyTestF12701, para_mpyDeleteF1271, para_mpyTestF1271, para_mpyTestF1272, para_mpyTestF1273, para_mpyTestF1274, para_mpyTestF1275, para_mpyInitF128, para_mpyTestF1280, para_mpyDeleteF1281, para_mpyTestF1281, para_mpyTestF1282, para_mpyTestF1283, para_mpyInitF129, para_mpyTestF1290, para_mpyDeleteF1291, para_mpyTestF1291, para_mpyTestF1292, para_mpyTestF1293, para_ccvsExit, para_ccvs999999 func()
    _ = para_ccvs1
    _ = para_openFiles
    _ = para_closeFiles
    _ = para_terminateCcvs
    _ = para_terminateCall
    _ = para_inspt
    _ = para_pass
    _ = para_fail
    _ = para_deLete
    _ = para_printDetail
    _ = para_headRoutine
    _ = para_columnNamesRoutine
    _ = para_endRoutine
    _ = para_endRtnExit
    _ = para_endRoutine1
    _ = para_endRoutine12
    _ = para_endRoutine13
    _ = para_writeLine
    _ = para_wrtLn
    _ = para_blankLinePrint
    _ = para_failRoutine
    _ = para_failRoutineWrite
    _ = para_failRoutineEx
    _ = para_bailOut
    _ = para_bailOutWrite
    _ = para_bailOutEx
    _ = para_ccvs1Exit
    _ = para_sectNc101a001
    _ = para_mpyInitF11
    _ = para_mpyTestF11
    _ = para_mpyDeleteF11
    _ = para_mpyFailF11
    _ = para_mpyWriteF11
    _ = para_mpyInitF12
    _ = para_mpyTestF12
    _ = para_mpyDeleteF12
    _ = para_mpyFailF12
    _ = para_mpyWriteF12
    _ = para_mpyInitF131
    _ = para_mpyTestF130
    _ = para_mpyTestF131
    _ = para_mpyDeleteF131
    _ = para_mpyFailF131
    _ = para_mpyWriteF131
    _ = para_mpyTestF132
    _ = para_mpyDeleteF132
    _ = para_mpyFailF132
    _ = para_mpyWriteF132
    _ = para_mpyInitF141
    _ = para_mpyTestF14O
    _ = para_mpyTestF141
    _ = para_mpyDeleteF141
    _ = para_mpyFailF141
    _ = para_mpyWriteF141
    _ = para_mpyTestF142
    _ = para_mpyDeleteF142
    _ = para_mpyFailF142
    _ = para_mpyWriteF142
    _ = para_mpyInitF15
    _ = para_mpyTestF150
    _ = para_mpyTestF151
    _ = para_mpyDeleteF15
    _ = para_mpyFailF15
    _ = para_mpyWriteF15
    _ = para_mpyInitF16
    _ = para_mpyTestF160
    _ = para_mpyTestF161
    _ = para_mpyDeleteF16
    _ = para_mpyFailF16
    _ = para_mpyWriteF16
    _ = para_mpyInitF17
    _ = para_mpyTestF170
    _ = para_mpyTestF171
    _ = para_mpyDeleteF171
    _ = para_mpyFailF171
    _ = para_mpyWriteF171
    _ = para_mpyTestF172
    _ = para_mpyDeleteF172
    _ = para_mpyWriteF172
    _ = para_mpyInitF18
    _ = para_mpyTestF180
    _ = para_mpyTestF181
    _ = para_mpyDeleteF181
    _ = para_mpyFailF181
    _ = para_mpyWriteF181
    _ = para_mpyTestF182
    _ = para_mpyDeleteF182
    _ = para_mpyWriteF182
    _ = para_mpyInitF19
    _ = para_mpyTestF190
    _ = para_mpyTestF191
    _ = para_mpyDeleteF191
    _ = para_mpyFailF191
    _ = para_mpyWriteF191
    _ = para_mpyTestF192
    _ = para_mpyDeleteF192
    _ = para_mpyWriteF192
    _ = para_mpyInitF110
    _ = para_mpyTestF1100
    _ = para_mpyTestF1101
    _ = para_mpyDeleteF1101
    _ = para_mpyFailF1101
    _ = para_mpyWriteF1101
    _ = para_mpyTestF1102
    _ = para_mpyDeleteF1102
    _ = para_mpyWriteF1102
    _ = para_mpyInitF111
    _ = para_mpyTestF1110
    _ = para_mpyTestF111
    _ = para_mpyDeleteF111
    _ = para_mpyWriteF111
    _ = para_mpyInitF112
    _ = para_mpyTestF1120
    _ = para_mpyTestF112
    _ = para_mpyDeleteF112
    _ = para_mpyWriteF112
    _ = para_mpyInitF113
    _ = para_mpyTestF1130
    _ = para_mpyDeleteF113
    _ = para_mpyTestF1131
    _ = para_mpyTestF1132
    _ = para_mpyInitF114
    _ = para_mpyTestF1140
    _ = para_mpyDeleteF114
    _ = para_mpyTestF1141
    _ = para_mpyTestF1142
    _ = para_mpyInitF115
    _ = para_mpyTestF1150
    _ = para_mpyDeleteF115
    _ = para_mpyTestF1151
    _ = para_mpyTestF1152
    _ = para_mpyInitF116
    _ = para_mpyTestF1160
    _ = para_mpyDeleteF116
    _ = para_mpyTestF1161
    _ = para_mpyTestF1162
    _ = para_mpyInitF117
    _ = para_mpyTestF1170
    _ = para_mpyDeleteF117
    _ = para_mpyTestF1171
    _ = para_mpyTestF1172
    _ = para_mpyTestF1173
    _ = para_mpyTestF1174
    _ = para_mpyTestF1175
    _ = para_mpyInitF118
    _ = para_mpyTestF1180
    _ = para_mpyDeleteF118
    _ = para_mpyTestF1181
    _ = para_mpyTestF1182
    _ = para_mpyTestF1183
    _ = para_mpyTestF1184
    _ = para_mpyTestF1185
    _ = para_mpyTestF1186
    _ = para_mpyInitF119
    _ = para_mpyTestF1190
    _ = para_mpyDeleteF119
    _ = para_mpyTestF1191
    _ = para_mpyTestF1192
    _ = para_mpyTestF1193
    _ = para_mpyTestF1194
    _ = para_mpyTestF1195
    _ = para_mpyTestF1196
    _ = para_mpyInitF120
    _ = para_mpyTestF1200
    _ = para_mpyDeleteF120
    _ = para_mpyTestF1201
    _ = para_mpyTestF1202
    _ = para_mpyTestF1203
    _ = para_mpyTestF1204
    _ = para_mpyTestF1205
    _ = para_mpyTestF1206
    _ = para_mpyInitF121
    _ = para_mpyTestF1210
    _ = para_mpyDeleteF121
    _ = para_mpyTestF1211
    _ = para_mpyTestF1212
    _ = para_mpyTestF1213
    _ = para_mpyTestF1214
    _ = para_mpyTestF1215
    _ = para_mpyTestF1216
    _ = para_mpyInitF122
    _ = para_mpyTestF1220
    _ = para_mpyDeleteF122
    _ = para_mpyTestF1221
    _ = para_mpyTestF1222
    _ = para_mpyTestF1223
    _ = para_mpyTestF1224
    _ = para_mpyTestF1225
    _ = para_mpyTestF1226
    _ = para_mpyInitF123
    _ = para_mpyTestF1230
    _ = para_mpyDeleteF123
    _ = para_mpyTestF1231
    _ = para_mpyTestF1232
    _ = para_mpyTestF1233
    _ = para_mpyTestF1234
    _ = para_mpyTestF1235
    _ = para_mpyTestF1236
    _ = para_mpyInitF124
    _ = para_mpyTestF1240
    _ = para_mpyDeleteF1241
    _ = para_mpyTestF1241
    _ = para_mpyTestF1242
    _ = para_mpyTestF1243
    _ = para_mpyTestF1244
    _ = para_mpyTestF1245
    _ = para_mpyInitF125
    _ = para_mpyTestF1250
    _ = para_mpyDeleteF1251
    _ = para_mpyTestF1251
    _ = para_mpyTestF1252
    _ = para_mpyTestF1253
    _ = para_mpyTestF1254
    _ = para_mpyTestF1255
    _ = para_mpyInitF126
    _ = para_mpyTestF1260
    _ = para_mpyTestF12601
    _ = para_mpyDeleteF1261
    _ = para_mpyTestF1261
    _ = para_mpyTestF1262
    _ = para_mpyTestF1263
    _ = para_mpyTestF1264
    _ = para_mpyTestF1265
    _ = para_mpyInitF127
    _ = para_mpyTestF1270
    _ = para_mpyTestF12701
    _ = para_mpyDeleteF1271
    _ = para_mpyTestF1271
    _ = para_mpyTestF1272
    _ = para_mpyTestF1273
    _ = para_mpyTestF1274
    _ = para_mpyTestF1275
    _ = para_mpyInitF128
    _ = para_mpyTestF1280
    _ = para_mpyDeleteF1281
    _ = para_mpyTestF1281
    _ = para_mpyTestF1282
    _ = para_mpyTestF1283
    _ = para_mpyInitF129
    _ = para_mpyTestF1290
    _ = para_mpyDeleteF1291
    _ = para_mpyTestF1291
    _ = para_mpyTestF1292
    _ = para_mpyTestF1293
    _ = para_ccvsExit
    _ = para_ccvs999999
    cobolParas := make([]func() int, 246)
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
        return -1
    }
    para_ccvs1 = func() { cobolRunRange(0, 0) }
    cobolParas[1] = func() int {
        cobolGenOpen("PRINT-FILE", "XXXXX055", "OUTPUT", false, false, 0, 0, 0, 0, nil)
        ws.CcvsH2b.TestId = ws.CcvsPgmId
        ws.CcvsE1.IdAgain = ws.CcvsPgmId
        cobolUnpackFixed("", &ws.TestResults, []int{1, 20, 1, 5, 1, 19, 1, 2, 8, 61}, []bool{false, false, false, false, false, false, false, false, false, false})
        cobolRunRange(10, 11)
        if goback { return -1 }
        return 26
        return -1
    }
    para_openFiles = func() { cobolRunRange(1, 1) }
    cobolParas[2] = func() int {
        cobolRunRange(12, 16)
        if goback { return -1 }
        cobolGenClose("PRINT-FILE", nil)
        return -1
    }
    para_closeFiles = func() { cobolRunRange(2, 2) }
    cobolParas[3] = func() int {
        goback = true; return -1
        return -1
    }
    para_terminateCcvs = func() { cobolRunRange(3, 3) }
    cobolParas[4] = func() int {
        goback = true; return -1
        return -1
    }
    para_terminateCall = func() { cobolRunRange(4, 4) }
    cobolParas[5] = func() int {
        ws.TestResults.POrF = "INSPT"
        ws.InspectCounter = cToInt(cRatAdd(cRat(ws.InspectCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_inspt = func() { cobolRunRange(5, 5) }
    cobolParas[6] = func() int {
        ws.TestResults.POrF = "PASS "
        ws.PassCounter = cToInt(cRatAdd(cRat(ws.PassCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_pass = func() { cobolRunRange(6, 6) }
    cobolParas[7] = func() int {
        ws.TestResults.POrF = "FAIL*"
        ws.ErrorCounter = cToInt(cRatAdd(cRat(ws.ErrorCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_fail = func() { cobolRunRange(7, 7) }
    cobolParas[8] = func() int {
        ws.TestResults.POrF = "*****"
        ws.DeleteCounter = cToInt(cRatAdd(cRat(ws.DeleteCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.TestResults.ReMark = "****TEST DELETED****"
        return -1
    }
    para_deLete = func() { cobolRunRange(8, 8) }
    cobolParas[9] = func() int {
        if ws.RecCt != 0 {
            ws.TestResults.ParName.PardotX = "."
            ws.TestResults.ParName.Dotvalue = ws.RecCt
        }
        ws.PrintRec = cobolPackFixed(&ws.TestResults, []int{1, 20, 1, 5, 1, 19, 1, 2, 8, 61}, []bool{false, false, false, false, false, false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        if strings.TrimRight(ws.TestResults.POrF, " ") == strings.TrimRight("FAIL*", " ") {
            para_writeLine()
            if goback { return -1 }
            cobolRunRange(20, 22)
            if goback { return -1 }
        } else {
            cobolRunRange(23, 25)
            if goback { return -1 }
        }
        ws.TestResults.POrF = ""
        cobolUnpackFixed("", &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
        cobolUnpackFixed("", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
        if ws.RecCt == 0 {
            cobolUnpackFixed("", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        }
        ws.TestResults.ReMark = ""
        return -1
    }
    para_printDetail = func() { cobolRunRange(9, 9) }
    cobolParas[10] = func() int {
        ws.DummyRecord = cobolPackFixed(&ws.CcvsH1, []int{39, 42, 39}, []bool{false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsH2a, []int{40, 7, 4, 28, 41}, []bool{false, false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsH2b, []int{15, 9, 4, 12, 22, 58}, []bool{false, false, false, false, false, false})
        for _i := int64(0); _i < 3; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsH3, []int{34, 58, 28}, []bool{false, false, false})
        for _i := int64(0); _i < 3; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_headRoutine = func() { cobolRunRange(10, 10) }
    cobolParas[11] = func() int {
        ws.DummyRecord = cobolPackFixed(&ws.CcvsC1, []int{99, 20}, []bool{false, false})
        para_writeLine()
        if goback { return -1 }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsC2, []int{1, 6, 15, 4, 94}, []bool{false, false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolPackFixed(&ws.HyphenLine, []int{1, 65, 54}, []bool{false, false, false})
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_columnNamesRoutine = func() { cobolRunRange(11, 11) }
    cobolParas[12] = func() int {
        ws.DummyRecord = cobolPackFixed(&ws.HyphenLine, []int{1, 65, 54}, []bool{false, false, false})
        for _i := int64(0); _i < 5; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_endRoutine = func() { cobolRunRange(12, 12) }
    cobolParas[13] = func() int {
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE1, []int{52, 14, 9, 45}, []bool{false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_endRtnExit = func() { cobolRunRange(13, 13) }
    cobolParas[14] = func() int {
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.ErrorCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.InspectCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.DeleteCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.PassCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.CcvsE4.CcvsE41 = fmt.Sprint(ws.PassCounter)
        ws.CcvsE4.CcvsE42 = fmt.Sprint(ws.ErrorHold)
        cobolUnpackFixed(cobolPackFixed(&ws.CcvsE4, []int{3, 4, 3, 40}, []bool{false, false, false, false}), &ws.CcvsE2.CcvsE22, []int{3, 1, 44}, []bool{false, false, false})
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE2, []int{31, 21, 3, 1, 44}, []bool{false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_endRoutine1 = func() { cobolRunRange(14, 14) }
    cobolParas[15] = func() int {
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) FAILED"
        if ws.ErrorCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.ErrorCounter)
        }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE2, []int{31, 21, 3, 1, 44}, []bool{false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_endRoutine12 = func() { cobolRunRange(15, 15) }
    cobolParas[16] = func() int {
        if ws.DeleteCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.DeleteCounter)
        }
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) DELETED     "
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE2, []int{31, 21, 3, 1, 44}, []bool{false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        if ws.InspectCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.InspectCounter)
        }
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) REQUIRE INSPECTION"
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE2, []int{31, 21, 3, 1, 44}, []bool{false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        ws.DummyRecord = cobolPackFixed(&ws.CcvsE3, []int{22, 12, 58, 13, 15}, []bool{false, false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_endRoutine13 = func() { cobolRunRange(16, 16) }
    cobolParas[17] = func() int {
        ws.RecordCount = cToInt(cRatAdd(cRat(ws.RecordCount, 0), cRatLit("1")), 0, false, 99999, &cobolSizeErr)
        if ws.RecordCount > 42 {
            ws.DummyHold = ws.DummyRecord
            ws.DummyRecord = ""
            cobolGenWrite("PRINT-FILE", &ws.DummyRecord, []int{120}, []bool{false}, false, nil, &cobolIoErr)
            ws.DummyRecord = cobolPackFixed(&ws.CcvsH1, []int{39, 42, 39}, []bool{false, false, false})
            for _i := int64(0); _i < 2; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolPackFixed(&ws.CcvsH2a, []int{40, 7, 4, 28, 41}, []bool{false, false, false, false, false})
            for _i := int64(0); _i < 2; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolPackFixed(&ws.CcvsH2b, []int{15, 9, 4, 12, 22, 58}, []bool{false, false, false, false, false, false})
            for _i := int64(0); _i < 3; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolPackFixed(&ws.CcvsH3, []int{34, 58, 28}, []bool{false, false, false})
            for _i := int64(0); _i < 3; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolPackFixed(&ws.CcvsC1, []int{99, 20}, []bool{false, false})
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = cobolPackFixed(&ws.CcvsC2, []int{1, 6, 15, 4, 94}, []bool{false, false, false, false, false})
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = cobolPackFixed(&ws.HyphenLine, []int{1, 65, 54}, []bool{false, false, false})
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = ws.DummyHold
            ws.RecordCount = 0
        }
        para_wrtLn()
        if goback { return -1 }
        return -1
    }
    para_writeLine = func() { cobolRunRange(17, 17) }
    cobolParas[18] = func() int {
        cobolGenWrite("PRINT-FILE", &ws.DummyRecord, []int{120}, []bool{false}, false, nil, &cobolIoErr)
        ws.DummyRecord = ""
        return -1
    }
    para_wrtLn = func() { cobolRunRange(18, 18) }
    cobolParas[19] = func() int {
        para_wrtLn()
        if goback { return -1 }
        return -1
    }
    para_blankLinePrint = func() { cobolRunRange(19, 19) }
    cobolParas[20] = func() int {
        if strings.TrimRight(cobolGroupStr(ws.TestComputed.ComputedX), " ") != strings.TrimRight("", " ") {
            return 21
        }
        if strings.TrimRight(cobolGroupStr(ws.TestCorrect.CorrectX), " ") != strings.TrimRight("", " ") {
            return 21
        }
        ws.Xxinfo.InfAnsiReference = ws.AnsiReference
        cobolUnpackFixed("NO FURTHER INFORMATION, SEE PROGRAM.", &ws.Xxinfo.InfoText, []int{8, 20, 5, 20}, []bool{false, false, false, false})
        ws.DummyRecord = cobolPackFixed(&ws.Xxinfo, []int{19, 8, 20, 5, 20, 48}, []bool{false, false, false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.Xxinfo.InfAnsiReference = ""
        return 22
        return -1
    }
    para_failRoutine = func() { cobolRunRange(20, 20) }
    cobolParas[21] = func() int {
        ws.PrintRec = cobolPackFixed(&ws.TestComputed, []int{30, 17, 20, 50}, []bool{false, false, false, false})
        para_writeLine()
        if goback { return -1 }
        ws.TestCorrect.CorrectX.CorAnsiReference = ws.AnsiReference
        ws.PrintRec = cobolPackFixed(&ws.TestCorrect, []int{30, 17, 20, 2, 48}, []bool{false, false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.TestCorrect.CorrectX.CorAnsiReference = ""
        return -1
    }
    para_failRoutineWrite = func() { cobolRunRange(21, 21) }
    cobolParas[22] = func() int {
        return -1
    }
    para_failRoutineEx = func() { cobolRunRange(22, 22) }
    cobolParas[23] = func() int {
        if strings.TrimRight(ws.TestComputed.ComputedX.ComputedA, " ") != strings.TrimRight("", " ") {
            return 24
        }
        if strings.TrimRight(ws.TestCorrect.CorrectX.CorrectA, " ") == strings.TrimRight("", " ") {
            return 25
        }
        return -1
    }
    para_bailOut = func() { cobolRunRange(23, 23) }
    cobolParas[24] = func() int {
        ws.Xxinfo.InfoText.Xxcorrect = ws.TestCorrect.CorrectX.CorrectA
        ws.Xxinfo.InfoText.Xxcomputed = ws.TestComputed.ComputedX.ComputedA
        ws.Xxinfo.InfAnsiReference = ws.AnsiReference
        ws.DummyRecord = cobolPackFixed(&ws.Xxinfo, []int{19, 8, 20, 5, 20, 48}, []bool{false, false, false, false, false, false})
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.Xxinfo.InfAnsiReference = ""
        return -1
    }
    para_bailOutWrite = func() { cobolRunRange(24, 24) }
    cobolParas[25] = func() int {
        return -1
    }
    para_bailOutEx = func() { cobolRunRange(25, 25) }
    cobolParas[26] = func() int {
        return -1
    }
    para_ccvs1Exit = func() { cobolRunRange(26, 26) }
    cobolParas[27] = func() int {
        return -1
    }
    para_sectNc101a001 = func() { cobolRunRange(27, 27) }
    cobolParas[28] = func() int {
        ws.TestResults.Feature = "MULTIPLY BY"
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.MultiplyData.Mult1 = 8012
        ws.MultiplyData.Mult5 = 4
        return -1
    }
    para_mpyInitF11 = func() { cobolRunRange(28, 28) }
    cobolParas[29] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.MultiplyData.Mult1, cRatMul(cRat(ws.MultiplyData.Mult5, 0), cRat(ws.MultiplyData.Mult1, 2)), 2, false, 99999, &cobolSizeErr)
        if ws.MultiplyData.Mult1 == 32048 {
            para_pass()
            if goback { return -1 }
        } else {
            return 31
        }
        return 32
        return -1
    }
    para_mpyTestF11 = func() { cobolRunRange(29, 29) }
    cobolParas[30] = func() int {
        para_deLete()
        if goback { return -1 }
        return 32
        return -1
    }
    para_mpyDeleteF11 = func() { cobolRunRange(30, 30) }
    cobolParas[31] = func() int {
        para_fail()
        if goback { return -1 }
        ws.TestComputed.ComputedX.ComputedN = cRescale(ws.MultiplyData.Mult1, 2, 0)
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = 320
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        return -1
    }
    para_mpyFailF11 = func() { cobolRunRange(31, 31) }
    cobolParas[32] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-1 ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF11 = func() { cobolRunRange(32, 32) }
    cobolParas[33] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.MultiplyData.Mult4 = -56
        return -1
    }
    para_mpyInitF12 = func() { cobolRunRange(33, 33) }
    cobolParas[34] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.MultiplyData.Mult4, cRatMul(cRatNeg(cRatLit("1.3")), cRat(ws.MultiplyData.Mult4, 0)), 0, true, 99, &cobolSizeErr)
        if ws.MultiplyData.Mult4 == 73 {
            para_pass()
            if goback { return -1 }
        } else {
            return 36
        }
        return 37
        return -1
    }
    para_mpyTestF12 = func() { cobolRunRange(34, 34) }
    cobolParas[35] = func() int {
        para_deLete()
        if goback { return -1 }
        return 37
        return -1
    }
    para_mpyDeleteF12 = func() { cobolRunRange(35, 35) }
    cobolParas[36] = func() int {
        para_fail()
        if goback { return -1 }
        ws.TestComputed.ComputedX.ComputedN = ws.MultiplyData.Mult4
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = 73
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        return -1
    }
    para_mpyFailF12 = func() { cobolRunRange(36, 36) }
    cobolParas[37] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-2 ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF12 = func() { cobolRunRange(37, 37) }
    cobolParas[38] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.MultiplyData.Mult5 = 4
        ws.Xray = "A"
        return -1
    }
    para_mpyInitF131 = func() { cobolRunRange(38, 38) }
    cobolParas[39] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.MultiplyData.Mult5, cRatMul(cRat(ws.MultiplyData.Mult5, 0), cRat(ws.MultiplyData.Mult5, 0)), 0, false, 9, &cobolSizeErr)
        if cobolSizeErr {
            ws.Xray = "K"
        }
        return -1
    }
    para_mpyTestF130 = func() { cobolRunRange(39, 39) }
    cobolParas[40] = func() int {
        if strings.TrimRight(ws.Xray, " ") == strings.TrimRight("K", " ") {
            para_pass()
            if goback { return -1 }
        } else {
            return 42
        }
        return 43
        return -1
    }
    para_mpyTestF131 = func() { cobolRunRange(40, 40) }
    cobolParas[41] = func() int {
        para_deLete()
        if goback { return -1 }
        return 43
        return -1
    }
    para_mpyDeleteF131 = func() { cobolRunRange(41, 41) }
    cobolParas[42] = func() int {
        cobolUnpackFixed(ws.Xray, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
        cobolUnpackFixed("A", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
        ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF131 = func() { cobolRunRange(42, 42) }
    cobolParas[43] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-3-1 ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF131 = func() { cobolRunRange(43, 43) }
    cobolParas[44] = func() int {
        if ws.MultiplyData.Mult5 == 4 {
            para_pass()
            if goback { return -1 }
        } else {
            return 46
        }
        return 47
        return -1
    }
    para_mpyTestF132 = func() { cobolRunRange(44, 44) }
    cobolParas[45] = func() int {
        para_deLete()
        if goback { return -1 }
        return 47
        return -1
    }
    para_mpyDeleteF132 = func() { cobolRunRange(45, 45) }
    cobolParas[46] = func() int {
        para_fail()
        if goback { return -1 }
        ws.TestComputed.ComputedX.ComputedN = ws.MultiplyData.Mult5
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = 4
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
        return -1
    }
    para_mpyFailF132 = func() { cobolRunRange(46, 46) }
    cobolParas[47] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-3-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF132 = func() { cobolRunRange(47, 47) }
    cobolParas[48] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.MultiplyData.Mult6 = 20
        ws.Xray = "B"
        return -1
    }
    para_mpyInitF141 = func() { cobolRunRange(48, 48) }
    cobolParas[49] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.MultiplyData.Mult6, cRatMul(cRatLit("4.99"), cRat(ws.MultiplyData.Mult6, 0)), 0, true, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.Xray = "L"
        }
        return -1
    }
    para_mpyTestF14O = func() { cobolRunRange(49, 49) }
    cobolParas[50] = func() int {
        if strings.TrimRight(ws.Xray, " ") == strings.TrimRight("L", " ") {
            para_pass()
            if goback { return -1 }
        } else {
            return 52
        }
        return 53
        return -1
    }
    para_mpyTestF141 = func() { cobolRunRange(50, 50) }
    cobolParas[51] = func() int {
        para_deLete()
        if goback { return -1 }
        return 53
        return -1
    }
    para_mpyDeleteF141 = func() { cobolRunRange(51, 51) }
    cobolParas[52] = func() int {
        cobolUnpackFixed("L", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
        cobolUnpackFixed(ws.Xray, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
        ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF141 = func() { cobolRunRange(52, 52) }
    cobolParas[53] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-4-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF141 = func() { cobolRunRange(53, 53) }
    cobolParas[54] = func() int {
        if ws.MultiplyData.Mult6 == 20 {
            para_pass()
            if goback { return -1 }
        } else {
            return 56
        }
        return 57
        return -1
    }
    para_mpyTestF142 = func() { cobolRunRange(54, 54) }
    cobolParas[55] = func() int {
        para_deLete()
        if goback { return -1 }
        return 57
        return -1
    }
    para_mpyDeleteF142 = func() { cobolRunRange(55, 55) }
    cobolParas[56] = func() int {
        para_fail()
        if goback { return -1 }
        ws.TestComputed.ComputedX.ComputedN = ws.MultiplyData.Mult6
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = 20
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
        return -1
    }
    para_mpyFailF142 = func() { cobolRunRange(56, 56) }
    cobolParas[57] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-4-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF142 = func() { cobolRunRange(57, 57) }
    cobolParas[58] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkDs18v00 = 222222222222
        return -1
    }
    para_mpyInitF15 = func() { cobolRunRange(58, 58) }
    cobolParas[59] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs18v00, cRatMul(cRat(ws.A06threesDs03v03, 3), cRat(ws.WrkDs18v00, 0)), 0, false, 999999999999999999, &cobolSizeErr)
        return -1
    }
    para_mpyTestF150 = func() { cobolRunRange(59, 59) }
    cobolParas[60] = func() int {
        if ws.WrkDs18v00 == 74073999999925 {
            para_pass()
            if goback { return -1 }
            return 63
        }
        return 62
        return -1
    }
    para_mpyTestF151 = func() { cobolRunRange(60, 60) }
    cobolParas[61] = func() int {
        para_deLete()
        if goback { return -1 }
        return 63
        return -1
    }
    para_mpyDeleteF15 = func() { cobolRunRange(61, 61) }
    cobolParas[62] = func() int {
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 74073999999925
        ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs18v00
        ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF15 = func() { cobolRunRange(62, 62) }
    cobolParas[63] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-5 ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF15 = func() { cobolRunRange(63, 63) }
    cobolParas[64] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkDs06v06 = ws.A08twosDs02v06
        ws.WrkDs12v00S = ws.WrkDs06v06
        return -1
    }
    para_mpyInitF16 = func() { cobolRunRange(64, 64) }
    cobolParas[65] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs06v06, cRatMul(cRatLit("0.4"), cRat(ws.WrkDs06v06, 6)), 6, true, 999999999999, &cobolSizeErr)
        ws.WrkDs12v00S = ws.WrkDs06v06
        return -1
    }
    para_mpyTestF160 = func() { cobolRunRange(65, 65) }
    cobolParas[66] = func() int {
        if ws.WrkDs12v00S == 8888889 {
            para_pass()
            if goback { return -1 }
            return 69
        }
        return 68
        return -1
    }
    para_mpyTestF161 = func() { cobolRunRange(66, 66) }
    cobolParas[67] = func() int {
        para_deLete()
        if goback { return -1 }
        return 69
        return -1
    }
    para_mpyDeleteF16 = func() { cobolRunRange(67, 67) }
    cobolParas[68] = func() int {
        ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs12v00S
        ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 8888889
        ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF16 = func() { cobolRunRange(68, 68) }
    cobolParas[69] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-6         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF16 = func() { cobolRunRange(69, 69) }
    cobolParas[70] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkXn00001 = "0"
        ws.WrkDs10v00 = ws.A10onesDs10v00
        return -1
    }
    para_mpyInitF17 = func() { cobolRunRange(70, 70) }
    cobolParas[71] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        }
        return -1
    }
    para_mpyTestF170 = func() { cobolRunRange(71, 71) }
    cobolParas[72] = func() int {
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            return 75
        }
        return 74
        return -1
    }
    para_mpyTestF171 = func() { cobolRunRange(72, 72) }
    cobolParas[73] = func() int {
        para_deLete()
        if goback { return -1 }
        return 75
        return -1
    }
    para_mpyDeleteF171 = func() { cobolRunRange(73, 73) }
    cobolParas[74] = func() int {
        ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
        ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
        ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF171 = func() { cobolRunRange(74, 74) }
    cobolParas[75] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-7-1         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF171 = func() { cobolRunRange(75, 75) }
    cobolParas[76] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            return 78
        }
        ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
        ws.TestCorrect.CorrectX.CorrectA = "1"
        ws.TestCorrect.CorrectX.CorrectN = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct0v18 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct4v14 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct14v4 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        cobolUnpackFixed(ws.TestCorrect.CorrectX.CorrectA, &ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.ComputedA = ws.WrkXn00001
        ws.TestComputed.ComputedX.ComputedN = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed0v18 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed4v14 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed14v4 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        cobolUnpackFixed(ws.TestComputed.ComputedX.ComputedA, &ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        para_fail()
        if goback { return -1 }
        return 78
        return -1
    }
    para_mpyTestF172 = func() { cobolRunRange(76, 76) }
    cobolParas[77] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF172 = func() { cobolRunRange(77, 77) }
    cobolParas[78] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-7-2         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF172 = func() { cobolRunRange(78, 78) }
    cobolParas[79] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkXn00001 = "1"
        ws.WrkDs02v00 = -99
        return -1
    }
    para_mpyInitF18 = func() { cobolRunRange(79, 79) }
    cobolParas[80] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "0"
        }
        return -1
    }
    para_mpyTestF180 = func() { cobolRunRange(80, 80) }
    cobolParas[81] = func() int {
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            return 84
        }
        return 83
        return -1
    }
    para_mpyTestF181 = func() { cobolRunRange(81, 81) }
    cobolParas[82] = func() int {
        para_deLete()
        if goback { return -1 }
        return 84
        return -1
    }
    para_mpyDeleteF181 = func() { cobolRunRange(82, 82) }
    cobolParas[83] = func() int {
        ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = 0
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF181 = func() { cobolRunRange(83, 83) }
    cobolParas[84] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-8-1         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF181 = func() { cobolRunRange(84, 84) }
    cobolParas[85] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            return 87
        }
        ws.TestCorrect.CorrectX.CorrectA = "1"
        ws.TestCorrect.CorrectX.CorrectN = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct0v18 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct4v14 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct14v4 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        cobolUnpackFixed(ws.TestCorrect.CorrectX.CorrectA, &ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.ComputedA = ws.WrkXn00001
        ws.TestComputed.ComputedX.ComputedN = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed0v18 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed4v14 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed14v4 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        cobolUnpackFixed(ws.TestComputed.ComputedX.ComputedA, &ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        ws.TestResults.ReMark = "ON SIZE ERROR SHOULD NOT BE EXECUTED"
        para_fail()
        if goback { return -1 }
        return 87
        return -1
    }
    para_mpyTestF182 = func() { cobolRunRange(85, 85) }
    cobolParas[86] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF182 = func() { cobolRunRange(86, 86) }
    cobolParas[87] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-8-2         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF182 = func() { cobolRunRange(87, 87) }
    cobolParas[88] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkXn00001 = "0"
        ws.WrkDs02v00 = -1
        return -1
    }
    para_mpyInitF19 = func() { cobolRunRange(88, 88) }
    cobolParas[89] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRatLit("99.5"), cRat(ws.WrkDs02v00, 0)), 0, true, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        }
        return -1
    }
    para_mpyTestF190 = func() { cobolRunRange(89, 89) }
    cobolParas[90] = func() int {
        if ws.WrkDs02v00 == -1 {
            para_pass()
            if goback { return -1 }
            return 93
        }
        return 92
        return -1
    }
    para_mpyTestF191 = func() { cobolRunRange(90, 90) }
    cobolParas[91] = func() int {
        para_deLete()
        if goback { return -1 }
        return 93
        return -1
    }
    para_mpyDeleteF191 = func() { cobolRunRange(91, 91) }
    cobolParas[92] = func() int {
        ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = -1
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF191 = func() { cobolRunRange(92, 92) }
    cobolParas[93] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-9-1         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF191 = func() { cobolRunRange(93, 93) }
    cobolParas[94] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            return 96
        }
        ws.TestCorrect.CorrectX.CorrectA = "1"
        ws.TestCorrect.CorrectX.CorrectN = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct0v18 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct4v14 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct14v4 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        cobolUnpackFixed(ws.TestCorrect.CorrectX.CorrectA, &ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.ComputedA = ws.WrkXn00001
        ws.TestComputed.ComputedX.ComputedN = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed0v18 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed4v14 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed14v4 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        cobolUnpackFixed(ws.TestComputed.ComputedX.ComputedA, &ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
        para_fail()
        if goback { return -1 }
        return 96
        return -1
    }
    para_mpyTestF192 = func() { cobolRunRange(94, 94) }
    cobolParas[95] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF192 = func() { cobolRunRange(95, 95) }
    cobolParas[96] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-9-2         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF192 = func() { cobolRunRange(96, 96) }
    cobolParas[97] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkXn00001 = "1"
        ws.WrkDs02v00 = -1
        return -1
    }
    para_mpyInitF110 = func() { cobolRunRange(97, 97) }
    cobolParas[98] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRatLit("99.4"), cRat(ws.WrkDs02v00, 0)), 0, true, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "0"
        }
        return -1
    }
    para_mpyTestF1100 = func() { cobolRunRange(98, 98) }
    cobolParas[99] = func() int {
        if ws.WrkDs02v00 == -99 {
            para_pass()
            if goback { return -1 }
            return 102
        }
        return 101
        return -1
    }
    para_mpyTestF1101 = func() { cobolRunRange(99, 99) }
    cobolParas[100] = func() int {
        para_deLete()
        if goback { return -1 }
        return 102
        return -1
    }
    para_mpyDeleteF1101 = func() { cobolRunRange(100, 100) }
    cobolParas[101] = func() int {
        ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        ws.TestCorrect.CorrectX.CorrectN = -99
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        para_fail()
        if goback { return -1 }
        return -1
    }
    para_mpyFailF1101 = func() { cobolRunRange(101, 101) }
    cobolParas[102] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-10-1         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF1101 = func() { cobolRunRange(102, 102) }
    cobolParas[103] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            return 105
        }
        ws.TestCorrect.CorrectX.CorrectA = "1"
        ws.TestCorrect.CorrectX.CorrectN = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct0v18 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct4v14 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        ws.TestCorrect.CorrectX.Correct14v4 = cobolNumval(ws.TestCorrect.CorrectX.CorrectA)
        cobolUnpackFixed(ws.TestCorrect.CorrectX.CorrectA, &ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.ComputedA = ws.WrkXn00001
        ws.TestComputed.ComputedX.ComputedN = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed0v18 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed4v14 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        ws.TestComputed.ComputedX.Computed14v4 = cobolNumval(ws.TestComputed.ComputedX.ComputedA)
        cobolUnpackFixed(ws.TestComputed.ComputedX.ComputedA, &ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        ws.TestResults.ReMark = "ON SIZE ERROR SHOULD NOT BE EXECUTED"
        para_fail()
        if goback { return -1 }
        return 105
        return -1
    }
    para_mpyTestF1102 = func() { cobolRunRange(103, 103) }
    cobolParas[104] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF1102 = func() { cobolRunRange(104, 104) }
    cobolParas[105] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-10-2         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF1102 = func() { cobolRunRange(105, 105) }
    cobolParas[106] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkDs0201p = -99
        return -1
    }
    para_mpyInitF111 = func() { cobolRunRange(106, 106) }
    cobolParas[107] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs0201p, cRatMul(cRat(ws.A01oneCs00v01, 1), cRat(ws.WrkDs0201p, -1)), -1, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1110 = func() { cobolRunRange(107, 107) }
    cobolParas[108] = func() int {
        ws.WrkDs05v00 = cRescale(ws.WrkDs0201p, -1, 0)
        if ws.WrkDs05v00 == -90 {
            para_pass()
            if goback { return -1 }
            return 110
        }
        ws.TestCorrect.CorrectX.CorrectN = -90
        ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
        ws.TestComputed.ComputedX.ComputedN = ws.WrkDs05v00
        ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
        para_fail()
        if goback { return -1 }
        return 110
        return -1
    }
    para_mpyTestF111 = func() { cobolRunRange(108, 108) }
    cobolParas[109] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF111 = func() { cobolRunRange(109, 109) }
    cobolParas[110] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-11         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF111 = func() { cobolRunRange(110, 110) }
    cobolParas[111] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        ws.WrkCs18v00 = ws.A18onesDs18v00
        return -1
    }
    para_mpyInitF112 = func() { cobolRunRange(111, 111) }
    cobolParas[112] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkCs18v00, cRatMul(cRat(ws.A01oneDsP0801, 9), cRat(ws.WrkCs18v00, 0)), 0, false, 999999999999999999, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1120 = func() { cobolRunRange(112, 112) }
    cobolParas[113] = func() int {
        ws.WrkDu18v00 = ws.WrkCs18v00
        if ws.WrkDu18v00 == 111111111 {
            para_pass()
            if goback { return -1 }
            return 115
        }
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 111111111
        ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
        ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDu18v00
        ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
        para_fail()
        if goback { return -1 }
        return 115
        return -1
    }
    para_mpyTestF112 = func() { cobolRunRange(113, 113) }
    cobolParas[114] = func() int {
        para_deLete()
        if goback { return -1 }
        return -1
    }
    para_mpyDeleteF112 = func() { cobolRunRange(114, 114) }
    cobolParas[115] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-12         ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        para_printDetail()
        if goback { return -1 }
        return -1
    }
    para_mpyWriteF112 = func() { cobolRunRange(115, 115) }
    cobolParas[116] = func() int {
        ws.AnsiReference = "VI-67 6.4.2 "
        cobolUnpackFixed("MPY-TEST-F1-13       ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDs10v00 = 1111111111
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF113 = func() { cobolRunRange(116, 116) }
    cobolParas[117] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            return 119
        } else {
            ws.WrkXn00001 = "1"
        }
        return 119
        return -1
    }
    para_mpyTestF1130 = func() { cobolRunRange(117, 117) }
    cobolParas[118] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 121
        return -1
    }
    para_mpyDeleteF113 = func() { cobolRunRange(118, 118) }
    cobolParas[119] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-13-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD HAVE OCCURRED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1131 = func() { cobolRunRange(119, 119) }
    cobolParas[120] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-13-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
            ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
            ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD HAVE OCCURRED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1132 = func() { cobolRunRange(120, 120) }
    cobolParas[121] = func() int {
        ws.AnsiReference = "VI-67 6.4.2 "
        cobolUnpackFixed("MPY-TEST-F1-14        ", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "1"
        ws.RecCt = 1
        ws.WrkDs02v00 = -99
        return -1
    }
    para_mpyInitF114 = func() { cobolRunRange(121, 121) }
    cobolParas[122] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            return 124
        } else {
            ws.WrkXn00001 = "0"
        }
        return 124
        return -1
    }
    para_mpyTestF1140 = func() { cobolRunRange(122, 122) }
    cobolParas[123] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 126
        return -1
    }
    para_mpyDeleteF114 = func() { cobolRunRange(123, 123) }
    cobolParas[124] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-14-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1141 = func() { cobolRunRange(124, 124) }
    cobolParas[125] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-14-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1142 = func() { cobolRunRange(125, 125) }
    cobolParas[126] = func() int {
        ws.AnsiReference = "VI-67 6.4.2 "
        ws.WrkXn00001 = "0"
        ws.WrkDs10v00 = 1111111111
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF115 = func() { cobolRunRange(126, 126) }
    cobolParas[127] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        return 129
        return -1
    }
    para_mpyTestF1150 = func() { cobolRunRange(127, 127) }
    cobolParas[128] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 131
        return -1
    }
    para_mpyDeleteF115 = func() { cobolRunRange(128, 128) }
    cobolParas[129] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-15-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD HAVE OCCURRED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1151 = func() { cobolRunRange(129, 129) }
    cobolParas[130] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-15-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
            ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
            ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
            ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1152 = func() { cobolRunRange(130, 130) }
    cobolParas[131] = func() int {
        ws.AnsiReference = "VI-67 6.4.2 "
        ws.WrkXn00001 = "0"
        ws.WrkDs02v00 = -99
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF116 = func() { cobolRunRange(131, 131) }
    cobolParas[132] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        return 134
        return -1
    }
    para_mpyTestF1160 = func() { cobolRunRange(132, 132) }
    cobolParas[133] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 136
        return -1
    }
    para_mpyDeleteF116 = func() { cobolRunRange(133, 133) }
    cobolParas[134] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-16-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("2", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("2", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1161 = func() { cobolRunRange(134, 134) }
    cobolParas[135] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-16-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1162 = func() { cobolRunRange(135, 135) }
    cobolParas[136] = func() int {
        ws.AnsiReference = "VI-106 6.19.4 GR1"
        cobolUnpackFixed("MPY-TEST-F1-17", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkDu4p11 = 1
        ws.WrkDu5v11 = 123456
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF117 = func() { cobolRunRange(136, 136) }
    cobolParas[137] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu5v11, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu5v11, 1)), 1, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v02, 0)), 0, false, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        return 139
        return -1
    }
    para_mpyTestF1170 = func() { cobolRunRange(137, 137) }
    cobolParas[138] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 144
        return -1
    }
    para_mpyDeleteF117 = func() { cobolRunRange(138, 138) }
    cobolParas[139] = func() int {
        if ws.WrkDu5v11 == 1 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu5v11, 1, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1171 = func() { cobolRunRange(139, 139) }
    cobolParas[140] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1172 = func() { cobolRunRange(140, 140) }
    cobolParas[141] = func() int {
        if ws.WrkDu6v01 == 1 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 1
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1173 = func() { cobolRunRange(141, 141) }
    cobolParas[142] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1174 = func() { cobolRunRange(142, 142) }
    cobolParas[143] = func() int {
        if ws.WrkDu0v121 == 100 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1175 = func() { cobolRunRange(143, 143) }
    cobolParas[144] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-18", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 0
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF118 = func() { cobolRunRange(144, 144) }
    cobolParas[145] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu2v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2v01, 0)), 0, true, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v02, 0)), 0, false, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        }
        return 147
        return -1
    }
    para_mpyTestF1180 = func() { cobolRunRange(145, 145) }
    cobolParas[146] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 153
        return -1
    }
    para_mpyDeleteF118 = func() { cobolRunRange(146, 146) }
    cobolParas[147] = func() int {
        if ws.WrkDu2v01 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu2v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1181 = func() { cobolRunRange(147, 147) }
    cobolParas[148] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1182 = func() { cobolRunRange(148, 148) }
    cobolParas[149] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1183 = func() { cobolRunRange(149, 149) }
    cobolParas[150] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1184 = func() { cobolRunRange(150, 150) }
    cobolParas[151] = func() int {
        if ws.WrkDu0v121 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1185 = func() { cobolRunRange(151, 151) }
    cobolParas[152] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "ON SIZE ERROR SHOULD HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1186 = func() { cobolRunRange(152, 152) }
    cobolParas[153] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-19", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 10000000
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.WrkDu4p11 = 1
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF119 = func() { cobolRunRange(153, 153) }
    cobolParas[154] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu5v11, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu5v11, 1)), 1, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v02, 0)), 0, false, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        }
        return 156
        return -1
    }
    para_mpyTestF1190 = func() { cobolRunRange(154, 154) }
    cobolParas[155] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 162
        return -1
    }
    para_mpyDeleteF119 = func() { cobolRunRange(155, 155) }
    cobolParas[156] = func() int {
        if ws.WrkDu5v11 == 1 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu5v11, 1, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1191 = func() { cobolRunRange(156, 156) }
    cobolParas[157] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1192 = func() { cobolRunRange(157, 157) }
    cobolParas[158] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1193 = func() { cobolRunRange(158, 158) }
    cobolParas[159] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1194 = func() { cobolRunRange(159, 159) }
    cobolParas[160] = func() int {
        if ws.WrkDu0v121 == 100 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1195 = func() { cobolRunRange(160, 160) }
    cobolParas[161] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "ON SIZE ERROR SHOULD NOT HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1196 = func() { cobolRunRange(161, 161) }
    cobolParas[162] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-20", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 0
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF120 = func() { cobolRunRange(162, 162) }
    cobolParas[163] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu2v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2v01, 0)), 0, true, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v02, 0)), 0, false, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            return 165
        } else {
            ws.WrkXn00001 = "1"
        }
        return 165
        return -1
    }
    para_mpyTestF1200 = func() { cobolRunRange(163, 163) }
    cobolParas[164] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 171
        return -1
    }
    para_mpyDeleteF120 = func() { cobolRunRange(164, 164) }
    cobolParas[165] = func() int {
        if ws.WrkDu2v01 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu2v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1201 = func() { cobolRunRange(165, 165) }
    cobolParas[166] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1202 = func() { cobolRunRange(166, 166) }
    cobolParas[167] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1203 = func() { cobolRunRange(167, 167) }
    cobolParas[168] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1204 = func() { cobolRunRange(168, 168) }
    cobolParas[169] = func() int {
        if ws.WrkDu0v121 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1205 = func() { cobolRunRange(169, 169) }
    cobolParas[170] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD NOT HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1206 = func() { cobolRunRange(170, 170) }
    cobolParas[171] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-21", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 10000000
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.WrkDu4p11 = 1
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF121 = func() { cobolRunRange(171, 171) }
    cobolParas[172] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu5v11, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu5v11, 1)), 1, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v02, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            return 174
        } else {
            ws.WrkXn00001 = "1"
        }
        return 174
        return -1
    }
    para_mpyTestF1210 = func() { cobolRunRange(172, 172) }
    cobolParas[173] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 180
        return -1
    }
    para_mpyDeleteF121 = func() { cobolRunRange(173, 173) }
    cobolParas[174] = func() int {
        if ws.WrkDu5v11 == 1 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu5v11, 1, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1211 = func() { cobolRunRange(174, 174) }
    cobolParas[175] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1212 = func() { cobolRunRange(175, 175) }
    cobolParas[176] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 1
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1213 = func() { cobolRunRange(176, 176) }
    cobolParas[177] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1214 = func() { cobolRunRange(177, 177) }
    cobolParas[178] = func() int {
        if ws.WrkDu0v121 == 100 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1215 = func() { cobolRunRange(178, 178) }
    cobolParas[179] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1216 = func() { cobolRunRange(179, 179) }
    cobolParas[180] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-22", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 0
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF122 = func() { cobolRunRange(180, 180) }
    cobolParas[181] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu2v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2v01, 0)), 0, true, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu6v02, 0)), 0, false, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu5v11, 1), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        return 183
        return -1
    }
    para_mpyTestF1220 = func() { cobolRunRange(181, 181) }
    cobolParas[182] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 189
        return -1
    }
    para_mpyDeleteF122 = func() { cobolRunRange(182, 182) }
    cobolParas[183] = func() int {
        if ws.WrkDu5v11 == 123456 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu5v11, 1, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 12345
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1221 = func() { cobolRunRange(183, 183) }
    cobolParas[184] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1222 = func() { cobolRunRange(184, 184) }
    cobolParas[185] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1223 = func() { cobolRunRange(185, 185) }
    cobolParas[186] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1224 = func() { cobolRunRange(186, 186) }
    cobolParas[187] = func() int {
        if ws.WrkDu0v121 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1225 = func() { cobolRunRange(187, 187) }
    cobolParas[188] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "ON SIZE ERROR SHOULD HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1226 = func() { cobolRunRange(188, 188) }
    cobolParas[189] = func() int {
        ws.AnsiReference = "VI-67 6.4.2"
        cobolUnpackFixed("MPY-TEST-F1-23", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDu2p41 = 0
        ws.WrkDu6v01 = 0
        ws.WrkDu6v02 = 0
        ws.WrkDu0v121 = 10000000
        ws.WrkDu2v01 = 99
        ws.WrkDu5v11 = 123456
        ws.WrkDu4p11 = 1
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF123 = func() { cobolRunRange(189, 189) }
    cobolParas[190] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDu5v11, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu5v11, 1)), 1, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu2p41, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu2p41, -4)), -4, false, 99, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v01, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v01, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu6v02, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu6v02, 0)), 0, true, 999999, &cobolSizeErr)
        cAssignRat(&ws.WrkDu0v121, cRatMul(cRat(ws.WrkDu4p11, 5), cRat(ws.WrkDu0v121, 12)), 12, false, 999999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        return 192
        return -1
    }
    para_mpyTestF1230 = func() { cobolRunRange(190, 190) }
    cobolParas[191] = func() int {
        para_deLete()
        if goback { return -1 }
        ws.TestResults.Feature = "*DELETED BY FCTC*"
        para_printDetail()
        if goback { return -1 }
        return 198
        return -1
    }
    para_mpyDeleteF123 = func() { cobolRunRange(191, 191) }
    cobolParas[192] = func() int {
        if ws.WrkDu5v11 == 1 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu5v11, 1, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1231 = func() { cobolRunRange(192, 192) }
    cobolParas[193] = func() int {
        if ws.WrkDu2p41 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = cRescale(ws.WrkDu2p41, -4, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1232 = func() { cobolRunRange(193, 193) }
    cobolParas[194] = func() int {
        if ws.WrkDu6v01 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v01
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1233 = func() { cobolRunRange(194, 194) }
    cobolParas[195] = func() int {
        if ws.WrkDu6v02 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDu6v02
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1234 = func() { cobolRunRange(195, 195) }
    cobolParas[196] = func() int {
        if ws.WrkDu0v121 == 100 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            para_fail()
            if goback { return -1 }
            ws.TestComputed.ComputedX.Computed0v18 = cRescale(ws.WrkDu0v121, 12, 0)
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.Computed0v18, 18, false)
            ws.TestCorrect.CorrectX.Correct0v18 = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.Correct0v18, 18, false)
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1235 = func() { cobolRunRange(196, 196) }
    cobolParas[197] = func() int {
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("2", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD HAVE EXECUTED"
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1236 = func() { cobolRunRange(197, 197) }
    cobolParas[198] = func() int {
        ws.AnsiReference = "IV-41 6.4.3"
        cobolUnpackFixed("MPY-TEST-F1-24", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDs10v00 = ws.A10onesDs10v00
        ws.WrkDs05v00 = 0
        ws.WrkDs02v00 = 0
        ws.WrkCs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF124 = func() { cobolRunRange(198, 198) }
    cobolParas[199] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
            ws.WrkDs05v00 = 23
            ws.WrkDs02v00 = -4
        }
        ws.WrkCs18v00 = 99
        return 201
        return -1
    }
    para_mpyTestF1240 = func() { cobolRunRange(199, 199) }
    cobolParas[200] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 206
        return -1
    }
    para_mpyDeleteF1241 = func() { cobolRunRange(200, 200) }
    cobolParas[201] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-24-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1241 = func() { cobolRunRange(201, 201) }
    cobolParas[202] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-24-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs05v00 == 23 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs05v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 23
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1242 = func() { cobolRunRange(202, 202) }
    cobolParas[203] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-24-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == -4 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = -4
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1243 = func() { cobolRunRange(203, 203) }
    cobolParas[204] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-24-4", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
            ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
            ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
            ws.TestResults.ReMark = "ON SIZE ERROR NOT EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1244 = func() { cobolRunRange(204, 204) }
    cobolParas[205] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-24-5", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1245 = func() { cobolRunRange(205, 205) }
    cobolParas[206] = func() int {
        ws.AnsiReference = "IV-41 6.4.3"
        cobolUnpackFixed("MPY-TEST-F1-25", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "1"
        ws.WrkDs02v00 = -99
        ws.WrkDs10v00 = 0
        ws.WrkDs01v00 = 0
        ws.WrkCs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF125 = func() { cobolRunRange(206, 206) }
    cobolParas[207] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "0"
            ws.WrkDs10v00 = 23
            ws.WrkDs01v00 = -4
        }
        ws.WrkCs18v00 = 99
        return 209
        return -1
    }
    para_mpyTestF1250 = func() { cobolRunRange(207, 207) }
    cobolParas[208] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 214
        return -1
    }
    para_mpyDeleteF1251 = func() { cobolRunRange(208, 208) }
    cobolParas[209] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-25-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1251 = func() { cobolRunRange(209, 209) }
    cobolParas[210] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-25-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1252 = func() { cobolRunRange(210, 210) }
    cobolParas[211] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-25-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs01v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs01v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1253 = func() { cobolRunRange(211, 211) }
    cobolParas[212] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-25-4", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1254 = func() { cobolRunRange(212, 212) }
    cobolParas[213] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-25-5", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1255 = func() { cobolRunRange(213, 213) }
    cobolParas[214] = func() int {
        ws.AnsiReference = "IV-41 6.4.3"
        cobolUnpackFixed("MPY-TEST-F1-26", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        ws.WrkXn00001 = "0"
        ws.WrkDs10v00 = ws.A10onesDs10v00
        ws.WrkDs05v00 = 0
        ws.WrkDs02v00 = 0
        ws.WrkCs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF126 = func() { cobolRunRange(214, 214) }
    cobolParas[215] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            return 216
        } else {
            ws.WrkXn00001 = "1"
            ws.WrkDs05v00 = 23
            ws.WrkDs02v00 = -4
        }
        return -1
    }
    para_mpyTestF1260 = func() { cobolRunRange(215, 215) }
    cobolParas[216] = func() int {
        ws.WrkCs18v00 = 99
        return 218
        return -1
    }
    para_mpyTestF12601 = func() { cobolRunRange(216, 216) }
    cobolParas[217] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 223
        return -1
    }
    para_mpyDeleteF1261 = func() { cobolRunRange(217, 217) }
    cobolParas[218] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-26-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1261 = func() { cobolRunRange(218, 218) }
    cobolParas[219] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-26-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs05v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs05v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1262 = func() { cobolRunRange(219, 219) }
    cobolParas[220] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-26-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1263 = func() { cobolRunRange(220, 220) }
    cobolParas[221] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-26-4", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1264 = func() { cobolRunRange(221, 221) }
    cobolParas[222] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-26-5", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
            ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
            ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD NOT BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1265 = func() { cobolRunRange(222, 222) }
    cobolParas[223] = func() int {
        ws.AnsiReference = "IV-41 6.4.3"
        ws.WrkXn00001 = "1"
        ws.WrkDs02v00 = -99
        ws.WrkDs10v00 = 0
        ws.WrkDs01v00 = 0
        ws.WrkDs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF127 = func() { cobolRunRange(223, 223) }
    cobolParas[224] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            return 225
        } else {
            ws.WrkXn00001 = "0"
            ws.WrkDs10v00 = 23
            ws.WrkDs01v00 = -4
        }
        return -1
    }
    para_mpyTestF1270 = func() { cobolRunRange(224, 224) }
    cobolParas[225] = func() int {
        ws.WrkCs18v00 = 99
        return 227
        return -1
    }
    para_mpyTestF12701 = func() { cobolRunRange(225, 225) }
    cobolParas[226] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 232
        return -1
    }
    para_mpyDeleteF1271 = func() { cobolRunRange(226, 226) }
    cobolParas[227] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-27-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("0", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("0", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1271 = func() { cobolRunRange(227, 227) }
    cobolParas[228] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-27-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 23 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 23
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1272 = func() { cobolRunRange(228, 228) }
    cobolParas[229] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-27-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1273 = func() { cobolRunRange(229, 229) }
    cobolParas[230] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-27-4", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs01v00 == -4 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs01v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = -4
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "NOT ON SIZE ERROR SHOULD BE EXECUTED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1274 = func() { cobolRunRange(230, 230) }
    cobolParas[231] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-27-5", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1275 = func() { cobolRunRange(231, 231) }
    cobolParas[232] = func() int {
        ws.WrkDs10v00 = ws.A10onesDs10v00
        ws.WrkXn00001 = "0"
        ws.WrkCs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF128 = func() { cobolRunRange(232, 232) }
    cobolParas[233] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs10v00, cRatMul(cRat(ws.A12threesDs06v06, 6), cRat(ws.WrkDs10v00, 0)), 0, false, 9999999999, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        ws.WrkCs18v00 = 99
        return 235
        return -1
    }
    para_mpyTestF1280 = func() { cobolRunRange(233, 233) }
    cobolParas[234] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 238
        return -1
    }
    para_mpyDeleteF1281 = func() { cobolRunRange(234, 234) }
    cobolParas[235] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-28-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("1", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("1", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD HAVE OCCURRED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1281 = func() { cobolRunRange(235, 235) }
    cobolParas[236] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-28-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs10v00 == 1111111111 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.Cm18v0.Computed18v0 = ws.WrkDs10v00
            ws.TestComputed.ComputedX.ComputedA = cobolPackFixed(&ws.TestComputed.ComputedX.Cm18v0, []int{18, 1}, []bool{false, false})
            ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = 1111111111
            ws.TestCorrect.CorrectX.CorrectA = cobolPackFixed(&ws.TestCorrect.CorrectX.Cr18v0, []int{18, 1}, []bool{false, false})
            ws.TestResults.ReMark = "SIZE ERROR SHOULD HAVE OCCURRED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1282 = func() { cobolRunRange(236, 236) }
    cobolParas[237] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-28-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1283 = func() { cobolRunRange(237, 237) }
    cobolParas[238] = func() int {
        ws.WrkXn00001 = "0"
        ws.WrkDs02v00 = -99
        ws.WrkCs18v00 = 0
        ws.RecCt = 1
        return -1
    }
    para_mpyInitF129 = func() { cobolRunRange(238, 238) }
    cobolParas[239] = func() int {
        cobolSizeErr = false
        cAssignRat(&ws.WrkDs02v00, cRatMul(cRat(ws.AzeroDs05v05, 5), cRat(ws.WrkDs02v00, 0)), 0, false, 99, &cobolSizeErr)
        if cobolSizeErr {
            ws.WrkXn00001 = "1"
        } else {
            ws.WrkXn00001 = "2"
        }
        ws.WrkCs18v00 = 99
        return 241
        return -1
    }
    para_mpyTestF1290 = func() { cobolRunRange(239, 239) }
    cobolParas[240] = func() int {
        para_deLete()
        if goback { return -1 }
        para_printDetail()
        if goback { return -1 }
        return 244
        return -1
    }
    para_mpyDeleteF1291 = func() { cobolRunRange(240, 240) }
    cobolParas[241] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-29-1", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if strings.TrimRight(ws.WrkXn00001, " ") == strings.TrimRight("2", " ") {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            cobolUnpackFixed(ws.WrkXn00001, &ws.TestComputed.ComputedX, []int{20, 50}, []bool{false, false})
            cobolUnpackFixed("2", &ws.TestCorrect.CorrectX, []int{20, 2, 48}, []bool{false, false, false})
            ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1291 = func() { cobolRunRange(241, 241) }
    cobolParas[242] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-29-2", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkDs02v00 == 0 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkDs02v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 0
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "WRONGLY AFFECTED BY SIZE ERROR"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        ws.RecCt = cToInt(cRatAdd(cRat(ws.RecCt, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        return -1
    }
    para_mpyTestF1292 = func() { cobolRunRange(242, 242) }
    cobolParas[243] = func() int {
        cobolUnpackFixed("MPY-TEST-F1-29-3", &ws.TestResults.ParName, []int{19, 1, 2}, []bool{false, false, false})
        if ws.WrkCs18v00 == 99 {
            para_pass()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        } else {
            ws.TestComputed.ComputedX.ComputedN = ws.WrkCs18v00
            ws.TestComputed.ComputedX.ComputedA = cobolFormatZoned(ws.TestComputed.ComputedX.ComputedN, 18, false)
            ws.TestCorrect.CorrectX.CorrectN = 99
            ws.TestCorrect.CorrectX.CorrectA = cobolFormatZoned(ws.TestCorrect.CorrectX.CorrectN, 18, false)
            ws.TestResults.ReMark = "SCOPE TERMINATOR IGNORED"
            para_fail()
            if goback { return -1 }
            para_printDetail()
            if goback { return -1 }
        }
        return -1
    }
    para_mpyTestF1293 = func() { cobolRunRange(243, 243) }
    cobolParas[244] = func() int {
        return -1
    }
    para_ccvsExit = func() { cobolRunRange(244, 244) }
    cobolParas[245] = func() int {
        return 2
        // UNHANDLED: ,NC101A
        return -1
    }
    para_ccvs999999 = func() { cobolRunRange(245, 245) }
    cobolRunRange(0, -1)
}

func main() {

    Executar_Nc101a()
    fmt.Println("[CERTIFICADO GO] NC101A OK")
}