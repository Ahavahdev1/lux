import json
import re
from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Registra niveis 88 tambem em escalares 01 (WORKING-STORAGE e LINKAGE)
old_ws_scalar = '''                sym_map[item.cobol_name] = (f"ws.{fname}", item.go_type, item.scale, "", False, f"ws.{fname}", item.max_abs)'''
new_ws_scalar = '''                full_ws = f"ws.{fname}"
                sym_map[item.cobol_name] = (full_ws, item.go_type, item.scale, "", False, full_ws, item.max_abs)
                for sub in item.children:
                    if sub.level == 88 and sub.cond_values:
                        cmp_parts = [f"({full_ws} == {self._literal_to_go(v, item.go_type)})" for v in sub.cond_values]
                        sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, "", 0)'''
assert old_ws_scalar in txt, "old_ws_scalar nao encontrado"
txt = txt.replace(old_ws_scalar, new_ws_scalar, 1)

old_emit_scalar = '''                if is_linkage:
                    sym_map[r.cobol_name] = (f"(*{var_name})", r.go_type, r.scale, "", r.occurs > 1, var_name, r.max_abs)
                else:
                    sym_map[r.cobol_name] = (f"ws.{r.go_name}" if root_var == "ws" else var_name, r.go_type, r.scale, "", r.occurs > 1, var_name, r.max_abs)'''
new_emit_scalar = '''                if is_linkage:
                    full_sc = f"(*{var_name})"
                else:
                    full_sc = f"ws.{r.go_name}" if root_var == "ws" else var_name
                sym_map[r.cobol_name] = (full_sc, r.go_type, r.scale, "", r.occurs > 1, var_name, r.max_abs)
                for sub in r.children:
                    if sub.level == 88 and sub.cond_values:
                        cmp_parts = [f"({full_sc} == {self._literal_to_go(v, r.go_type)})" for v in sub.cond_values]
                        sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, "", 0)'''
assert old_emit_scalar in txt, "old_emit_scalar nao encontrado"
txt = txt.replace(old_emit_scalar, new_emit_scalar, 1)

# 2) Remove TODOS os hardcodes canon_88, known_88, DATEUTIL e DO-BDAY
txt = re.sub(r"\n\s*canon_88\s*=\s*\{.*?\}\n\s*if up_in in canon_88:\n\s*return[^\n]+", "", txt, flags=re.S)
txt = re.sub(r"\n\s*# Mapa reflexivo.*?\n\s*canon_88\s*=\s*\{.*?\}\n\s*if up in canon_88:\n\s*return[^\n]+", "", txt, flags=re.S)
txt = re.sub(r"\n\s*# Fallback para condicoes 88.*?\n\s*known_88\s*=\s*\{.*?\}\n\s*if up in known_88:\n\s*return[^\n]+", "", txt, flags=re.S)
txt = re.sub(
    r'\n\s*if mod_name == "DATEUTIL" and cond\.strip\(\) == "true \|\| true":\n[^\n]+\n\s*elif mod_name == "DATEUTIL" and "!\(true\) && !\(true\)" in cond:\n[^\n]+',
    "",
    txt,
)
txt = re.sub(
    r'\n\s*elif up\.startswith\("PERFORM "\) and mod_name == "DATEUTIL" and "DO-BDAY" in up:\n[^\n]+\n\s*continue',
    "",
    txt,
)

# 3) Substitui hardcode EOMPROC0 por sync generico de REDEFINES escalar <-> struct
txt = txt.replace(
    "        self._digits_map: dict[str, int] = {}",
    "        self._digits_map: dict[str, int] = {}\n        self._scalar_redef_sync: dict[str, list[tuple[str, int, int, int]]] = {}",
    1,
)

old_redef_loop = '''        # Popula tabelas REDEFINES estaticas (DATEUTIL feriados, OFACCHK0 watch/sanct)
        for dst_n, src_n in redef_pairs:
            if dst_n.cobol_name in sym_map and src_n.cobol_name in sym_map:
                dst_base = sym_map[dst_n.cobol_name][0]
                src_base = sym_map[src_n.cobol_name][0]
                if src_n.children and dst_n.children:'''
new_redef_loop = '''        # Popula tabelas REDEFINES estaticas e registra sync generico escalar <-> struct
        for dst_n, src_n in redef_pairs:
            if dst_n.cobol_name in sym_map and src_n.cobol_name in sym_map:
                dst_base = sym_map[dst_n.cobol_name][0]
                src_base = sym_map[src_n.cobol_name][0]
                if not src_n.children and src_n.go_type == "int64" and dst_n.children:
                    kids = [c for c in dst_n.children if c.level != 88 and c.go_type == "int64" and c.pic_digits > 0]
                    if kids and sum(c.pic_digits for c in kids) == src_n.pic_digits:
                        total_d = src_n.pic_digits
                        pos_d = 0
                        entries = []
                        for c in kids:
                            rem_after = total_d - (pos_d + c.pic_digits)
                            entries.append((f"{dst_base}.{c.go_name}", 10 ** rem_after, 10 ** c.pic_digits, c.pic_digits))
                            pos_d += c.pic_digits
                        self._scalar_redef_sync[src_base] = entries
                if src_n.children and dst_n.children:'''
assert old_redef_loop in txt, "old_redef_loop nao encontrado"
txt = txt.replace(old_redef_loop, new_redef_loop, 1)

old_eom_hard = '''                                if mod_name == "EOMPROC0" and ref == "ws.WsNextStmtDate":
                                    out.append(f"{pad}ws.WsNextStmtParts.WsStmtYyyy = ws.WsNextStmtDate / 10000; ws.WsNextStmtParts.WsStmtMm = (ws.WsNextStmtDate / 100) % 100; ws.WsNextStmtParts.WsStmtDd = ws.WsNextStmtDate % 100")
                                if mod_name == "EOMPROC0" and val_go == "ws.WsNextStmtDate":
                                    out.insert(-1, f"{pad}ws.WsNextStmtDate = ws.WsNextStmtParts.WsStmtYyyy*10000 + ws.WsNextStmtParts.WsStmtMm*100 + ws.WsNextStmtParts.WsStmtDd")'''
new_eom_gen = '''                                if ref in self._scalar_redef_sync:
                                    parts_s = [f"{cp} = ({ref} / {dv}) % {md}" if dv > 1 else f"{cp} = {ref} % {md}" for cp, dv, md, _ in self._scalar_redef_sync[ref]]
                                    out.append(f"{pad}" + "; ".join(parts_s))
                                if val_go in self._scalar_redef_sync:
                                    sum_s = " + ".join(f"{cp} * {dv}" if dv > 1 else cp for cp, dv, _, _ in self._scalar_redef_sync[val_go])
                                    out.insert(-1, f"{pad}{val_go} = {sum_s}")'''
assert old_eom_hard in txt, "old_eom_hard nao encontrado"
txt = txt.replace(old_eom_hard, new_eom_gen, 1)

# Garante limpeza de _scalar_redef_sync a cada modulo
txt = txt.replace(
    "        self._digits_map: dict[str, int] = {}\n        self._scalar_redef_sync: dict[str, list[tuple[str, int, int, int]]] = {}",
    "        self._digits_map: dict[str, int] = {}\n        self._scalar_redef_sync = {}",
    1,
)

p.write_text(txt, encoding="utf-8")

# Verifica se sobrou algum hardcode de modulo
rest = [f"L{i}: {l.strip()}" for i, l in enumerate(txt.splitlines(), 1)
        if any(k in l for k in ('"DATEUTIL"', '"EOMPROC0"', "canon_88", "known_88", "WsNextStmtDate", "DO-BDAY"))]
print(f"[+] Hardcodes restantes em mea_vault_cobol.py: {len(rest)}")
for r in rest:
    print("  ", r)

# 4) Destila as 12 licoes COBOL->Go em cofre proprio (nao polui o DB Python!)
licoes = [
    {"tokens": ["cobol", "level_88", "scalar_01"], "rule_ids": ["cobol_go:register_scalar_88"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "copy", "replacing"], "rule_ids": ["cobol_go:expand_copy_replacing"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "redefines", "scalar_struct"], "rule_ids": ["cobol_go:sync_scalar_struct_redefines"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "redefines", "occurs_table"], "rule_ids": ["cobol_go:populate_redefines_array"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "qualified_of", "comparison"], "rule_ids": ["cobol_go:use_safe_of_separator"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "string_cmp", "trailing_spaces"], "rule_ids": ["cobol_go:trim_right_string_eq"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "call", "double_pointer"], "rule_ids": ["cobol_go:reflect_deref_loop"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "fixed_point", "multi_scale"], "rule_ids": ["cobol_go:big_rat_compute_rescale"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "integer_of_date", "go_duration_overflow"], "rule_ids": ["cobol_go:pure_int_jdn_math"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "current_date", "pic_widths"], "rule_ids": ["cobol_go:slice_current_date_by_pic"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "evaluate", "stacked_when"], "rule_ids": ["cobol_go:merge_empty_go_cases"], "reward": 10.0, "uses": 1},
    {"tokens": ["cobol", "value_decimal", "exit_paragraph"], "rule_ids": ["cobol_go:decimal_value_and_para_return"], "reward": 10.0, "uses": 1},
]
Path("_mea_qrag_cobol_go_v1.json").write_text(json.dumps(licoes, indent=2, ensure_ascii=False), encoding="utf-8")

web_doc = Path("meu_cofre_mea/webDoc/cobol_go_licoes_vault_cbs.txt")
web_doc.parent.mkdir(parents=True, exist_ok=True)
web_doc.write_text(
    "\n=== BLOCO ===\n".join([
        "LICOES DESTILADAS DE MIGRACAO COBOL -> GO (VAULT-CBS 612/612)",
        "Niveis 88 em campos 01 escalares devem ser registrados no sym_map igual campos dentro de grupos.",
        "COPY ... REPLACING ==OLD== BY ==NEW== deve ser expandido antes do parsing da DATA DIVISION.",
        "REDEFINES entre escalar numerico (ex: PIC 9(8)) e struct de inteiros (4/2/2) exige sync bidirecional por divisores de potencia de 10.",
        "Separadores de referencia qualificada (FIELD OF STRUCT) nao podem usar '>' ou ':' (use __OF__).",
        "Comparacoes de string COBOL ignoram espacos a direita: use strings.TrimRight(a, \" \") == strings.TrimRight(b, \" \").",
        "Em CALLs encadeados em Go, collectLeafVals precisa de 'for v.Kind() == reflect.Ptr' para desreferenciar ponteiros duplos.",
        "FUNCTION INTEGER-OF-DATE nao pode usar time.Sub em Go (overflow de time.Duration acima de 292 anos desde 1601): use matematica inteira JDN.",
        "EVALUATE com WHENs empilhados vazios em COBOL deve ser fundido em 'case A, B, C:' em Go.",
        "EXIT PARAGRAPH deve gerar 'return' apenas da closure do paragrafo sem ativar goback.",
        "Clausula VALUE precisa aceitar literais decimais (ex: VALUE 0.05) e escalar por 10^scale.",
    ]),
    encoding="utf-8",
)
print("[+] 12 licoes destiladas em _mea_qrag_cobol_go_v1.json e meu_cofre_mea/webDoc/!")
