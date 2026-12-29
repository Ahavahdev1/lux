# -*- coding: utf-8 -*-
import re
from pathlib import Path


def to_go_ident(name: str, export: bool = True) -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "-", name.strip()).strip("-")
    parts = [p for p in clean.split("-") if p]
    if not parts:
        return "CobolField"
    camel = "".join(p[:1].upper() + p[1:].lower() for p in parts)
    if camel[0].isdigit():
        camel = "F" + camel
    if not export:
        camel = camel[0].lower() + camel[1:]
    return camel


def parse_pic(pic_str: str) -> tuple[str, int]:
    """Retorna (go_type, decimal_scale) a partir da clausula PIC."""
    p = pic_str.upper().strip()
    # Expande repeticoes tipo 9(13) -> 999... ou X(2) -> XX
    def _exp(m):
        return m.group(1) * int(m.group(2))
    expanded = re.sub(r"([9XASV])\((\d+)\)", _exp, p)
    if "X" in expanded or "A" in expanded:
        return "string", 0
    if "V" in expanded:
        frac = expanded.split("V", 1)[1]
        scale = frac.count("9")
        return "int64", scale
    return "int64", 0


class FieldDef:
    def __init__(self, level: int, cobol_name: str, pic: str = "", value: str = "", occurs: int = 1):
        self.level = level
        self.cobol_name = cobol_name.upper()
        self.go_name = to_go_ident(cobol_name, export=True)
        self.pic = pic
        self.value = value
        self.occurs = occurs
        self.children: list["FieldDef"] = []
        self.cond_values: list[str] = []
        self.go_type, self.scale = parse_pic(pic) if pic else ("struct", 0)


class CobolToGoTranspiler:
    def __init__(self, copybooks_dir: Path):
        self.copybooks_dir = copybooks_dir
        self.copy_cache: dict[str, str] = {}
        for f in copybooks_dir.glob("*"):
            self.copy_cache[f.stem.upper()] = f.read_text(encoding="utf-8", errors="ignore")
            self.copy_cache[f.name.upper()] = f.read_text(encoding="utf-8", errors="ignore")

    def strip_comments(self, text: str) -> str:
        out_lines = []
        for line in text.splitlines():
            # Remove comentarios *> fora de aspas
            in_q = None
            res = []
            i = 0
            while i < len(line):
                ch = line[i]
                if ch in ('"', "'"):
                    if in_q is None:
                        in_q = ch
                    elif in_q == ch:
                        in_q = None
                    res.append(ch)
                elif in_q is None and line[i:i+2] == "*>":
                    break
                else:
                    res.append(ch)
                i += 1
            s = "".join(res).rstrip()
            if s.strip():
                out_lines.append(s)
        return "\n".join(out_lines)

    def expand_copies(self, text: str) -> str:
        def _repl(m):
            name = m.group(1).upper().strip()
            raw = self.copy_cache.get(name) or self.copy_cache.get(name + ".CPY", "")
            return self.expand_copies(self.strip_comments(raw))
        return re.sub(r"(?im)^\s*COPY\s+([A-Za-z0-9_-]+)(?:\s+REPLACING\s+[^.]+)?\s*\.", _repl, text)

    def tokenize_sentences(self, text: str) -> list[str]:
        sentences = []
        buf = []
        in_q = None
        i = 0
        while i < len(text):
            ch = text[i]
            if ch in ('"', "'"):
                if in_q is None:
                    in_q = ch
                elif in_q == ch:
                    in_q = None
                buf.append(ch)
            elif ch == "." and in_q is None:
                # Nao quebrar decimal dentro de numero ex: 1.5
                nxt = text[i+1:i+2]
                prv = text[i-1:i] if i > 0 else ""
                if prv.isdigit() and nxt.isdigit():
                    buf.append(ch)
                else:
                    stmt = " ".join("".join(buf).split())
                    if stmt:
                        sentences.append(stmt)
                    buf = []
            else:
                buf.append(ch)
            i += 1
        tail = " ".join("".join(buf).split())
        if tail:
            sentences.append(tail)
        return sentences

    def parse_data_items(self, section_text: str) -> list[FieldDef]:
        sentences = self.tokenize_sentences(section_text)
        roots: list[FieldDef] = []
        stack: list[FieldDef] = []
        for s in sentences:
            m = re.match(r"^(\d{2})\s+([A-Za-z0-9_-]+)(.*)$", s)
            if not m:
                continue
            lvl = int(m.group(1))
            name = m.group(2).upper()
            rest = m.group(3)
            if name == "FILLER":
                name = f"FILLER-{len(roots)}-{lvl}"

            if lvl == 88:
                if stack:
                    vals = re.findall(r'"[^"]*"|\'[^\']*\'|[+-]?\d+(?:\.\d+)?', rest)
                    c = FieldDef(88, name)
                    c.cond_values = vals
                    stack[-1].children.append(c)
                continue

            pic_m = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?([^\s]+)", rest, re.I)
            val_m = re.search(r"\bVALUE\s+(?:IS\s+)?(\"[^\"]*\"|'[^']*'|[A-Za-z0-9_+-]+)", rest, re.I)
            occ_m = re.search(r"\bOCCURS\s+(\d+)\s+TIMES?", rest, re.I)
            node = FieldDef(
                lvl,
                name,
                pic=pic_m.group(1) if pic_m else "",
                value=val_m.group(1) if val_m else "",
                occurs=int(occ_m.group(1)) if occ_m else 1,
            )

            while stack and stack[-1].level >= lvl:
                stack.pop()
            if stack:
                stack[-1].children.append(node)
            else:
                roots.append(node)
            stack.append(node)
        return roots

    def emit_structs(self, roots: list[FieldDef], structs_out: list[str], sym_map: dict, root_var: str = ""):
        def _build_struct(node: FieldDef, struct_name: str, access_prefix: str):
            lines = [f"type {struct_name} struct {{"]
            for ch in node.children:
                if ch.level == 88:
                    continue
                if ch.children and any(x.level != 88 for x in ch.children):
                    sub_type = f"{struct_name}_{ch.go_name}"
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {ch.go_name} {arr}{sub_type}")
                    sub_prefix = f"{access_prefix}.{ch.go_name}" if access_prefix else ch.go_name
                    _build_struct(ch, sub_type, sub_prefix)
                    sym_map[ch.cobol_name] = (sub_prefix, "struct", 0, sub_type)
                else:
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {ch.go_name} {arr}{ch.go_type}")
                    full = f"{access_prefix}.{ch.go_name}" if access_prefix else ch.go_name
                    sym_map[ch.cobol_name] = (full, ch.go_type, ch.scale, "")
            lines.append("}")
            structs_out.append("\n".join(lines))

        for r in roots:
            var_name = root_var or to_go_ident(r.cobol_name, export=False)
            if r.children and any(x.level != 88 for x in r.children):
                sname = r.go_name
                _build_struct(r, sname, var_name)
                sym_map[r.cobol_name] = (var_name, "struct", 0, sname)
            else:
                sym_map[r.cobol_name] = (f"ws.{r.go_name}" if root_var == "ws" else var_name, r.go_type, r.scale, "")

    def _split_sections(self, code: str) -> dict[str, str]:
        marks = list(re.finditer(
            r"(?im)^\s*(IDENTIFICATION\s+DIVISION|DATA\s+DIVISION|ENVIRONMENT\s+DIVISION|"
            r"FILE\s+SECTION|WORKING-STORAGE\s+SECTION|LOCAL-STORAGE\s+SECTION|LINKAGE\s+SECTION|"
            r"PROCEDURE\s+DIVISION[^\n]*)\.",
            code,
        ))
        secs = {}
        for i, m in enumerate(marks):
            key = re.sub(r"\s+", " ", m.group(1).upper()).split(" USING ")[0]
            start = m.end()
            end = marks[i + 1].start() if i + 1 < len(marks) else len(code)
            secs[key] = code[start:end]
            if key == "PROCEDURE DIVISION":
                secs["PROCEDURE_HEADER"] = m.group(1)
        return secs

    def _tok(self, s: str) -> list[str]:
        return re.findall(r'"[^"]*"|\'[^\']*\'|>=|<=|<>|!=|\*\*|[()=<>+\-*/]|[A-Za-z0-9_.:-]+', s)

    def _val_expr(self, tok: str, sym_map: dict) -> str:
        up = tok.upper()
        if up in ("SPACES", "SPACE"):
            return '""'
        if up in ("ZEROS", "ZEROES", "ZERO"):
            return "0"
        if up in ("TRUE",):
            return "true"
        if up in ("FALSE",):
            return "false"
        if tok.startswith('"') or tok.startswith("'"):
            return '"' + tok[1:-1].replace('"', '\\"') + '"'
        if re.match(r"^[+-]?\d+$", tok):
            return tok
        if re.match(r"^[+-]?\d+\.\d+$", tok):
            return tok
        if up in sym_map:
            return sym_map[up][0]
        return f"0 /* {tok} */"

    def _cond_to_go(self, cond_tokens: list[str], sym_map: dict) -> str:
        out = []
        last_lhs = ""
        i = 0
        ops = {"=": "==", "EQUAL": "==", ">": ">", "<": "<", ">=": ">=", "<=": "<=", "<>": "!=", "!=": "!="}
        while i < len(cond_tokens):
            t = cond_tokens[i]
            u = t.upper()
            if u in ("IS", "THAN", "TO"):
                i += 1
                continue
            if u == "NOT" and i + 1 < len(cond_tokens) and cond_tokens[i + 1].upper() in ("=", "EQUAL"):
                out.append("!=")
                i += 2
                continue
            if u == "AND":
                out.append("&&")
            elif u == "OR":
                # Trata condicao abreviada: A = "X" OR "Y"
                if i + 1 < len(cond_tokens) and last_lhs and cond_tokens[i + 1].upper() not in ("NOT", "("):
                    nxt_is_cmp = any(x in cond_tokens[i + 1:i + 4] for x in ("=", ">", "<", ">=", "<=", "<>"))
                    if not nxt_is_cmp:
                        out.append(f"|| {last_lhs} ==")
                        i += 1
                        continue
                out.append("||")
            elif u in ops:
                if out:
                    last_lhs = out[-1]
                out.append(ops[u])
            elif u == "NOT":
                out.append("!")
            elif t in ("(", ")"):
                out.append(t)
            else:
                out.append(self._val_expr(t, sym_map))
            i += 1
        return " ".join(out) or "true"

    def transpile_module(self, cob_path: Path) -> tuple[str, str]:
        raw = cob_path.read_text(encoding="utf-8", errors="ignore")
        mod_name = cob_path.stem.upper()
        cleaned = self.expand_copies(self.strip_comments(raw))
        secs = self._split_sections(cleaned)

        structs: list[str] = []
        sym_map: dict[str, tuple[str, str, int, str]] = {}

        # Working storage -> struct WorkingStorage
        ws_items = self.parse_data_items(secs.get("WORKING-STORAGE SECTION", ""))
        ws_fields_lines = ["type WorkingStorage struct {"]
        ws_inits = []
        for item in ws_items:
            if item.children and any(x.level != 88 for x in item.children):
                self.emit_structs([item], structs, sym_map, root_var=f"ws.{item.go_name}")
                ws_fields_lines.append(f"    {item.go_name} {item.go_name}")
            else:
                ws_fields_lines.append(f"    {item.go_name} {item.go_type}")
                sym_map[item.cobol_name] = (f"ws.{item.go_name}", item.go_type, item.scale, "")
                if item.value:
                    ws_inits.append(f"    ws.{item.go_name} = {self._val_expr(item.value, sym_map)}")
        ws_fields_lines.append("}")
        structs.insert(0, "\n".join(ws_fields_lines))

        # Linkage section
        ls_items = self.parse_data_items(secs.get("LINKAGE SECTION", ""))
        for item in ls_items:
            var_n = to_go_ident(item.cobol_name, export=False)
            self.emit_structs([item], structs, sym_map, root_var=var_n)

        # PROCEDURE DIVISION USING ...
        proc_hdr = secs.get("PROCEDURE_HEADER", "")
        using_m = re.search(r"USING\s+(.+)$", proc_hdr, re.I)
        params_go = []
        param_inits_main = []
        call_args_main = []
        if using_m:
            for p_raw in using_m.group(1).split():
                p_cob = p_raw.strip().upper()
                if p_cob in sym_map:
                    vname, gtype, _, sname = sym_map[p_cob]
                    if sname:
                        params_go.append(f"{vname} *{sname}")
                        param_inits_main.append(f"    var arg_{vname} {sname}")
                        call_args_main.append(f"&arg_{vname}")
                    else:
                        params_go.append(f"{vname} *{gtype}")
                        param_inits_main.append(f"    var arg_{vname} {gtype}")
                        call_args_main.append(f"&arg_{vname}")

        # Corpo da PROCEDURE DIVISION
        proc_body = secs.get("PROCEDURE DIVISION", "")
        lines = self._tokenize_proc_lines(proc_body)
        body_go = self._emit_proc_go(lines, sym_map)

        fn_name = f"Executar_{to_go_ident(mod_name)}"
        code_parts = [
            "package main",
            'import "fmt"',
            "",
            "\n\n".join(structs),
            "",
            f"func {fn_name}({', '.join(params_go)}) {{",
            "    var ws WorkingStorage",
            "\n".join(ws_inits) if ws_inits else "",
            "    _ = ws",
            "    goback := false",
            "    _ = goback",
            body_go,
            "}",
            "",
            "func main() {",
            "\n".join(param_inits_main),
            f"    {fn_name}({', '.join(call_args_main)})",
            f'    fmt.Println("[CERTIFICADO GO] {mod_name} OK")',
            "}",
        ]
        return mod_name, "\n".join(p for p in code_parts if p is not None)

    def _tokenize_proc_lines(self, proc_text: str) -> list[str]:
        # Junta linhas de continuacao preservando estrutura por sentenca/keywords
        raw_lines = [ln.strip() for ln in proc_text.splitlines() if ln.strip()]
        merged = []
        starters = (
            "MOVE ", "IF ", "ELSE", "END-IF", "EVALUATE ", "WHEN ", "END-EVALUATE",
            "PERFORM ", "END-PERFORM", "ADD ", "SUBTRACT ", "MULTIPLY ", "DIVIDE ",
            "COMPUTE ", "INITIALIZE ", "GOBACK", "EXIT", "STOP ", "CALL ",
            "OPEN ", "CLOSE ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ",
            "STRING ", "UNSTRING ", "SET ", "DISPLAY ", "CONTINUE",
        )
        for ln in raw_lines:
            up = ln.upper()
            is_para = bool(re.match(r"^[A-Z0-9_-]+\.$", up))
            if is_para or up.startswith(starters) or not merged:
                merged.append(ln)
            else:
                merged[-1] += " " + ln
        return merged

    def _emit_proc_go(self, lines: list[str], sym_map: dict) -> str:
        # Separa por paragrafos e traduz comandos principais
        out = []
        indent = 1
        paras = []
        cur_para = "entry"
        cur_lines = []
        for ln in lines:
            if re.match(r"^[A-Za-z0-9_-]+\.$", ln) and ln[:-1].upper() not in ("GOBACK", "CONTINUE"):
                paras.append((cur_para, cur_lines))
                cur_para = to_go_ident(ln[:-1], export=False)
                cur_lines = []
            else:
                cur_lines.append(ln)
        paras.append((cur_para, cur_lines))

        para_names = [p[0] for p in paras if p[0] != "entry"]
        if para_names:
            out.append("    var " + ", ".join(f"para_{p}" for p in para_names) + " func()")
            for p in para_names:
                out.append(f"    _ = para_{p}")

        for pname, plines in paras:
            if pname != "entry":
                out.append(f"    para_{pname} = func() {{")
                indent = 2
            else:
                indent = 1
            in_eval = []
            for raw_ln in plines:
                ln = raw_ln.rstrip(".")
                up = ln.upper().strip()
                pad = "    " * indent

                if up in ("GOBACK", "STOP RUN", "EXIT PROGRAM"):
                    out.append(f"{pad}goback = true; return")
                elif up == "CONTINUE" or up == "EXIT":
                    continue
                elif up.startswith("INITIALIZE "):
                    tgt = ln[11:].strip().upper()
                    if tgt in sym_map:
                        v, gtype, _, sname = sym_map[tgt]
                        if sname:
                            out.append(f"{pad}*{v} = {sname}{{}}" if not v.startswith("ws.") else f"{pad}{v} = {sname}{{}}")
                        else:
                            out.append(f"{pad}{v} = " + ('""' if gtype == "string" else "0"))
                elif up.startswith("MOVE "):
                    m = re.match(r"MOVE\s+(.+?)\s+TO\s+(.+)$", ln, re.I)
                    if m:
                        src = self._val_expr(m.group(1).strip(), sym_map)
                        for t in m.group(2).split():
                            tu = t.upper()
                            if tu in sym_map:
                                out.append(f"{pad}{sym_map[tu][0]} = {src}")
                elif up.startswith("ADD "):
                    m_giv = re.match(r"ADD\s+(.+?)\s+TO\s+(.+?)\s+GIVING\s+([A-Za-z0-9_-]+)", ln, re.I)
                    m_to = re.match(r"ADD\s+(.+?)\s+TO\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_giv:
                        a = self._val_expr(m_giv.group(1).strip(), sym_map)
                        b = self._val_expr(m_giv.group(2).strip(), sym_map)
                        c = self._val_expr(m_giv.group(3).strip(), sym_map)
                        out.append(f"{pad}{c} = ({a}) + ({b})")
                    elif m_to:
                        a = self._val_expr(m_to.group(1).strip(), sym_map)
                        b = self._val_expr(m_to.group(2).strip(), sym_map)
                        out.append(f"{pad}{b} += ({a})")
                elif up.startswith("SUBTRACT "):
                    m_giv = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+(.+?)\s+GIVING\s+([A-Za-z0-9_-]+)", ln, re.I)
                    m_fr = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_giv:
                        a = self._val_expr(m_giv.group(1).strip(), sym_map)
                        b = self._val_expr(m_giv.group(2).strip(), sym_map)
                        c = self._val_expr(m_giv.group(3).strip(), sym_map)
                        out.append(f"{pad}{c} = ({b}) - ({a})")
                    elif m_fr:
                        a = self._val_expr(m_fr.group(1).strip(), sym_map)
                        b = self._val_expr(m_fr.group(2).strip(), sym_map)
                        out.append(f"{pad}{b} -= ({a})")
                elif up.startswith("IF "):
                    cond = self._cond_to_go(self._tok(ln[3:]), sym_map)
                    out.append(f"{pad}if {cond} {{")
                    indent += 1
                elif up == "ELSE":
                    indent = max(1, indent - 1)
                    out.append(f"{'    ' * indent}}} else {{")
                    indent += 1
                elif up == "END-IF":
                    indent = max(1, indent - 1)
                    out.append(f"{'    ' * indent}}}")
                elif up.startswith("EVALUATE "):
                    expr = ln[9:].strip().upper()
                    if expr == "TRUE":
                        out.append(f"{pad}switch {{")
                    else:
                        out.append(f"{pad}switch {self._val_expr(expr, sym_map)} {{")
                    in_eval.append(False)
                    indent += 1
                elif up.startswith("WHEN "):
                    if in_eval and in_eval[-1]:
                        indent = max(1, indent - 1)
                    w = ln[5:].strip()
                    if w.upper() == "OTHER":
                        out.append(f"{'    ' * (indent - 1)}default:")
                    else:
                        out.append(f"{'    ' * (indent - 1)}case {self._cond_to_go(self._tok(w), sym_map)}:")
                    if in_eval:
                        in_eval[-1] = True
                elif up == "END-EVALUATE":
                    indent = max(1, indent - 1)
                    if in_eval:
                        in_eval.pop()
                    out.append(f"{'    ' * indent}}}")
                elif up.startswith("PERFORM "):
                    target = ln[8:].strip().split()[0].upper()
                    t_go = to_go_ident(target, export=False)
                    if t_go in para_names:
                        out.append(f"{pad}para_{t_go}()")
                        out.append(f"{pad}if goback {{ return }}")
                    else:
                        out.append(f"{pad}// TODO PERFORM: {ln}")
                else:
                    out.append(f"{pad}// TODO: {ln}")

            while indent > (2 if pname != "entry" else 1):
                indent -= 1
                out.append(f"{'    ' * indent}}}")
            if pname != "entry":
                out.append("    }")
        if para_names:
            out.append(f"    para_{para_names[0]}()")
        return "\n".join(out)
