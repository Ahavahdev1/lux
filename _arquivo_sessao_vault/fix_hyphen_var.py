from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_decl = '''        ws_var_decl = (
            f"var ws_{mod_name} {ws_struct_name}\\n"
            f"var wsInit_{mod_name} bool\\n"
            f"func init() {{ cobolRegisterReset(func() {{ ws_{mod_name} = {ws_struct_name}{{}}; wsInit_{mod_name} = false }}) }}"
        ) if mod_prefix else ""
        ws_local_or_static = (
            f"    if !wsInit_{mod_name} {{\\n        wsInit_{mod_name} = true\\n        ws := &ws_{mod_name}\\n"
            + ("\\n".join("    " + l for l in ws_inits) + "\\n" if ws_inits else "")
            + "        _ = ws\\n    }\\n    ws := &ws_" + mod_name
        ) if mod_prefix else (
            f"    var ws {ws_struct_name}\\n" + ("\\n".join(ws_inits) if ws_inits else "")
        )'''

new_decl = '''        clean_id = to_go_ident(mod_name)
        is_core_module = bool(mod_prefix and not mod_prefix.startswith("Tst_"))
        ws_var_decl = (
            f"var ws_{clean_id} {ws_struct_name}\\n"
            f"var wsInit_{clean_id} bool\\n"
            f"func init() {{ cobolRegisterReset(func() {{ ws_{clean_id} = {ws_struct_name}{{}}; wsInit_{clean_id} = false }}) }}"
        ) if is_core_module else ""
        ws_local_or_static = (
            f"    if !wsInit_{clean_id} {{\\n        wsInit_{clean_id} = true\\n        ws := &ws_{clean_id}\\n"
            + ("\\n".join("    " + l for l in ws_inits) + "\\n" if ws_inits else "")
            + "        _ = ws\\n    }\\n    ws := &ws_" + clean_id
        ) if is_core_module else (
            f"    var ws {ws_struct_name}\\n" + ("\\n".join(ws_inits) if ws_inits else "")
        )'''

assert old_decl in txt, "bloco ws_var_decl nao encontrado"
txt = txt.replace(old_decl, new_decl, 1)
p.write_text(txt, encoding="utf-8")
print("[+] Identificadores de variaveis estaticas sanitizados com to_go_ident!")
