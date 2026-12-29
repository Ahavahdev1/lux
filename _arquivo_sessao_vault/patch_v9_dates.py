from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Substitui cobolIntOfDate e cobolDateOfInt por matematica inteira exata (zero overflow de time.Duration!)
old_iod = re.search(r"func cobolIntOfDate\(d int64\) int64 \{.*?\n\}\nfunc cobolDateOfInt\(n int64\) int64 \{.*?\n\}", txt, re.S)
assert old_iod, "cobolIntOfDate nao encontrado"
new_iod = '''func cobolIntOfDate(d int64) int64 {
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
}'''
txt = txt[:old_iod.start()] + new_iod + txt[old_iod.end():]

# 2) Atualiza cobolFillCurrentDate para fatiar "YYYYMMDDHHMMSScc" pela largura real de cada campo PIC
old_fill = re.search(r"func cobolFillCurrentDate\(dstPtr interface\{\}\) \{.*?\n\}", txt, re.S)
assert old_fill, "cobolFillCurrentDate nao encontrado"
new_fill = '''func cobolFillCurrentDate(dstPtr interface{}, widths ...int) {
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
}'''
txt = txt[:old_fill.start()] + new_fill + txt[old_fill.end():]

# 3) Passa larguras PIC reais na chamada cobolFillCurrentDate(&ref, w0, w1, ...)
old_call_fill = 'out.append(f"{pad}cobolFillCurrentDate(&{ref})")'
new_call_fill = '''pref_dot = ref + "."
                                widths_list = [str(w) for k, w in self._digits_map.items() if k.startswith(pref_dot)]
                                w_args = (", " + ", ".join(widths_list)) if widths_list else ""
                                out.append(f"{pad}cobolFillCurrentDate(&{ref}{w_args})")'''
assert old_call_fill in txt, "old_call_fill nao encontrado"
txt = txt.replace(old_call_fill, new_call_fill, 1)

p.write_text(txt, encoding="utf-8")
print("[+] cobolIntOfDate (sem overflow 292 anos) + cobolFillCurrentDate (larguras PIC exatas) aplicados!")
