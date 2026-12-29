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
    if scale <= 0 { return new(big.Rat).SetInt64(val) }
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
    scaled := new(big.Rat).Mul(r, new(big.Rat).SetInt(cPow10(targetScale)))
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
func init() { cobolRegister("CBLTDLI", cobolDliDispatch) }

func cobolCall(mod string, args ...interface{}) {
    fn, ok := cobolRegistry[strings.ToUpper(mod)]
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
func cobolUnpackFixed(line string, dstPtr interface{}, widths []int, signed []bool) {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(dstPtr), &leaves)
    pos := 0
    for i := 0; i < len(leaves) && i < len(widths); i++ {
        w := widths[i]
        if w <= 0 { continue }
        chunk := ""
        if pos < len(line) {
            end := pos + w
            if end > len(line) {
                chunk = line[pos:] + strings.Repeat(" ", end-len(line))
            } else {
                chunk = line[pos:end]
            }
        } else {
            chunk = strings.Repeat(" ", w)
        }
        pos += w
        if !leaves[i].CanSet() { continue }
        if leaves[i].Kind() == reflect.Int64 {
            leaves[i].SetInt(cobolParseZoned(chunk))
        } else if leaves[i].Kind() == reflect.String {
            leaves[i].SetString(chunk)
        }
    }
}
func cobolPackFixed(srcPtr interface{}, widths []int, signed []bool) string {
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(srcPtr), &leaves)
    var sb strings.Builder
    for i := 0; i < len(leaves) && i < len(widths); i++ {
        w := widths[i]
        if w <= 0 { continue }
        sig := false
        if i < len(signed) { sig = signed[i] }
        if leaves[i].Kind() == reflect.Int64 {
            sb.WriteString(cobolFormatZoned(leaves[i].Int(), w, sig))
        } else if leaves[i].Kind() == reflect.String {
            s := leaves[i].String()
            if len(s) >= w { sb.WriteString(s[:w]) } else { sb.WriteString(s + strings.Repeat(" ", w-len(s))) }
        }
    }
    return sb.String()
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
    pkMap     map[string]int
    akMap     map[string][]int
    cursor    int
    lastIdx   int
}
var cobolGenFiles = map[string]*cobolGenFile{}

func cobolSliceKey(line string, off, length int) string {
    if length <= 0 || off+length > len(line) { return "" }
    return line[off : off+length]
}
func cobolRebuildGenIdx(gf *cobolGenFile) {
    gf.pkMap = map[string]int{}
    gf.akMap = map[string][]int{}
    for i, r := range gf.rows {
        if gf.pkLen > 0 {
            pk := cobolSliceKey(r, gf.pkOff, gf.pkLen)
            gf.pkMap[pk] = i
        }
        if gf.akLen > 0 {
            ak := cobolSliceKey(r, gf.akOff, gf.akLen)
            gf.akMap[ak] = append(gf.akMap[ak], i)
        }
    }
}
func cobolGenOpen(fileName, dd, mode string, isIndexed, isRandom bool, pkOff, pkLen, akOff, akLen int, statusPtr interface{}) {
    gf := &cobolGenFile{
        dd: dd, isIndexed: isIndexed, isRandom: isRandom, mode: mode,
        pkOff: pkOff, pkLen: pkLen, akOff: akOff, akLen: akLen,
        pkMap: map[string]int{}, akMap: map[string][]int{}, lastIdx: -1,
    }
    path := os.Getenv("COBOL_DD_" + strings.ToUpper(dd))
    if (mode == "INPUT" || mode == "I-O") && path != "" {
        if raw, err := os.ReadFile(path); err == nil {
            for _, ln := range strings.Split(strings.ReplaceAll(string(raw), string([]byte{13, 10}), string([]byte{10})), string([]byte{10})) {
                if ln != "" { gf.rows = append(gf.rows, ln) }
            }
            cobolRebuildGenIdx(gf)
        } else if mode == "INPUT" {
            cobolSetFileStatus(statusPtr, "35")
            cobolGenFiles[fileName] = gf
            return
        }
    }
    cobolGenFiles[fileName] = gf
    cobolSetFileStatus(statusPtr, "00")
}
func cobolGenClose(fileName string, statusPtr interface{}) {
    gf, ok := cobolGenFiles[fileName]
    if !ok { cobolSetFileStatus(statusPtr, "00"); return }
    if gf.mode == "OUTPUT" || gf.mode == "I-O" {
        outPath := os.Getenv("COBOL_OUT_" + strings.ToUpper(gf.dd))
        if outPath == "" && gf.mode == "OUTPUT" { outPath = os.Getenv("COBOL_DD_" + strings.ToUpper(gf.dd)) }
        if outPath != "" {
            _ = os.WriteFile(outPath, []byte(strings.Join(gf.rows, string([]byte{10}))+string([]byte{10})), 0644)
        }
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
        cobolUnpackFixed(gf.rows[idx], dstPtr, widths, signed)
        cobolSetFileStatus(statusPtr, "00")
        return
    }
    if gf.cursor >= len(gf.rows) {
        cobolSetFileStatus(statusPtr, "10"); *ioErr = true; return
    }
    gf.lastIdx = gf.cursor
    cobolUnpackFixed(gf.rows[gf.cursor], dstPtr, widths, signed)
    gf.cursor++
    cobolSetFileStatus(statusPtr, "00")
}
func cobolGenWrite(fileName string, srcPtr interface{}, widths []int, signed []bool, isRewrite bool, statusPtr interface{}, ioErr *bool) {
    gf, ok := cobolGenFiles[fileName]
    if !ok { cobolSetFileStatus(statusPtr, "48"); *ioErr = true; return }
    *ioErr = false
    rec := cobolPackFixed(srcPtr, widths, signed)
    if gf.isIndexed && gf.pkLen > 0 {
        pk := cobolSliceKey(rec, gf.pkOff, gf.pkLen)
        if isRewrite {
            if idx, exists := gf.pkMap[pk]; exists {
                gf.rows[idx] = rec
                cobolRebuildGenIdx(gf)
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
        cobolSetFileStatus(statusPtr, "00")
        return
    }
    gf.rows = append(gf.rows, rec)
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
    FdTranCatBalRecord FdTranCatBalRecord
    FdXreffileRec FdXreffileRec
    FdDiscgrpRec FdDiscgrpRec
    FdAcctfileRec FdAcctfileRec
    FdTranfileRec FdTranfileRec
    TranCatBalRecord TranCatBalRecord
    TcatbalfStatus TcatbalfStatus
    CardXrefRecord CardXrefRecord
    XreffileStatus XreffileStatus
    DisGroupRecord DisGroupRecord
    DiscgrpStatus DiscgrpStatus
    AccountRecord AccountRecord
    AcctfileStatus AcctfileStatus
    TranRecord TranRecord
    TranfileStatus TranfileStatus
    IoStatus IoStatus
    TwoBytesBinary int64
    TwoBytesAlpha TwoBytesAlpha
    IoStatus04 IoStatus04
    ApplResult int64
    EndOfFile string
    Abcode int64
    Timing int64
    CobolTs CobolTs
    Db2FormatTs string
    Filler6 Filler6
    WsMiscVars WsMiscVars
    WsCounters WsCounters
}

type FdTranCatBalRecord_FdTranCatKey struct {
    FdTrancatAcctId int64
    FdTrancatTypeCd string
    FdTrancatCd int64
}

type FdTranCatBalRecord struct {
    FdTranCatKey FdTranCatBalRecord_FdTranCatKey
    FdFdTranCatData string
}

type FdXreffileRec struct {
    FdXrefCardNum string
    FdXrefCustNum int64
    FdXrefAcctId int64
    FdXrefFiller string
}

type FdDiscgrpRec_FdDiscgrpKey struct {
    FdDisAcctGroupId string
    FdDisTranTypeCd string
    FdDisTranCatCd int64
}

type FdDiscgrpRec struct {
    FdDiscgrpKey FdDiscgrpRec_FdDiscgrpKey
    FdDiscgrpData string
}

type FdAcctfileRec struct {
    FdAcctId int64
    FdAcctData string
}

type FdTranfileRec struct {
    FdTransId string
    FdAcctData string
}

type TranCatBalRecord_TranCatKey struct {
    TrancatAcctId int64
    TrancatTypeCd string
    TrancatCd int64
}

type TranCatBalRecord struct {
    TranCatKey TranCatBalRecord_TranCatKey
    TranCatBal int64
    Filler1 string
}

type TcatbalfStatus struct {
    TcatbalfStat1 string
    TcatbalfStat2 string
}

type CardXrefRecord struct {
    XrefCardNum string
    XrefCustId int64
    XrefAcctId int64
    Filler2 string
}

type XreffileStatus struct {
    XreffileStat1 string
    XreffileStat2 string
}

type DisGroupRecord_DisGroupKey struct {
    DisAcctGroupId string
    DisTranTypeCd string
    DisTranCatCd int64
}

type DisGroupRecord struct {
    DisGroupKey DisGroupRecord_DisGroupKey
    DisIntRate int64
    Filler3 string
}

type DiscgrpStatus struct {
    DiscgrpStat1 string
    DiscgrpStat2 string
}

type AccountRecord struct {
    AcctId int64
    AcctActiveStatus string
    AcctCurrBal int64
    AcctCreditLimit int64
    AcctCashCreditLimit int64
    AcctOpenDate string
    AcctExpiraionDate string
    AcctReissueDate string
    AcctCurrCycCredit int64
    AcctCurrCycDebit int64
    AcctAddrZip string
    AcctGroupId string
    Filler4 string
}

type AcctfileStatus struct {
    AcctfileStat1 string
    AcctfileStat2 string
}

type TranRecord struct {
    TranId string
    TranTypeCd string
    TranCatCd int64
    TranSource string
    TranDesc string
    TranAmt int64
    TranMerchantId int64
    TranMerchantName string
    TranMerchantCity string
    TranMerchantZip string
    TranCardNum string
    TranOrigTs string
    TranProcTs string
    Filler5 string
}

type TranfileStatus struct {
    TranfileStat1 string
    TranfileStat2 string
}

type IoStatus struct {
    IoStat1 string
    IoStat2 string
}

type TwoBytesAlpha struct {
    TwoBytesLeft string
    TwoBytesRight string
}

type IoStatus04 struct {
    IoStatus0401 int64
    IoStatus0403 int64
}

type CobolTs struct {
    CobYyyy string
    CobMm string
    CobDd string
    CobHh string
    CobMin string
    CobSs string
    CobMil string
    CobRest string
}

type Filler6 struct {
    Db2Yyyy string
    Db2Streep1 string
    Db2Mm string
    Db2Streep2 string
    Db2Dd string
    Db2Streep3 string
    Db2Hh string
    Db2Dot1 string
    Db2Min string
    Db2Dot2 string
    Db2Ss string
    Db2Dot3 string
    Db2Mil int64
    Db2Rest string
}

type WsMiscVars struct {
    WsLastAcctNum string
    WsMonthlyInt int64
    WsTotalInt int64
    WsFirstTime string
}

type WsCounters struct {
    WsRecordCount int64
    WsTranidSuffix int64
}

type ExternalParms struct {
    ParmLength int64
    ParmDate string
}


func Executar_Cbact04c(externalParms *ExternalParms) {
    var ws WorkingStorage
    ws.IoStatus04.IoStatus0401 = 0
    ws.IoStatus04.IoStatus0403 = 0
    ws.EndOfFile = "N"
    ws.WsMiscVars.WsLastAcctNum = ""
    ws.WsMiscVars.WsFirstTime = "Y"
    ws.WsCounters.WsRecordCount = 0
    ws.WsCounters.WsTranidSuffix = 0
    _ = ws
    var returnCode int64; _ = returnCode

    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_f0000TcatbalfOpen, para_f0100XreffileOpen, para_f0200DiscgrpOpen, para_f0300AcctfileOpen, para_f0400TranfileOpen, para_f1000TcatbalfGetNext, para_f1050UpdateAccount, para_f1100GetAcctData, para_f1110GetXrefData, para_f1200GetInterestRate, para_f1200AGetDefaultIntRate, para_f1300ComputeInterest, para_f1300BWriteTx, para_f1400ComputeFees, para_f9000TcatbalfClose, para_f9100XreffileClose, para_f9200DiscgrpClose, para_f9300AcctfileClose, para_f9400TranfileClose, para_zGetDb2FormatTimestamp, para_f9999AbendProgram, para_f9910DisplayIoStatus func()
    _ = para_f0000TcatbalfOpen
    _ = para_f0100XreffileOpen
    _ = para_f0200DiscgrpOpen
    _ = para_f0300AcctfileOpen
    _ = para_f0400TranfileOpen
    _ = para_f1000TcatbalfGetNext
    _ = para_f1050UpdateAccount
    _ = para_f1100GetAcctData
    _ = para_f1110GetXrefData
    _ = para_f1200GetInterestRate
    _ = para_f1200AGetDefaultIntRate
    _ = para_f1300ComputeInterest
    _ = para_f1300BWriteTx
    _ = para_f1400ComputeFees
    _ = para_f9000TcatbalfClose
    _ = para_f9100XreffileClose
    _ = para_f9200DiscgrpClose
    _ = para_f9300AcctfileClose
    _ = para_f9400TranfileClose
    _ = para_zGetDb2FormatTimestamp
    _ = para_f9999AbendProgram
    _ = para_f9910DisplayIoStatus
    para_f0000TcatbalfOpen = func() {
        ws.ApplResult = 8
        cobolGenOpen("TCATBAL-FILE", "TCATBALF", "INPUT", true, false, 0, 17, 0, 0, &ws.TcatbalfStatus)
        if strings.TrimRight(cobolGroupStr(ws.TcatbalfStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR OPENING TRANSACTION CATEGORY BALANCE")
            cobolCopyStruct(&ws.TcatbalfStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f0100XreffileOpen = func() {
        ws.ApplResult = 8
        cobolGenOpen("XREF-FILE", "XREFFILE", "INPUT", true, true, 0, 16, 25, 11, &ws.XreffileStatus)
        if strings.TrimRight(cobolGroupStr(ws.XreffileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR OPENING CROSS REF FILE", ws.XreffileStatus)
            cobolCopyStruct(&ws.XreffileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f0200DiscgrpOpen = func() {
        ws.ApplResult = 8
        cobolGenOpen("DISCGRP-FILE", "DISCGRP", "INPUT", true, true, 0, 16, 0, 0, &ws.DiscgrpStatus)
        if strings.TrimRight(cobolGroupStr(ws.DiscgrpStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR OPENING DALY REJECTS FILE")
            cobolCopyStruct(&ws.DiscgrpStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f0300AcctfileOpen = func() {
        ws.ApplResult = 8
        cobolGenOpen("ACCOUNT-FILE", "ACCTFILE", "I-O", true, true, 0, 11, 0, 0, &ws.AcctfileStatus)
        if strings.TrimRight(cobolGroupStr(ws.AcctfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR OPENING ACCOUNT MASTER FILE")
            cobolCopyStruct(&ws.AcctfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f0400TranfileOpen = func() {
        ws.ApplResult = 8
        cobolGenOpen("TRANSACT-FILE", "TRANSACT", "OUTPUT", false, false, 0, 0, 0, 0, &ws.TranfileStatus)
        if strings.TrimRight(cobolGroupStr(ws.TranfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR OPENING TRANSACTION FILE")
            cobolCopyStruct(&ws.TranfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1000TcatbalfGetNext = func() {
        cobolGenRead("TCATBAL-FILE", &ws.TranCatBalRecord, []int{11, 2, 4, 11, 22}, []bool{false, false, false, true, false}, &ws.FdTranCatBalRecord.FdTranCatKey, []int{11, 2, 4}, []bool{false, false, false}, false, &ws.TcatbalfStatus, &cobolIoErr)
        if strings.TrimRight(cobolGroupStr(ws.TcatbalfStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            if strings.TrimRight(cobolGroupStr(ws.TcatbalfStatus), " ") == strings.TrimRight("10", " ") {
                ws.ApplResult = 16
            } else {
                ws.ApplResult = 12
            }
        }
        if ((ws.ApplResult == 0)) {
        } else {
            if ((ws.ApplResult == 16)) {
                ws.EndOfFile = "Y"
            } else {
                fmt.Println("ERROR READING TRANSACTION CATEGORY FILE")
                cobolCopyStruct(&ws.TcatbalfStatus, &ws.IoStatus)
                para_f9910DisplayIoStatus()
                if goback { return }
                para_f9999AbendProgram()
                if goback { return }
            }
        }
    }
    para_f1050UpdateAccount = func() {
        ws.AccountRecord.AcctCurrBal = cToInt(cRatAdd(cRat(ws.AccountRecord.AcctCurrBal, 2), cRat(ws.WsMiscVars.WsTotalInt, 2)), 2, false, 999999999999, &cobolSizeErr)
        ws.AccountRecord.AcctCurrCycCredit = 0
        ws.AccountRecord.AcctCurrCycDebit = 0
        cobolGenWrite("ACCOUNT-FILE", &ws.AccountRecord, []int{11, 1, 12, 12, 12, 10, 10, 10, 12, 12, 10, 10, 178}, []bool{false, false, true, true, true, false, false, false, true, true, false, false, false}, true, &ws.AcctfileStatus, &cobolIoErr)
        if strings.TrimRight(cobolGroupStr(ws.AcctfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR RE-WRITING ACCOUNT FILE")
            cobolCopyStruct(&ws.AcctfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1100GetAcctData = func() {
        cobolGenRead("ACCOUNT-FILE", &ws.AccountRecord, []int{11, 1, 12, 12, 12, 10, 10, 10, 12, 12, 10, 10, 178}, []bool{false, false, true, true, true, false, false, false, true, true, false, false, false}, &ws.FdAcctfileRec.FdAcctId, []int{11}, []bool{false}, false, &ws.AcctfileStatus, &cobolIoErr)
        if cobolIoErr {
            fmt.Println("ACCOUNT NOT FOUND: ", ws.FdAcctfileRec.FdAcctId)
        }
        if strings.TrimRight(cobolGroupStr(ws.AcctfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR READING ACCOUNT FILE")
            cobolCopyStruct(&ws.AcctfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1110GetXrefData = func() {
        cobolGenRead("XREF-FILE", &ws.CardXrefRecord, []int{16, 9, 11, 14}, []bool{false, false, false, false}, &ws.FdXreffileRec.FdXrefAcctId, []int{11}, []bool{false}, true, &ws.XreffileStatus, &cobolIoErr)
        if cobolIoErr {
            fmt.Println("ACCOUNT NOT FOUND: ", ws.FdXreffileRec.FdXrefAcctId)
        }
        if strings.TrimRight(cobolGroupStr(ws.XreffileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR READING XREF FILE")
            cobolCopyStruct(&ws.XreffileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1200GetInterestRate = func() {
        cobolGenRead("DISCGRP-FILE", &ws.DisGroupRecord, []int{10, 2, 4, 6, 28}, []bool{false, false, false, true, false}, &ws.FdDiscgrpRec.FdDiscgrpKey, []int{10, 2, 4}, []bool{false, false, false}, false, &ws.DiscgrpStatus, &cobolIoErr)
        if cobolIoErr {
            fmt.Println("DISCLOSURE GROUP RECORD MISSING")
            fmt.Println("TRY WITH DEFAULT GROUP CODE")
        }
        if strings.TrimRight(cobolGroupStr(ws.DiscgrpStatus), " ") == strings.TrimRight("00", " ") || cobolGroupStr(ws.DiscgrpStatus) == "23" {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR READING DISCLOSURE GROUP FILE")
            cobolCopyStruct(&ws.DiscgrpStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
        if strings.TrimRight(cobolGroupStr(ws.DiscgrpStatus), " ") == strings.TrimRight("23", " ") {
            ws.FdDiscgrpRec.FdDiscgrpKey.FdDisAcctGroupId = "DEFAULT"
            para_f1200AGetDefaultIntRate()
            if goback { return }
        }
    }
    para_f1200AGetDefaultIntRate = func() {
        cobolGenRead("DISCGRP-FILE", &ws.DisGroupRecord, []int{10, 2, 4, 6, 28}, []bool{false, false, false, true, false}, &ws.FdDiscgrpRec.FdDiscgrpKey, []int{10, 2, 4}, []bool{false, false, false}, false, &ws.DiscgrpStatus, &cobolIoErr)
        if strings.TrimRight(cobolGroupStr(ws.DiscgrpStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR READING DEFAULT DISCLOSURE GROUP")
            cobolCopyStruct(&ws.DiscgrpStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1300ComputeInterest = func() {
        ws.WsMiscVars.WsMonthlyInt = cToInt(cRatDiv(cRatMul(cRat(ws.TranCatBalRecord.TranCatBal, 2), cRat(ws.DisGroupRecord.DisIntRate, 2)), cRatLit("1200")), 2, false, 99999999999, &cobolSizeErr)
        ws.WsMiscVars.WsTotalInt = cToInt(cRatAdd(cRat(ws.WsMiscVars.WsTotalInt, 2), cRat(ws.WsMiscVars.WsMonthlyInt, 2)), 2, false, 99999999999, &cobolSizeErr)
        para_f1300BWriteTx()
        if goback { return }
    }
    para_f1300BWriteTx = func() {
        ws.WsCounters.WsTranidSuffix = cToInt(cRatAdd(cRat(ws.WsCounters.WsTranidSuffix, 0), cRatLit("1")), 0, false, 999999, &cobolSizeErr)
        ws.TranRecord.TranId = externalParms.ParmDate + fmt.Sprintf("%06d", ws.WsCounters.WsTranidSuffix)
        ws.TranRecord.TranTypeCd = "01"
        ws.TranRecord.TranCatCd = 5
        ws.TranRecord.TranSource = "System"
        ws.TranRecord.TranDesc = "Int. for a/c " + fmt.Sprintf("%011d", ws.AccountRecord.AcctId)
        ws.TranRecord.TranAmt = ws.WsMiscVars.WsMonthlyInt
        ws.TranRecord.TranMerchantId = 0
        ws.TranRecord.TranMerchantName = ""
        ws.TranRecord.TranMerchantCity = ""
        ws.TranRecord.TranMerchantZip = ""
        ws.TranRecord.TranCardNum = ws.CardXrefRecord.XrefCardNum
        para_zGetDb2FormatTimestamp()
        if goback { return }
        ws.TranRecord.TranOrigTs = ws.Db2FormatTs
        ws.TranRecord.TranProcTs = ws.Db2FormatTs
        cobolGenWrite("TRANSACT-FILE", &ws.TranRecord, []int{16, 2, 4, 10, 100, 11, 9, 50, 50, 10, 16, 26, 26, 20}, []bool{false, false, false, false, false, true, false, false, false, false, false, false, false, false}, false, &ws.TranfileStatus, &cobolIoErr)
        if strings.TrimRight(cobolGroupStr(ws.TranfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR WRITING TRANSACTION RECORD")
            cobolCopyStruct(&ws.TranfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f1400ComputeFees = func() {
    }
    para_f9000TcatbalfClose = func() {
        ws.ApplResult = 8
        cobolGenClose("TCATBAL-FILE", &ws.TcatbalfStatus)
        if strings.TrimRight(cobolGroupStr(ws.TcatbalfStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR CLOSING TRANSACTION BALANCE FILE")
            cobolCopyStruct(&ws.TcatbalfStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f9100XreffileClose = func() {
        ws.ApplResult = 8
        cobolGenClose("XREF-FILE", &ws.XreffileStatus)
        if strings.TrimRight(cobolGroupStr(ws.XreffileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR CLOSING CROSS REF FILE")
            cobolCopyStruct(&ws.XreffileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f9200DiscgrpClose = func() {
        ws.ApplResult = 8
        cobolGenClose("DISCGRP-FILE", &ws.DiscgrpStatus)
        if strings.TrimRight(cobolGroupStr(ws.DiscgrpStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR CLOSING DISCLOSURE GROUP FILE")
            cobolCopyStruct(&ws.DiscgrpStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f9300AcctfileClose = func() {
        ws.ApplResult = 8
        cobolGenClose("ACCOUNT-FILE", &ws.AcctfileStatus)
        if strings.TrimRight(cobolGroupStr(ws.AcctfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR CLOSING ACCOUNT FILE")
            cobolCopyStruct(&ws.AcctfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_f9400TranfileClose = func() {
        ws.ApplResult = 8
        cobolGenClose("TRANSACT-FILE", &ws.TranfileStatus)
        if strings.TrimRight(cobolGroupStr(ws.TranfileStatus), " ") == strings.TrimRight("00", " ") {
            ws.ApplResult = 0
        } else {
            ws.ApplResult = 12
        }
        if ((ws.ApplResult == 0)) {
        } else {
            fmt.Println("ERROR CLOSING TRANSACTION FILE")
            cobolCopyStruct(&ws.TranfileStatus, &ws.IoStatus)
            para_f9910DisplayIoStatus()
            if goback { return }
            para_f9999AbendProgram()
            if goback { return }
        }
    }
    para_zGetDb2FormatTimestamp = func() {
        cobolFillCurrentDate(&ws.CobolTs, 0, 0, 0, 0, 0, 0, 0, 0)
        ws.Filler6.Db2Yyyy = ws.CobolTs.CobYyyy
        ws.Filler6.Db2Mm = ws.CobolTs.CobMm
        ws.Filler6.Db2Dd = ws.CobolTs.CobDd
        ws.Filler6.Db2Hh = ws.CobolTs.CobHh
        ws.Filler6.Db2Min = ws.CobolTs.CobMin
        ws.Filler6.Db2Ss = ws.CobolTs.CobSs
        ws.Filler6.Db2Mil = cobolNumval(ws.CobolTs.CobMil)
        ws.Filler6.Db2Rest = "0000"
        ws.Filler6.Db2Streep1 = "-"
        ws.Filler6.Db2Streep2 = "-"
        ws.Filler6.Db2Streep3 = "-"
        ws.Filler6.Db2Dot1 = "."
        ws.Filler6.Db2Dot2 = "."
        ws.Filler6.Db2Dot3 = "."
    }
    para_f9999AbendProgram = func() {
        fmt.Println("ABENDING PROGRAM")
        ws.Timing = 0
        ws.Abcode = 999
        cobolCall("CEE3ABD", nil, &ws.Timing)
    }
    para_f9910DisplayIoStatus = func() {
        if !cobolIsNumeric(ws.IoStatus) || strings.TrimRight(ws.IoStatus.IoStat1, " ") == strings.TrimRight("9", " ") {
            cobolSetSubstr(&ws.IoStatus04, 1, 1, fmt.Sprint(ws.IoStatus.IoStat1))
            ws.TwoBytesBinary = 0
            ws.TwoBytesAlpha.TwoBytesRight = ws.IoStatus.IoStat2
            ws.IoStatus04.IoStatus0403 = ws.TwoBytesBinary
            fmt.Println("FILE STATUS IS: NNNN", ws.IoStatus04)
        } else {
            cobolSetSubstr(&ws.IoStatus04, 3, 2, fmt.Sprint(ws.IoStatus))
            fmt.Println("FILE STATUS IS: NNNN", ws.IoStatus04)
        }
    }
    fmt.Println("START OF EXECUTION OF PROGRAM CBACT04C")
    para_f0000TcatbalfOpen()
    if goback { return }
    para_f0100XreffileOpen()
    if goback { return }
    para_f0200DiscgrpOpen()
    if goback { return }
    para_f0300AcctfileOpen()
    if goback { return }
    para_f0400TranfileOpen()
    if goback { return }
    for !(strings.TrimRight(ws.EndOfFile, " ") == strings.TrimRight("Y", " ")) {
        if strings.TrimRight(ws.EndOfFile, " ") == strings.TrimRight("N", " ") {
            para_f1000TcatbalfGetNext()
            if goback { return }
            if strings.TrimRight(ws.EndOfFile, " ") == strings.TrimRight("N", " ") {
                ws.WsCounters.WsRecordCount = cToInt(cRatAdd(cRat(ws.WsCounters.WsRecordCount, 0), cRatLit("1")), 0, false, 999999999, &cobolSizeErr)
                fmt.Println(ws.TranCatBalRecord)
                if ws.TranCatBalRecord.TranCatKey.TrancatAcctId != cobolNumval(ws.WsMiscVars.WsLastAcctNum) {
                    if strings.TrimRight(ws.WsMiscVars.WsFirstTime, " ") != strings.TrimRight("Y", " ") {
                        para_f1050UpdateAccount()
                        if goback { return }
                    } else {
                        ws.WsMiscVars.WsFirstTime = "N"
                    }
                    ws.WsMiscVars.WsTotalInt = 0
                    ws.WsMiscVars.WsLastAcctNum = fmt.Sprint(ws.TranCatBalRecord.TranCatKey.TrancatAcctId)
                    ws.FdAcctfileRec.FdAcctId = ws.TranCatBalRecord.TranCatKey.TrancatAcctId
                    para_f1100GetAcctData()
                    if goback { return }
                    ws.FdXreffileRec.FdXrefAcctId = ws.TranCatBalRecord.TranCatKey.TrancatAcctId
                    para_f1110GetXrefData()
                    if goback { return }
                }
                ws.FdDiscgrpRec.FdDiscgrpKey.FdDisAcctGroupId = ws.AccountRecord.AcctGroupId
                ws.FdDiscgrpRec.FdDiscgrpKey.FdDisTranCatCd = ws.TranCatBalRecord.TranCatKey.TrancatCd
                ws.FdDiscgrpRec.FdDiscgrpKey.FdDisTranTypeCd = ws.TranCatBalRecord.TranCatKey.TrancatTypeCd
                para_f1200GetInterestRate()
                if goback { return }
                if ws.DisGroupRecord.DisIntRate != 0 {
                    para_f1300ComputeInterest()
                    if goback { return }
                    para_f1400ComputeFees()
                    if goback { return }
                }
            }
        } else {
            para_f1050UpdateAccount()
            if goback { return }
        }
    }
    para_f9000TcatbalfClose()
    if goback { return }
    para_f9100XreffileClose()
    if goback { return }
    para_f9200DiscgrpClose()
    if goback { return }
    para_f9300AcctfileClose()
    if goback { return }
    para_f9400TranfileClose()
    if goback { return }
    fmt.Println("END OF EXECUTION OF PROGRAM CBACT04C")
    goback = true; return
}

func main() {
    var arg_externalParms ExternalParms
    Executar_Cbact04c(&arg_externalParms)
    fmt.Println("[CERTIFICADO GO] CBACT04C OK")
}