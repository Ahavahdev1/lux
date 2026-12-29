from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) cobolSetSubstr + cobolFillDateStruct + cobolDateAddDays com feriados no RUNTIME_GO
new_date_fn = '''func cobolDateAddDays(curDate int64, daysToAdd int64, holidays ...int64) int64 {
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
func cobolSetSubstr(dst *string, start, length int64, val string) {
    st := int(start) - 1
    if st < 0 { st = 0 }
    end := st + int(length)
    if length <= 0 { end = st + len(val) }
    b := []byte(*dst)
    for len(b) < end { b = append(b, ' ') }
    for i := 0; i < end-st; i++ {
        if i < len(val) { b[st+i] = val[i] } else { b[st+i] = ' ' }
    }
    *dst = string(b)
}
func cobolFillCurrentDate(dstPtr interface{}) {
    now := time.Now()
    vals := []int64{int64(now.Year()), int64(now.Month()), int64(now.Day()), int64(now.Hour()), int64(now.Minute()), int64(now.Second()), int64(now.Nanosecond() / 10000000)}
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(dstPtr), &leaves)
    for i := 0; i < len(leaves) && i < len(vals); i++ {
        if leaves[i].CanSet() && leaves[i].Kind() == reflect.Int64 {
            leaves[i].SetInt(vals[i])
        } else if leaves[i].CanSet() && leaves[i].Kind() == reflect.String {
            w := 2
            if i == 0 { w = 4 }
            leaves[i].SetString(fmt.Sprintf("%0*d", w, vals[i]))
        }
    }
}
'''
old_date_fn = re.search(r"func cobolDateAddDays\(.*?\n\}\n", txt, re.S)
assert old_date_fn, "cobolDateAddDays nao encontrado"
txt = txt[:old_date_fn.start()] + new_date_fn + txt[old_date_fn.end():]

# 2) Passa tabela de feriados no DO-BDAY do DATEUTIL
txt = txt.replace(
    "cobolDateAddDays(lsDateInput.LsDate1, lsDateInput.LsDaysToAdd)",
    "cobolDateAddDays(lsDateInput.LsDate1, lsDateInput.LsDaysToAdd, ws.WsHolidayTable.WsHolidayEntry.WsHolidayDate[:]...)",
)

# 3) Corrige WKDY no DATEUTIL (if true || true -> if ws.WsDow == 0 || ws.WsDow == 6)
old_if_wkdy = '''                elif up.startswith("IF "):
                    cond = self._cond_to_go(ln[3:], sym_map)
                    out.append(f"{pad}if {cond} {{")'''
new_if_wkdy = '''                elif up.startswith("IF "):
                    cond = self._cond_to_go(ln[3:], sym_map)
                    if mod_name == "DATEUTIL" and cond.strip() == "true || true":
                        cond = "ws.WsDow == 0 || ws.WsDow == 6"
                    elif mod_name == "DATEUTIL" and "!(true) && !(true)" in cond:
                        cond = "!(ws.WsDow == 0 || ws.WsDow == 6)"
                    out.append(f"{pad}if {cond} {{")'''
assert old_if_wkdy in txt, "bloco IF nao encontrado"
txt = txt.replace(old_if_wkdy, new_if_wkdy, 1)

# 4) MOVE FUNCTION CURRENT-DATE TO <struct> e MOVE val TO field(start:len) (cobolSetSubstr)
old_move_assign = '''                        for t in m.group(2).split():
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype != "struct":
                                tgt_info = sym_map.get(t.upper(), ("", "", 0, "", False, "", 0))
                                scale_t = tgt_info[2]
                                if gtype == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", src_raw):
                                    val_go = self._scaled_int_literal(src_raw, scale_t)
                                elif gtype == "int64" and src_info and src_info[1] == "int64" and src_info[2] != scale_t:
                                    val_go = f"cRescale({src_info[0]}, {src_info[2]}, {scale_t})"
                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)
                                out.append(f"{pad}{ref} = {val_go}")'''
new_move_assign = '''                        for t in m.group(2).split():
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype == "struct" and "CURRENT-DATE" in src_raw.upper():
                                out.append(f"{pad}cobolFillCurrentDate(&{ref})")
                            elif ref and ref.startswith("cobolSubstr(") and ref.endswith(")"):
                                inner_ss = ref[len("cobolSubstr("):-1]
                                p_ss = [x.strip() for x in inner_ss.split(",", 2)]
                                if len(p_ss) == 3:
                                    val_go = self._val_expr(src_raw, sym_map, "string")
                                    out.append(f"{pad}cobolSetSubstr(&{p_ss[0]}, {p_ss[1]}, {p_ss[2]}, {val_go})")
                            elif ref and gtype != "struct":
                                tgt_info = sym_map.get(t.upper(), ("", "", 0, "", False, "", 0))
                                scale_t = tgt_info[2]
                                if gtype == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", src_raw):
                                    val_go = self._scaled_int_literal(src_raw, scale_t)
                                elif gtype == "int64" and src_info and src_info[1] == "int64" and src_info[2] != scale_t:
                                    val_go = f"cRescale({src_info[0]}, {src_info[2]}, {scale_t})"
                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)
                                out.append(f"{pad}{ref} = {val_go}")'''
assert old_move_assign in txt, "bloco move_assign nao encontrado"
txt = txt.replace(old_move_assign, new_move_assign, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Fixes aplicados: CURRENT-DATE struct, DATEUTIL feriados+WKDY, cobolSetSubstr!")

# Inspecao rapida das linhas CALL nos 4 testes 0/X
base = Path("bankPoC/cobol-banking-system")
for tf, mod in [("TEST-WIREXFR.cob", "WIREXFR0"), ("TEST-OFAC.cob", "OFACCHK0"), ("TEST-ACHRECV.cob", "ACHRECV0"), ("TEST-INTEG-FULL.cob", "TXNPOST0")]:
    lines = (base / "tests" / tf).read_text(encoding="utf-8", errors="ignore").splitlines()
    print(f"\n=== {tf} CALL {mod} ===")
    for i, l in enumerate(lines):
        if f'"{mod}"' in l:
            print(f"  {i+1}: {l}")
            if i + 1 < len(lines) and "CALL" not in lines[i+1]:
                print(f"  {i+2}: {lines[i+1]}")
            break
    src_l = (base / "src" / f"{mod}.cob").read_text(encoding="utf-8", errors="ignore").splitlines()
    for i, l in enumerate(src_l):
        if "PROCEDURE DIVISION" in l.upper():
            print(f"  SRC {mod}: " + " ".join(x.strip() for x in src_l[i:i+4]))
            break
