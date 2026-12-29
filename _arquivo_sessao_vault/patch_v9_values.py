from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

if "from decimal import Decimal" not in txt:
    txt = txt.replace("import re\n", "import re\nfrom decimal import Decimal\n", 1)

# 1) Guarda scale tambem para literais numericos em _val_expr
old_num_flt = '''        if re.match(r"^[+-]?\\d+$", t):
            return self._strip_leading_zeros(t)
        if re.match(r"^[+-]?\\d+\\.\\d+$", t):
            return f"int64({t})" if target_type == "int64" else t'''
new_num_flt = '''        if re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", t):
            if target_type == "int64" or "." not in t:
                return self._scaled_int_literal(t, 0)
            return t'''
assert old_num_flt in txt, "bloco num_flt nao encontrado"
txt = txt.replace(old_num_flt, new_num_flt, 1)

# 2) Adiciona _scaled_int_literal e _collect_ws_inits na classe CobolToGoMotorMEA
helper_methods = '''    def _scaled_int_literal(self, num_str: str, scale: int) -> str:
        try:
            d = Decimal(num_str) * (Decimal(10) ** scale)
            return str(int(d))
        except Exception:
            return self._strip_leading_zeros(num_str.split(".")[0]) if "." in num_str else self._strip_leading_zeros(num_str)

    def _collect_ws_inits(self, nodes: list, sym_map: dict, out_inits: list):
        for n in nodes:
            if n.level == 88:
                continue
            if n.children and any(x.level != 88 for x in n.children):
                self._collect_ws_inits(n.children, sym_map, out_inits)
            elif n.value and n.cobol_name in sym_map:
                vpath, gtype, scale, _, is_arr, _ = sym_map[n.cobol_name]
                if not is_arr and "[_OCC_]" not in vpath:
                    if gtype == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", n.value.strip()):
                        out_inits.append(f"    {vpath} = {self._scaled_int_literal(n.value.strip(), scale)}")
                    else:
                        out_inits.append(f"    {vpath} = {self._val_expr(n.value, sym_map, gtype)}")

'''
txt = txt.replace("    def _strip_leading_zeros(", helper_methods + "    def _strip_leading_zeros(", 1)

# 3) Usa _collect_ws_inits para inicializar TODOS os VALUEs de WorkingStorage (inclusive CPYCONST!)
old_ws_loop = '''        for item in ws_items:
            fname = item.go_name
            if fname in seen_ws:
                continue
            seen_ws.add(fname)
            if item.children and any(x.level != 88 for x in item.children):
                self.emit_structs([item], structs, sym_map, used_structs, root_var=f"ws.{fname}")
                ws_fields_lines.append(f"    {fname} {sym_map[item.cobol_name][3]}")
            else:
                ws_fields_lines.append(f"    {fname} {item.go_type}")
                sym_map[item.cobol_name] = (f"ws.{fname}", item.go_type, item.scale, "", False, f"ws.{fname}")
                if item.value:
                    ws_inits.append(f"    ws.{fname} = {self._val_expr(item.value, sym_map, item.go_type)}")'''
new_ws_loop = '''        ws_valid_items = []
        for item in ws_items:
            fname = item.go_name
            if fname in seen_ws:
                continue
            seen_ws.add(fname)
            ws_valid_items.append(item)
            if item.children and any(x.level != 88 for x in item.children):
                self.emit_structs([item], structs, sym_map, used_structs, root_var=f"ws.{fname}")
                ws_fields_lines.append(f"    {fname} {sym_map[item.cobol_name][3]}")
            else:
                ws_fields_lines.append(f"    {fname} {item.go_type}")
                sym_map[item.cobol_name] = (f"ws.{fname}", item.go_type, item.scale, "", False, f"ws.{fname}")
        self._collect_ws_inits(ws_valid_items, sym_map, ws_inits)'''
assert old_ws_loop in txt, "bloco ws_loop nao encontrado"
txt = txt.replace(old_ws_loop, new_ws_loop, 1)

# 4) Escala literais em MOVE <num> TO <campo com scale>
old_move = '''                        for t in m.group(2).split():
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype != "struct":
                                out.append(f"{pad}{ref} = {self._val_expr(src_raw, sym_map, gtype)}")'''
new_move = '''                        for t in m.group(2).split():
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype != "struct":
                                scale_t = sym_map.get(t.upper(), ("", "", 0, "", False, ""))[2]
                                if gtype == "int64" and re.match(r"^[+-]?\\d+(?:\\.\\d+)?$", src_raw):
                                    val_go = self._scaled_int_literal(src_raw, scale_t)
                                else:
                                    val_go = self._val_expr(src_raw, sym_map, gtype)
                                out.append(f"{pad}{ref} = {val_go}")'''
assert old_move in txt, "bloco move nao encontrado"
txt = txt.replace(old_move, new_move, 1)

p.write_text(txt, encoding="utf-8")
print("[+] VALUEs aninhados (CPYCONST) + escala Decimal aplicados!")
