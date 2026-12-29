import re
from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Helper cobolGroupStr no RUNTIME_GO (concatena folhas de struct para string)
grp_helper = '''func cobolGroupStr(v interface{}) string {
    if s, ok := v.(string); ok { return s }
    var leaves []reflect.Value
    collectLeafVals(reflect.ValueOf(v), &leaves)
    var sb strings.Builder
    for _, lv := range leaves {
        sb.WriteString(fmt.Sprint(lv.Interface()))
    }
    return sb.String()
}
'''
if "func cobolGroupStr(" not in txt:
    txt = txt.replace("func cobolCopyStruct(", grp_helper + "func cobolCopyStruct(", 1)

# 2) Strip virgulas em PROCEDURE DIVISION USING A, B, C
old_using_p = 'p_cob = p_raw.strip().upper()'
new_using_p = 'p_cob = p_raw.strip(" ,;").upper()'
assert old_using_p in txt, "old_using_p nao encontrado"
txt = txt.replace(old_using_p, new_using_p, 1)

# 3) Protege LENGTH OF / ADDRESS OF antes de _normalize_qualified
old_nq = '''    def _normalize_qualified(self, text: str) -> str:
        return re.sub(r"\\b([A-Za-z0-9_-]+)\\s+(?:OF|IN)\\s+([A-Za-z0-9_-]+)\\b", r"\\2__OF__\\1", text, flags=re.I)'''
new_nq = '''    def _normalize_qualified(self, text: str) -> str:
        t = re.sub(r"\\bLENGTH\\s+OF\\s+([A-Za-z0-9_-]+)\\b", "0", text, flags=re.I)
        t = re.sub(r"\\bADDRESS\\s+OF\\s+([A-Za-z0-9_-]+)\\b", "0", t, flags=re.I)
        return re.sub(r"\\b([A-Za-z0-9_-]+)\\s+(?:OF|IN)\\s+([A-Za-z0-9_-]+)\\b", r"\\2__OF__\\1", t, flags=re.I)'''
assert old_nq in txt, "old_nq nao encontrado"
txt = txt.replace(old_nq, new_nq, 1)

# 4) Em _atomic_cond_to_go: struct vs string (cobolGroupStr) e string vs numero literal ("0") e int vs string (cobolNumval)
old_rhs_chk = '''            if lhs_type == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", rhs_raw):
                rhs_go = self._scaled_int_literal(rhs_raw, lhs_scale)
            else:
                rhs_go = self._arith_expr(rhs_raw, sym_map) if _is_arith(rhs_raw) else self._val_expr(rhs_raw, sym_map, lhs_type)'''
new_rhs_chk = '''            if lhs_type == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", rhs_raw):
                rhs_go = self._scaled_int_literal(rhs_raw, lhs_scale)
            elif lhs_type == "string" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", rhs_raw):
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
                lhs_go = f"cobolNumval({lhs_go})"'''
assert old_rhs_chk in txt, "old_rhs_chk nao encontrado"
txt = txt.replace(old_rhs_chk, new_rhs_chk, 1)

# Condicao abreviada (OR 0 em campo string)
old_abbr = '''                if lhs_type == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", s):
                    return f"{last_lhs} {last_op} {self._scaled_int_literal(s, lhs_scale)}", last_lhs, last_op
                return f"{last_lhs} {last_op} {self._val_expr(s, sym_map, lhs_type)}", last_lhs, last_op'''
new_abbr = '''                if lhs_type == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", s):
                    return f"{last_lhs} {last_op} {self._scaled_int_literal(s, lhs_scale)}", last_lhs, last_op
                if lhs_type == "string" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", s):
                    return f"strings.TrimRight({last_lhs}, \\" \\") {last_op} \\"{s}\\"", last_lhs, last_op
                if last_op in ("==", "!=") and lhs_type == "string":
                    return f"strings.TrimRight({last_lhs}, \\" \\") {last_op} strings.TrimRight({self._val_expr(s, sym_map, lhs_type)}, \\" \\")", last_lhs, last_op
                return f"{last_lhs} {last_op} {self._val_expr(s, sym_map, lhs_type)}", last_lhs, last_op'''
assert old_abbr in txt, "old_abbr nao encontrado"
txt = txt.replace(old_abbr, new_abbr, 1)

# 5) EVALUATE em cima de struct (ex: EVALUATE ACCTFILE-STATUS)
old_eval_sw = '''                        ref_sw, sw_type = self._resolve_ref(expr, sym_map)
                        sw_go = ref_sw if ref_sw else self._val_expr(expr, sym_map)
                        out.append(f"{pad}switch {sw_go} {{"); eval_modes.append((False, sw_type))'''
new_eval_sw = '''                        ref_sw, sw_type = self._resolve_ref(expr, sym_map)
                        sw_go = ref_sw if ref_sw else self._val_expr(expr, sym_map)
                        if sw_type == "struct":
                            sw_go = f"cobolGroupStr({sw_go})"
                            sw_type = "string"
                        out.append(f"{pad}switch {sw_go} {{"); eval_modes.append((False, sw_type))'''
assert old_eval_sw in txt, "old_eval_sw nao encontrado"
txt = txt.replace(old_eval_sw, new_eval_sw, 1)

# 6) MOVE struct -> string usa cobolGroupStr
old_mv_val = '''                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)'''
new_mv_val = '''                                elif gtype == "string" and src_info and src_info[1] == "struct":
                                    val_go = f"cobolGroupStr({src_info[0]})"
                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)'''
assert old_mv_val in txt, "old_mv_val nao encontrado"
txt = txt.replace(old_mv_val, new_mv_val, 1)

p.write_text(txt, encoding="utf-8")
print("[+] 4 regras genericas IBM z/OS aplicadas em mea_vault_cobol.py!")
