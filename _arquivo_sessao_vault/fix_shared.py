from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_ws = '''            if item.children and any(x.level != 88 for x in item.children):
                # Se for copybook compartilhado ja emitido, nao reemite struct se ja existir
                item_structs = []
                self.emit_structs([item], item_structs, sym_map, used_structs, root_var=f"ws.{fname}", struct_prefix="" if (shared_struct_names and item.go_name in shared_struct_names) else mod_prefix)
                if not (shared_struct_names and item.go_name in shared_struct_names):
                    structs.extend(item_structs)
                ws_fields_lines.append(f"    {fname} {sym_map[item.cobol_name][3]}")'''

new_ws = '''            if item.children and any(x.level != 88 for x in item.children):
                is_shared = bool(shared_struct_names and item.go_name in shared_struct_names)
                item_structs = []
                tmp_used = set() if is_shared else used_structs
                self.emit_structs([item], item_structs, sym_map, tmp_used, root_var=f"ws.{fname}", struct_prefix="" if is_shared else mod_prefix)
                if not is_shared:
                    structs.extend(item_structs)
                ws_fields_lines.append(f"    {fname} {sym_map[item.cobol_name][3]}")'''

assert old_ws in txt, "bloco ws nao encontrado"
txt = txt.replace(old_ws, new_ws, 1)

old_ls = '''        for item in ls_items:
            var_n = to_go_ident(item.cobol_name, export=False)
            item_structs = []
            use_pref = "" if (shared_struct_names and item.go_name in shared_struct_names) else mod_prefix
            self.emit_structs([item], item_structs, sym_map, used_structs, root_var=var_n, is_linkage=True, struct_prefix=use_pref)
            if not (shared_struct_names and item.go_name in shared_struct_names):
                structs.extend(item_structs)'''

new_ls = '''        for item in ls_items:
            var_n = to_go_ident(item.cobol_name, export=False)
            is_shared = bool(shared_struct_names and item.go_name in shared_struct_names)
            item_structs = []
            tmp_used = set() if is_shared else used_structs
            self.emit_structs([item], item_structs, sym_map, tmp_used, root_var=var_n, is_linkage=True, struct_prefix="" if is_shared else mod_prefix)
            if not is_shared:
                structs.extend(item_structs)'''

assert old_ls in txt, "bloco ls nao encontrado"
txt = txt.replace(old_ls, new_ls, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Structs compartilhadas alinhadas!")
