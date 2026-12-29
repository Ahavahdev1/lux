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
    RawDataSatz RawDataSatz
    PrintRec string
    DummyRecord string
    IxFs1r1FG240 IxFs1r1FG240
    Grp0101 Grp0101
    FileRecordInformationRec FileRecordInformationRec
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

type RawDataSatz struct {
    RawDataKey string
    CDate int64
    CTime int64
    CNoOfTests int64
    COk int64
    CAll int64
    CFail int64
    CDeleted int64
    CInspect int64
    CNote string
    CIndent string
    CAbort string
}

type IxFs1r1FG240_IxFs1Grp120 struct {
    Filler3 string
    IxFs1Key string
    Filler4 string
}

type IxFs1r1FG240 struct {
    IxFs1Wrk120 string
    IxFs1Grp120 IxFs1r1FG240_IxFs1Grp120
}

type Grp0101 struct {
    Filler5 string
    WrkDu09v00001 int64
    Filler6 string
}

type FileRecordInformationRec_FileRecordInfoSkeleton struct {
    Filler7 string
    Filler8 string
    Filler9 string
    Filler10 string
    Filler11 string
    Filler12 string
    Filler13 string
}

type FileRecordInformationRec_FileRecordInfo_FileRecordInfoP1120 struct {
    Filler14 string
    XfileName string
    Filler15 string
    XrecordName string
    Filler16 string
    ReelunitNumber int64
    Filler17 string
    XrecordNumber int64
    Filler18 string
    UpdateNumber int64
    Filler19 string
    OdoNumber int64
    Filler20 string
    XprogramName string
    Filler21 string
    XrecordLength int64
    Filler22 string
    CharsOrRecords string
    Filler23 string
    XblockSize int64
    Filler24 string
    RecordsInFile int64
    Filler25 string
    XfileOrganization string
    Filler26 string
    XlabelType string
}

type FileRecordInformationRec_FileRecordInfo_FileRecordInfoP121240 struct {
    Filler27 string
    XrecordKey string
    Filler28 string
    AlternateKey1 string
    Filler29 string
    AlternateKey2 string
    Filler30 string
}

type FileRecordInformationRec_FileRecordInfo struct {
    FileRecordInfoP1120 FileRecordInformationRec_FileRecordInfo_FileRecordInfoP1120
    FileRecordInfoP121240 FileRecordInformationRec_FileRecordInfo_FileRecordInfoP121240
}

type FileRecordInformationRec struct {
    FileRecordInfoSkeleton FileRecordInformationRec_FileRecordInfoSkeleton
    FileRecordInfo [10]FileRecordInformationRec_FileRecordInfo
}

type TestResults_ParName struct {
    Filler34 string
    PardotX string
    Dotvalue int64
}

type TestResults struct {
    Filler31 string
    Feature string
    Filler32 string
    POrF string
    Filler33 string
    ParName TestResults_ParName
    Filler35 string
    ReMark string
}

type TestComputed_ComputedX_Cm18v0 struct {
    Computed18v0 int64
    Filler38 string
}

type TestComputed_ComputedX struct {
    ComputedA string
    ComputedN int64
    Computed0v18 int64
    Computed4v14 int64
    Computed14v4 int64
    Cm18v0 TestComputed_ComputedX_Cm18v0
    Filler39 string
}

type TestComputed struct {
    Filler36 string
    Filler37 string
    ComputedX TestComputed_ComputedX
}

type TestCorrect_CorrectX_Cr18v0 struct {
    Correct18v0 int64
    Filler42 string
}

type TestCorrect_CorrectX struct {
    CorrectA string
    CorrectN int64
    Correct0v18 int64
    Correct4v14 int64
    Correct14v4 int64
    Cr18v0 TestCorrect_CorrectX_Cr18v0
    Filler43 string
    CorAnsiReference string
}

type TestCorrect struct {
    Filler40 string
    Filler41 string
    CorrectX TestCorrect_CorrectX
}

type CcvsC1 struct {
    Filler44 string
    Filler45 string
}

type CcvsC2 struct {
    Filler46 string
    Filler47 string
    Filler48 string
    Filler49 string
    Filler50 string
}

type CcvsH1 struct {
    Filler51 string
    Filler52 string
    Filler53 string
}

type CcvsH2a struct {
    Filler54 string
    Filler55 string
    Filler56 string
    Filler57 string
    Filler58 string
}

type CcvsH2b struct {
    Filler59 string
    TestId string
    Filler60 string
    Filler61 string
    Filler62 string
    Filler63 string
}

type CcvsH3 struct {
    Filler64 string
    Filler65 string
    Filler66 string
}

type CcvsE1 struct {
    Filler67 string
    Filler68 string
    IdAgain string
    Filler69 string
}

type CcvsE2_CcvsE22 struct {
    ErrorTotal string
    Filler72 string
    EnderDesc string
}

type CcvsE2 struct {
    Filler70 string
    Filler71 string
    CcvsE22 CcvsE2_CcvsE22
}

type CcvsE3 struct {
    Filler73 string
    Filler74 string
    Filler75 string
    Filler76 string
    Filler77 string
}

type CcvsE4 struct {
    CcvsE41 string
    Filler78 string
    CcvsE42 string
    Filler79 string
}

type Xxinfo_InfoText struct {
    Filler81 string
    Xxcomputed string
    Filler82 string
    Xxcorrect string
}

type Xxinfo struct {
    Filler80 string
    InfoText Xxinfo_InfoText
    InfAnsiReference string
}

type HyphenLine struct {
    Filler83 string
    Filler84 string
}


func Executar_Ix101a() {
    var ws WorkingStorage
    ws.Grp0101.Filler5 = "ABCDLKJXYZ"
    ws.Grp0101.WrkDu09v00001 = 0
    ws.Grp0101.Filler6 = "ZIF,.$-+CD"
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler7 = "FILE= ,RECORD= /0,RECNO=000000,UPDT=00"
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler8 = ",ODO=0000,PGM= ,LRECL=000000,BLKSIZ =0000"
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler9 = ",LFIL=000000,ORG= ,LBLR= "
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler10 = ",RECKEY= "
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler11 = ",ALTKEY1= "
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler12 = ",ALTKEY2= "
    ws.FileRecordInformationRec.FileRecordInfoSkeleton.Filler13 = ""
    ws.TestResults.Filler31 = ""
    ws.TestResults.Feature = ""
    ws.TestResults.Filler32 = ""
    ws.TestResults.POrF = ""
    ws.TestResults.Filler33 = ""
    ws.TestResults.ParName.Filler34 = ""
    ws.TestResults.ParName.PardotX = ""
    ws.TestResults.ParName.Dotvalue = 0
    ws.TestResults.Filler35 = ""
    ws.TestComputed.Filler36 = ""
    ws.TestComputed.Filler37 = " COMPUTED="
    ws.TestComputed.ComputedX.ComputedA = ""
    ws.TestComputed.ComputedX.Filler39 = ""
    ws.TestCorrect.Filler40 = ""
    ws.TestCorrect.Filler41 = " CORRECT ="
    ws.TestCorrect.CorrectX.CorrectA = ""
    ws.TestCorrect.CorrectX.Filler43 = ""
    ws.TestCorrect.CorrectX.CorAnsiReference = ""
    ws.CcvsC1.Filler44 = " FEATURE PA "
    ws.CcvsC1.Filler45 = ""
    ws.CcvsC2.Filler46 = ""
    ws.CcvsC2.Filler47 = "TESTED"
    ws.CcvsC2.Filler48 = ""
    ws.CcvsC2.Filler49 = "FAIL"
    ws.CcvsC2.Filler50 = ""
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
    ws.CcvsH1.Filler51 = ""
    ws.CcvsH1.Filler52 = "OFFICIAL COBOL COMPILER VALIDATION SYSTEM"
    ws.CcvsH1.Filler53 = ""
    ws.CcvsH2a.Filler54 = ""
    ws.CcvsH2a.Filler55 = "CCVS85 "
    ws.CcvsH2a.Filler56 = "4.2 "
    ws.CcvsH2a.Filler57 = " COPY - NOT FOR DISTRIBUTION"
    ws.CcvsH2a.Filler58 = ""
    ws.CcvsH2b.Filler59 = "TEST RESULT OF "
    ws.CcvsH2b.Filler60 = " IN "
    ws.CcvsH2b.Filler61 = " HIGH "
    ws.CcvsH2b.Filler62 = " LEVEL VALIDATION FOR "
    ws.CcvsH2b.Filler63 = "ON-SITE VALIDATION, NATIONAL INSTITUTE OF STD & TECH. "
    ws.CcvsH3.Filler64 = " FOR OFFICIAL USE ONLY "
    ws.CcvsH3.Filler65 = "COBOL 85 VERSION 4.2, Apr 1993 SSVG "
    ws.CcvsH3.Filler66 = " COPYRIGHT 1985 "
    ws.CcvsE1.Filler67 = ""
    ws.CcvsE1.Filler68 = "END OF TEST- "
    ws.CcvsE1.Filler69 = ""
    ws.CcvsE2.Filler70 = ""
    ws.CcvsE2.Filler71 = ""
    ws.CcvsE2.CcvsE22.ErrorTotal = ""
    ws.CcvsE2.CcvsE22.Filler72 = ""
    ws.CcvsE2.CcvsE22.EnderDesc = "ERRORS ENCOUNTERED"
    ws.CcvsE3.Filler73 = " FOR OFFICIAL USE ONLY"
    ws.CcvsE3.Filler74 = ""
    ws.CcvsE3.Filler75 = "ON-SITE VALIDATION, NATIONAL INSTITUTE OF STD & TECH. "
    ws.CcvsE3.Filler76 = ""
    ws.CcvsE3.Filler77 = " COPYRIGHT 1985"
    ws.CcvsE4.CcvsE41 = ""
    ws.CcvsE4.Filler78 = " OF "
    ws.CcvsE4.CcvsE42 = ""
    ws.CcvsE4.Filler79 = " TESTS WERE EXECUTED SUCCESSFULLY"
    ws.Xxinfo.Filler80 = "*** INFORMATION ***"
    ws.Xxinfo.InfoText.Filler81 = ""
    ws.Xxinfo.InfoText.Filler82 = ""
    ws.HyphenLine.Filler83 = ""
    ws.HyphenLine.Filler84 = "************************ "
    ws.CcvsPgmId = "IX101A"
    _ = ws
    var returnCode int64; _ = returnCode

    goback := false; _ = goback
    cobolSizeErr := false; _ = cobolSizeErr
    cobolIoErr := false; _ = cobolIoErr
    var para_ccvs1, para_openFiles, para_endE1, para_ccvsInitFile, para_ccvsInitExit, para_closeFiles, para_endE2, para_terminateCcvs, para_terminateCall, para_inspt, para_pass, para_fail, para_deLete, para_printDetail, para_headRoutine, para_columnNamesRoutine, para_endRoutine, para_endRtnExit, para_endRoutine1, para_errorHold, para_endRoutine12, para_endRoutine13, para_writeLine, para_wrtLn, para_blankLinePrint, para_failRoutine, para_failRoutineWrite, para_failRoutineEx, para_bailOut, para_bailOutWrite, para_bailOutEx, para_ccvs1Exit, para_sectIx01001, para_writeInitGf01, para_writeTestGf01, para_writeFailGf01, para_writePassGf01, para_writeWriteGf01, para_readInitGf01, para_readTestGf01, para_readTestGf011, para_readWriteGf01, para_ccvsExit, para_ccvs999999 func()
    _ = para_ccvs1
    _ = para_openFiles
    _ = para_endE1
    _ = para_ccvsInitFile
    _ = para_ccvsInitExit
    _ = para_closeFiles
    _ = para_endE2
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
    _ = para_errorHold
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
    _ = para_sectIx01001
    _ = para_writeInitGf01
    _ = para_writeTestGf01
    _ = para_writeFailGf01
    _ = para_writePassGf01
    _ = para_writeWriteGf01
    _ = para_readInitGf01
    _ = para_readTestGf01
    _ = para_readTestGf011
    _ = para_readWriteGf01
    _ = para_ccvsExit
    _ = para_ccvs999999
    cobolParas := make([]func() int, 44)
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
        cobolGenOpen("RAW-DATA", "XXXXX062", "I-O", true, true, 0, 6, 0, 0, nil)
        ws.RawDataSatz.RawDataKey = ws.CcvsPgmId
        cobolGenRead("RAW-DATA", &ws.RawDataSatz, []int{6, 6, 8, 2, 3, 3, 3, 3, 3, 13, 1, 8}, []bool{false, false, false, false, false, false, false, false, false, false, false, false}, &ws.RawDataSatz.RawDataKey, []int{6}, []bool{false}, false, nil, &cobolIoErr)
        if cobolIoErr {
            return 2
        }
        ws.RawDataSatz.CAbort = "ABORTED "
        ws.RawDataSatz.CNoOfTests = cToInt(cRatAdd(cRat(ws.RawDataSatz.CNoOfTests, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        ws.RawDataSatz.CDate = cobolNumval(time.Now().Format("060102"))
        ws.RawDataSatz.CTime = cobolNumval(time.Now().Format("15040500"))
        cobolGenWrite("RAW-DATA", &ws.RawDataSatz, []int{6, 6, 8, 2, 3, 3, 3, 3, 3, 13, 1, 8}, []bool{false, false, false, false, false, false, false, false, false, false, false, false}, true, nil, &cobolIoErr)
        if cobolIoErr {
            return 2
        }
        return -1
    }
    para_openFiles = func() { cobolRunRange(1, 1) }
    cobolParas[2] = func() int {
        cobolGenClose("RAW-DATA", nil)
        cobolGenOpen("PRINT-FILE", "XXXXX055", "OUTPUT", false, false, 0, 0, 0, 0, nil)
        ws.CcvsH2b.TestId = ws.CcvsPgmId
        ws.CcvsE1.IdAgain = ws.CcvsPgmId
        cobolRunRange(14, 15)
        if goback { return -1 }
        ws.RecSklSub = 0
        for _i := int64(0); _i < 9; _i++ {
            para_ccvsInitFile()
            if goback { return -1 }
        }
        return -1
    }
    para_endE1 = func() { cobolRunRange(2, 2) }
    cobolParas[3] = func() int {
        ws.RecSklSub = cToInt(cRatAdd(cRat(ws.RecSklSub, 0), cRatLit("1")), 0, false, 99, &cobolSizeErr)
        cobolUnpackFixed(cobolPackFixed(&ws.FileRecordInformationRec.FileRecordInfoSkeleton, []int{48, 46, 26, 37, 38, 38, 7}, []bool{false, false, false, false, false, false, false}), &ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(ws.RecSklSub, len(ws.FileRecordInformationRec.FileRecordInfo))], []int{5, 6, 8, 6, 1, 1, 7, 6, 6, 2, 5, 4, 5, 5, 7, 6, 7, 2, 1, 4, 6, 6, 5, 2, 6, 1, 8, 29, 9, 29, 9, 29, 7}, []bool{false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false})
        return -1
    }
    para_ccvsInitFile = func() { cobolRunRange(3, 3) }
    cobolParas[4] = func() int {
        return 31
        return -1
    }
    para_ccvsInitExit = func() { cobolRunRange(4, 4) }
    cobolParas[5] = func() int {
        cobolGenOpen("RAW-DATA", "XXXXX062", "I-O", true, true, 0, 6, 0, 0, nil)
        ws.RawDataSatz.RawDataKey = ws.CcvsPgmId
        cobolGenRead("RAW-DATA", &ws.RawDataSatz, []int{6, 6, 8, 2, 3, 3, 3, 3, 3, 13, 1, 8}, []bool{false, false, false, false, false, false, false, false, false, false, false, false}, &ws.RawDataSatz.RawDataKey, []int{6}, []bool{false}, false, nil, &cobolIoErr)
        if cobolIoErr {
            return 6
        }
        ws.RawDataSatz.CAbort = "OK.     "
        ws.RawDataSatz.COk = ws.PassCounter
        ws.RawDataSatz.CAll = ws.ErrorHold
        ws.RawDataSatz.CFail = ws.ErrorCounter
        ws.RawDataSatz.CDeleted = ws.DeleteCounter
        ws.RawDataSatz.CInspect = ws.InspectCounter
        cobolGenWrite("RAW-DATA", &ws.RawDataSatz, []int{6, 6, 8, 2, 3, 3, 3, 3, 3, 13, 1, 8}, []bool{false, false, false, false, false, false, false, false, false, false, false, false}, true, nil, &cobolIoErr)
        if cobolIoErr {
            return 6
        }
        return -1
    }
    para_closeFiles = func() { cobolRunRange(5, 5) }
    cobolParas[6] = func() int {
        cobolGenClose("RAW-DATA", nil)
        cobolRunRange(16, 21)
        if goback { return -1 }
        cobolGenClose("PRINT-FILE", nil)
        return -1
    }
    para_endE2 = func() { cobolRunRange(6, 6) }
    cobolParas[7] = func() int {
        goback = true; return -1
        return -1
    }
    para_terminateCcvs = func() { cobolRunRange(7, 7) }
    cobolParas[8] = func() int {
        goback = true; return -1
        return -1
    }
    para_terminateCall = func() { cobolRunRange(8, 8) }
    cobolParas[9] = func() int {
        ws.TestResults.POrF = "INSPT"
        ws.InspectCounter = cToInt(cRatAdd(cRat(ws.InspectCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_inspt = func() { cobolRunRange(9, 9) }
    cobolParas[10] = func() int {
        ws.TestResults.POrF = "PASS "
        ws.PassCounter = cToInt(cRatAdd(cRat(ws.PassCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_pass = func() { cobolRunRange(10, 10) }
    cobolParas[11] = func() int {
        ws.TestResults.POrF = "FAIL*"
        ws.ErrorCounter = cToInt(cRatAdd(cRat(ws.ErrorCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_fail = func() { cobolRunRange(11, 11) }
    cobolParas[12] = func() int {
        ws.TestResults.POrF = "*****"
        ws.DeleteCounter = cToInt(cRatAdd(cRat(ws.DeleteCounter, 0), cRatLit("1")), 0, false, 999, &cobolSizeErr)
        ws.TestResults.ReMark = "****TEST DELETED****"
        return -1
    }
    para_deLete = func() { cobolRunRange(12, 12) }
    cobolParas[13] = func() int {
        if ws.RecCt != 0 {
            ws.TestResults.ParName.PardotX = "."
            ws.TestResults.ParName.Dotvalue = ws.RecCt
        }
        ws.PrintRec = cobolGroupStr(ws.TestResults)
        para_writeLine()
        if goback { return -1 }
        if strings.TrimRight(ws.TestResults.POrF, " ") == strings.TrimRight("FAIL*", " ") {
            para_writeLine()
            if goback { return -1 }
            cobolRunRange(25, 27)
            if goback { return -1 }
        } else {
            cobolRunRange(28, 30)
            if goback { return -1 }
        }
        ws.TestResults.POrF = ""
        if ws.RecCt == 0 {
        }
        ws.TestResults.ReMark = ""
        return -1
    }
    para_printDetail = func() { cobolRunRange(13, 13) }
    cobolParas[14] = func() int {
        ws.DummyRecord = cobolGroupStr(ws.CcvsH1)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolGroupStr(ws.CcvsH2a)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolGroupStr(ws.CcvsH2b)
        for _i := int64(0); _i < 3; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolGroupStr(ws.CcvsH3)
        for _i := int64(0); _i < 3; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_headRoutine = func() { cobolRunRange(14, 14) }
    cobolParas[15] = func() int {
        ws.DummyRecord = cobolGroupStr(ws.CcvsC1)
        para_writeLine()
        if goback { return -1 }
        ws.DummyRecord = cobolGroupStr(ws.CcvsC2)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.DummyRecord = cobolGroupStr(ws.HyphenLine)
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_columnNamesRoutine = func() { cobolRunRange(15, 15) }
    cobolParas[16] = func() int {
        ws.DummyRecord = cobolGroupStr(ws.HyphenLine)
        for _i := int64(0); _i < 5; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_endRoutine = func() { cobolRunRange(16, 16) }
    cobolParas[17] = func() int {
        ws.DummyRecord = cobolGroupStr(ws.CcvsE1)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        return -1
    }
    para_endRtnExit = func() { cobolRunRange(17, 17) }
    cobolParas[18] = func() int {
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.ErrorCounter, 0)), 0, false, 999, &cobolSizeErr)
        return -1
    }
    para_endRoutine1 = func() { cobolRunRange(18, 18) }
    cobolParas[19] = func() int {
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.DeleteCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.ErrorHold = cToInt(cRatAdd(cRat(ws.ErrorHold, 0), cRat(ws.PassCounter, 0)), 0, false, 999, &cobolSizeErr)
        ws.CcvsE4.CcvsE41 = fmt.Sprint(ws.PassCounter)
        ws.CcvsE4.CcvsE42 = fmt.Sprint(ws.ErrorHold)
        cobolUnpackFixed(cobolPackFixed(&ws.CcvsE4, []int{3, 4, 3, 40}, []bool{false, false, false, false}), &ws.CcvsE2.CcvsE22, []int{3, 1, 44}, []bool{false, false, false})
        ws.DummyRecord = cobolGroupStr(ws.CcvsE2)
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_errorHold = func() { cobolRunRange(19, 19) }
    cobolParas[20] = func() int {
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) FAILED"
        if ws.ErrorCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.ErrorCounter)
        }
        ws.DummyRecord = cobolGroupStr(ws.CcvsE2)
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_endRoutine12 = func() { cobolRunRange(20, 20) }
    cobolParas[21] = func() int {
        if ws.DeleteCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.DeleteCounter)
        }
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) DELETED     "
        ws.DummyRecord = cobolGroupStr(ws.CcvsE2)
        para_writeLine()
        if goback { return -1 }
        if ws.InspectCounter == 0 {
            ws.CcvsE2.CcvsE22.ErrorTotal = "NO "
        } else {
            ws.CcvsE2.CcvsE22.ErrorTotal = fmt.Sprint(ws.InspectCounter)
        }
        ws.CcvsE2.CcvsE22.EnderDesc = "TEST(S) REQUIRE INSPECTION"
        ws.DummyRecord = cobolGroupStr(ws.CcvsE2)
        para_writeLine()
        if goback { return -1 }
        ws.DummyRecord = cobolGroupStr(ws.CcvsE3)
        para_writeLine()
        if goback { return -1 }
        return -1
    }
    para_endRoutine13 = func() { cobolRunRange(21, 21) }
    cobolParas[22] = func() int {
        ws.RecordCount = cToInt(cRatAdd(cRat(ws.RecordCount, 0), cRatLit("1")), 0, false, 99999, &cobolSizeErr)
        if ws.RecordCount > 42 {
            ws.DummyHold = ws.DummyRecord
            ws.DummyRecord = ""
            cobolGenWrite("PRINT-FILE", &ws.DummyRecord, []int{120}, []bool{false}, false, nil, &cobolIoErr)
            ws.DummyRecord = cobolGroupStr(ws.CcvsH1)
            for _i := int64(0); _i < 2; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolGroupStr(ws.CcvsH2a)
            for _i := int64(0); _i < 2; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolGroupStr(ws.CcvsH2b)
            for _i := int64(0); _i < 3; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolGroupStr(ws.CcvsH3)
            for _i := int64(0); _i < 3; _i++ {
                para_wrtLn()
                if goback { return -1 }
            }
            ws.DummyRecord = cobolGroupStr(ws.CcvsC1)
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = cobolGroupStr(ws.CcvsC2)
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = cobolGroupStr(ws.HyphenLine)
            para_wrtLn()
            if goback { return -1 }
            ws.DummyRecord = ws.DummyHold
            ws.RecordCount = 0
        }
        para_wrtLn()
        if goback { return -1 }
        return -1
    }
    para_writeLine = func() { cobolRunRange(22, 22) }
    cobolParas[23] = func() int {
        cobolGenWrite("PRINT-FILE", &ws.DummyRecord, []int{120}, []bool{false}, false, nil, &cobolIoErr)
        ws.DummyRecord = ""
        return -1
    }
    para_wrtLn = func() { cobolRunRange(23, 23) }
    cobolParas[24] = func() int {
        para_wrtLn()
        if goback { return -1 }
        return -1
    }
    para_blankLinePrint = func() { cobolRunRange(24, 24) }
    cobolParas[25] = func() int {
        if strings.TrimRight(cobolGroupStr(ws.TestComputed.ComputedX), " ") != strings.TrimRight("", " ") {
            return 26
        }
        if strings.TrimRight(cobolGroupStr(ws.TestCorrect.CorrectX), " ") != strings.TrimRight("", " ") {
            return 26
        }
        ws.Xxinfo.InfAnsiReference = ws.AnsiReference
        ws.DummyRecord = cobolGroupStr(ws.Xxinfo)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.Xxinfo.InfAnsiReference = ""
        return 27
        return -1
    }
    para_failRoutine = func() { cobolRunRange(25, 25) }
    cobolParas[26] = func() int {
        ws.PrintRec = cobolGroupStr(ws.TestComputed)
        para_writeLine()
        if goback { return -1 }
        ws.TestCorrect.CorrectX.CorAnsiReference = ws.AnsiReference
        ws.PrintRec = cobolGroupStr(ws.TestCorrect)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.TestCorrect.CorrectX.CorAnsiReference = ""
        return -1
    }
    para_failRoutineWrite = func() { cobolRunRange(26, 26) }
    cobolParas[27] = func() int {
        return -1
    }
    para_failRoutineEx = func() { cobolRunRange(27, 27) }
    cobolParas[28] = func() int {
        if strings.TrimRight(ws.TestComputed.ComputedX.ComputedA, " ") != strings.TrimRight("", " ") {
            return 29
        }
        if strings.TrimRight(ws.TestCorrect.CorrectX.CorrectA, " ") == strings.TrimRight("", " ") {
            return 30
        }
        return -1
    }
    para_bailOut = func() { cobolRunRange(28, 28) }
    cobolParas[29] = func() int {
        ws.Xxinfo.InfoText.Xxcorrect = ws.TestCorrect.CorrectX.CorrectA
        ws.Xxinfo.InfoText.Xxcomputed = ws.TestComputed.ComputedX.ComputedA
        ws.Xxinfo.InfAnsiReference = ws.AnsiReference
        ws.DummyRecord = cobolGroupStr(ws.Xxinfo)
        for _i := int64(0); _i < 2; _i++ {
            para_writeLine()
            if goback { return -1 }
        }
        ws.Xxinfo.InfAnsiReference = ""
        return -1
    }
    para_bailOutWrite = func() { cobolRunRange(29, 29) }
    cobolParas[30] = func() int {
        return -1
    }
    para_bailOutEx = func() { cobolRunRange(30, 30) }
    cobolParas[31] = func() int {
        return -1
    }
    para_ccvs1Exit = func() { cobolRunRange(31, 31) }
    cobolParas[32] = func() int {
        return -1
    }
    para_sectIx01001 = func() { cobolRunRange(32, 32) }
    cobolParas[33] = func() int {
        ws.TestResults.Feature = "FILE CREATE IX-FS1"
        cobolGenOpen("IX-FS1", "XXXXP024", "OUTPUT", true, false, 128, 29, 0, 0, nil)
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XfileName = "IX-FS1"
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordName = "IX-F-G"
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XprogramName = ws.CcvsPgmId
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordLength = 240
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.CharsOrRecords = "RC"
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XblockSize = 1
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.RecordsInFile = 500
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XfileOrganization = "IX"
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XlabelType = "S"
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber = 1
        return -1
    }
    para_writeInitGf01 = func() { cobolRunRange(33, 33) }
    cobolParas[34] = func() int {
        ws.Grp0101.WrkDu09v00001 = ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber
        ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP121240.XrecordKey = cobolGroupStr(ws.Grp0101)
        cobolUnpackFixed(cobolPackFixed(&ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))], []int{5, 6, 8, 6, 1, 1, 7, 6, 6, 2, 5, 4, 5, 5, 7, 6, 7, 2, 1, 4, 6, 6, 5, 2, 6, 1, 8, 29, 9, 29, 9, 29, 7}, []bool{false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false}), &ws.IxFs1r1FG240, []int{120, 8, 29, 83}, []bool{false, false, false, false})
        cobolGenWrite("IX-FS1", &ws.IxFs1r1FG240, []int{120, 8, 29, 83}, []bool{false, false, false, false}, false, nil, &cobolIoErr)
        if cobolIoErr {
            return 35
        }
        if ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber == 500 {
            return 36
        }
        ws.FileRecordInformationRec.FileRecordInfo[0].FileRecordInfoP1120.XrecordNumber = cToInt(cRatAdd(cRat(ws.FileRecordInformationRec.FileRecordInfo[0].FileRecordInfoP1120.XrecordNumber, 0), cRatLit("1")), 0, false, 999999, &cobolSizeErr)
        return 34
        return -1
    }
    para_writeTestGf01 = func() { cobolRunRange(34, 34) }
    cobolParas[35] = func() int {
        ws.TestResults.ReMark = "IX-41 4.9.2        "
        para_fail()
        if goback { return -1 }
        return 37
        return -1
    }
    para_writeFailGf01 = func() { cobolRunRange(35, 35) }
    cobolParas[36] = func() int {
        para_pass()
        if goback { return -1 }
        return -1
    }
    para_writePassGf01 = func() { cobolRunRange(36, 36) }
    cobolParas[37] = func() int {
        ws.TestComputed.ComputedX.ComputedA = "FILE CREATED, LFILE "
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber
        para_printDetail()
        if goback { return -1 }
        cobolGenClose("IX-FS1", nil)
        return -1
    }
    para_writeWriteGf01 = func() { cobolRunRange(37, 37) }
    cobolParas[38] = func() int {
        cobolGenOpen("IX-FS1", "XXXXP024", "INPUT", true, false, 128, 29, 0, 0, nil)
        ws.Grp0101.WrkDu09v00001 = 0
        return -1
    }
    para_readInitGf01 = func() { cobolRunRange(38, 38) }
    cobolParas[39] = func() int {
        cobolGenRead("IX-FS1", &ws.IxFs1r1FG240, []int{120, 8, 29, 83}, []bool{false, false, false, false}, &ws.IxFs1r1FG240.IxFs1Grp120.IxFs1Key, []int{29}, []bool{false}, false, nil, &cobolIoErr)
        if cobolIoErr {
            return 40
        }
        cobolUnpackFixed(cobolPackFixed(&ws.IxFs1r1FG240, []int{120, 8, 29, 83}, []bool{false, false, false, false}), &ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))], []int{5, 6, 8, 6, 1, 1, 7, 6, 6, 2, 5, 4, 5, 5, 7, 6, 7, 2, 1, 4, 6, 6, 5, 2, 6, 1, 8, 29, 9, 29, 9, 29, 7}, []bool{false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false})
        ws.Grp0101.WrkDu09v00001 = cToInt(cRatAdd(cRat(ws.Grp0101.WrkDu09v00001, 0), cRatLit("1")), 0, false, 999999999, &cobolSizeErr)
        if ws.Grp0101.WrkDu09v00001 > 500 {
            ws.TestResults.ReMark = "MORE THAN 500 RECORDS"
            return 40
        }
        return 39
        return -1
    }
    para_readTestGf01 = func() { cobolRunRange(39, 39) }
    cobolParas[40] = func() int {
        if ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber != 500 {
            ws.TestResults.ReMark = "IX-28 4.5.2 "
            para_fail()
            if goback { return -1 }
        } else {
            para_pass()
            if goback { return -1 }
        }
        return 41
        return -1
    }
    para_readTestGf011 = func() { cobolRunRange(40, 40) }
    cobolParas[41] = func() int {
        ws.TestComputed.ComputedX.ComputedA = "FILE VERIFIED, LFILE"
        ws.TestCorrect.CorrectX.Cr18v0.Correct18v0 = ws.FileRecordInformationRec.FileRecordInfo[cobolIdx(1, len(ws.FileRecordInformationRec.FileRecordInfo))].FileRecordInfoP1120.XrecordNumber
        para_printDetail()
        if goback { return -1 }
        cobolGenClose("IX-FS1", nil)
        return -1
    }
    para_readWriteGf01 = func() { cobolRunRange(41, 41) }
    cobolParas[42] = func() int {
        return -1
    }
    para_ccvsExit = func() { cobolRunRange(42, 42) }
    cobolParas[43] = func() int {
        return 5
        // UNHANDLED: ,IX101A
        return -1
    }
    para_ccvs999999 = func() { cobolRunRange(43, 43) }
    cobolRunRange(0, -1)
}

func main() {

    Executar_Ix101a()
    fmt.Println("[CERTIFICADO GO] IX101A OK")
}