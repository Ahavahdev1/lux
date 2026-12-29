import re
from pathlib import Path

src = Path("mea_vault_cobol.py")
code = src.read_text(encoding="utf-8")

# 1. Declarar para_idx, cobolParas e cobolRunRange antes do loop de parágrafos
old_decl = '''        if para_names:
            out.append("    var " + ", ".join(f"para_{p}" for p in para_names) + " func()")
            for p in para_names:
                out.append(f"    _ = para_{p}")

        ordered_paras = [p for p in paras if p[0] != "entry"] + [p for p in paras if p[0] == "entry" and p[1]]
        for pname, plines in ordered_paras:
            base_indent = 2 if pname != "entry" else 1
            indent = base_indent
            block_stack: list[str] = []
            eval_modes: list[tuple[bool, str]] = []

            if pname != "entry":
                out.append(f"    para_{pname} = func() {{")'''

new_decl = '''        para_idx = {p: i for i, p in enumerate(para_names)}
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

        ordered_paras = [p for p in paras if p[0] != "entry"] + [p for p in paras if p[0] == "entry" and p[1]]
        for pname, plines in ordered_paras:
            base_indent = 2 if pname != "entry" else 1
            indent = base_indent
            block_stack: list[str] = []
            eval_modes: list[tuple[bool, str]] = []
            ret_val = " -1" if pname != "entry" else ""

            if pname != "entry":
                out.append(f"    cobolParas[{para_idx[pname]}] = func() int {{")'''

assert old_decl in code, "old_decl não encontrado"
code = code.replace(old_decl, new_decl, 1)

# 2. Atualizar STOP RUN (múltiplos espaços), GOBACK, EXIT PARAGRAPH, GO TO
old_ctrl = '''                if up in ("GOBACK", "STOP RUN", "EXIT PROGRAM"):
                    out.append(f"{pad}goback = true; return")
                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    pass
                elif up in ("EXIT PARAGRAPH", "EXIT SECTION"):
                    out.append(f"{pad}return")
                elif up == "EXIT PERFORM":
                    out.append(f"{pad}break")
                elif up.startswith("GO TO "):
                    tgt_p = to_go_ident(ln[6:].strip().split()[0], export=False)
                    if tgt_p in para_names:
                        out.append(f"{pad}para_{tgt_p}(); return")'''

new_ctrl = '''                if up in ("GOBACK", "EXIT PROGRAM") or re.match(r"^STOP\\s+RUN$", up):
                    out.append(f"{pad}goback = true; return{ret_val}")
                elif up in ("CONTINUE", "EXIT", "NEXT SENTENCE"):
                    pass
                elif up in ("EXIT PARAGRAPH", "EXIT SECTION"):
                    out.append(f"{pad}return{ret_val}")
                elif up == "EXIT PERFORM":
                    out.append(f"{pad}break")
                elif up.startswith("GO TO "):
                    tgt_p = to_go_ident(ln[6:].strip().split()[0], export=False)
                    if tgt_p in para_idx:
                        if pname != "entry":
                            out.append(f"{pad}return {para_idx[tgt_p]}")
                        else:
                            out.append(f"{pad}cobolRunRange({para_idx[tgt_p]}, -1); return")'''

assert old_ctrl in code, "old_ctrl não encontrado"
code = code.replace(old_ctrl, new_ctrl, 1)

# 3. Atualizar PERFORM (suporte a THRU / THROUGH e return -1 em goback)
old_perf = '''                    if m_var:
                        p_target, var_n, frm, by, unt = m_var.groups()
                        vref, _ = self._resolve_ref(var_n, sym_map)
                        cond_u = self._cond_to_go(unt, sym_map)
                        if vref:
                            out.append(f"{pad}for {vref} = {self._val_expr(frm, sym_map, 'int64')}; !({cond_u}); {vref} += {self._val_expr(by, sym_map, 'int64')} {{")
                            if p_target and to_go_ident(p_target, export=False) in para_names:
                                out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                                out.append(f"{pad}    if goback {{ return }}")
                                out.append(f"{pad}}}")
                            else:
                                block_stack.append("PERF"); indent += 1
                    elif m_unt:
                        p_target, unt = m_unt.groups()
                        out.append(f"{pad}for !({self._cond_to_go(unt, sym_map)}) {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return }}")
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF"); indent += 1
                    elif m_tms:
                        p_target, cnt = m_tms.groups()
                        out.append(f"{pad}for _i := int64(0); _i < {self._val_expr(cnt, sym_map, 'int64')}; _i++ {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return }}")
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF"); indent += 1
                    else:
                        target = rest_p.split()[0].upper()
                        t_go = to_go_ident(target, export=False)
                        if t_go in para_names:
                            out.append(f"{pad}para_{t_go}()")
                            out.append(f"{pad}if goback {{ return }}")'''

new_perf = '''                    m_thru = re.match(r"^([A-Za-z0-9_-]+)\\s+(?:THRU|THROUGH)\\s+([A-Za-z0-9_-]+)$", rest_p, re.I)
                    if m_var:
                        p_target, var_n, frm, by, unt = m_var.groups()
                        vref, _ = self._resolve_ref(var_n, sym_map)
                        cond_u = self._cond_to_go(unt, sym_map)
                        if vref:
                            out.append(f"{pad}for {vref} = {self._val_expr(frm, sym_map, 'int64')}; !({cond_u}); {vref} += {self._val_expr(by, sym_map, 'int64')} {{")
                            if p_target and to_go_ident(p_target, export=False) in para_names:
                                out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                                out.append(f"{pad}    if goback {{ return{ret_val} }}")
                                out.append(f"{pad}}}")
                            else:
                                block_stack.append("PERF"); indent += 1
                    elif m_unt:
                        p_target, unt = m_unt.groups()
                        out.append(f"{pad}for !({self._cond_to_go(unt, sym_map)}) {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return{ret_val} }}")
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF"); indent += 1
                    elif m_tms:
                        p_target, cnt = m_tms.groups()
                        out.append(f"{pad}for _i := int64(0); _i < {self._val_expr(cnt, sym_map, 'int64')}; _i++ {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return{ret_val} }}")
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
                        target = rest_p.split()[0].upper()
                        t_go = to_go_ident(target, export=False)
                        if t_go in para_names:
                            out.append(f"{pad}para_{t_go}()")
                            out.append(f"{pad}if goback {{ return{ret_val} }}")'''

assert old_perf in code, "old_perf não encontrado"
code = code.replace(old_perf, new_perf, 1)

# 4. Fechar cobolParas[idx] com return -1, definir para_pname, e iniciar em cobolRunRange(0, -1)
old_end_para = '''            if pname != "entry":
                out.append("    }")
        has_entry = any(p[0] == "entry" and p[1] for p in paras)
        if not has_entry and para_names:
            out.append(f"    para_{para_names[0]}()")'''

new_end_para = '''            if pname != "entry":
                out.append("        return -1")
                out.append("    }")
                idx_p = para_idx[pname]
                out.append(f"    para_{pname} = func() {{ cobolRunRange({idx_p}, {idx_p}) }}")
        has_entry = any(p[0] == "entry" and p[1] for p in paras)
        if not has_entry and para_names:
            out.append("    cobolRunRange(0, -1)")'''

assert old_end_para in code, "old_end_para não encontrado"
code = code.replace(old_end_para, new_end_para, 1)

src.write_text(code, encoding="utf-8")
print("Patch de fluxo ANSI-85 aplicado com sucesso!")