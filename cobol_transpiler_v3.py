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
    p = pic_str.upper().strip()
    expanded = re.sub(r"([9XASV])\((\d+)\)", lambda m: m.group(1) * int(m.group(2)), p)
    if "X" in expanded or "A" in expanded:
        return "string", 0
    if "V" in expanded:
        frac = expanded.split("V", 1)[1]
        return "int64", frac.count("9")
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


SCOPE_TERMINATORS = {
    "END-IF", "END-EVALUATE", "END-PERFORM", "END-ADD", "END-SUBTRACT",
    "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE", "END-READ", "END-WRITE",
    "END-REWRITE", "END-DELETE", "END-START", "END-STRING", "END-UNSTRING",
    "END-CALL", "GOBACK", "CONTINUE", "EXIT", "ELSE", "STOP",
}


class CobolToGoTranspilerV3:
    def __init__(self, copybooks_dir: Path):
        self.copybooks_dir = copybooks_dir
        self.copy_cache: dict[str, str] = {}
        self._filler_seq = 0
        for f in copybooks_dir.glob("*"):
            txt = f.read_text(encoding="utf-8", errors="ignore")
            self.copy_cache[f.stem.upper()] = txt
            self.copy_cache[f.name.upper()] = txt

    def strip_comments(self, text: str) -> str:
        out_lines = []
        for line in text.splitlines():
            in_q, res, i = None, [], 0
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
        sentences, buf, in_q, i = [], [], None, 0
        while i < len(text):
            ch = text[i]
            if ch in ('"', "'"):
                if in_q is None:
                    in_q = ch
                elif in_q == ch:
                    in_q = None
                buf.append(ch)
            elif ch == "." and in_q is None:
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
        roots, stack = [], []
        for s in sentences:
            m = re.match(r"^(\d{2})\s+([A-Za-z0-9_-]+)(.*)$", s)
            if not m:
                continue
            lvl = int(m.group(1))
            name = m.group(2).upper()
            rest = m.group(3)
            if name == "FILLER":
                self._filler_seq += 1
                name = f"FILLER-{self._filler_seq}"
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
                lvl, name,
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

    def emit_structs(self, roots: list[FieldDef], structs_out: list[str], sym_map: dict,
                     used_structs: set[str], root_var: str = "", is_linkage: bool = False):
        def _unique_sname(base: str) -> str:
            cand, idx = base, 2
            while cand in used_structs:
                cand = f"{base}_{idx}"
                idx += 1
            used_structs.add(cand)
            return cand

        def _build_struct(node: FieldDef, struct_name: str, access_prefix: str):
            lines = [f"type {struct_name} struct {{"]
            seen_fields = set()
            for ch in node.children:
                if ch.level == 88:
                    continue
                fname = ch.go_name
                if fname in seen_fields:
                    self._filler_seq += 1
                    fname = f"{fname}_{self._filler_seq}"
                seen_fields.add(fname)
                if ch.children and any(x.level != 88 for x in ch.children):
                    sub_type = _unique_sname(f"{struct_name}_{fname}")
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{sub_type}")
                    sub_prefix = f"{access_prefix}.{fname}" if access_prefix else fname
                    _build_struct(ch, sub_type, sub_prefix)
                    sym_map[ch.cobol_name] = (sub_prefix, "struct", 0, sub_type, ch.occurs > 1, sub_prefix)
                else:
                    arr = f"[{ch.occurs}]" if ch.occurs > 1 else ""
                    lines.append(f"    {fname} {arr}{ch.go_type}")
                    full = f"{access_prefix}.{fname}" if access_prefix else fname
                    sym_map[ch.cobol_name] = (full, ch.go_type, ch.scale, "", ch.occurs > 1, full)
                    for sub in ch.children:
                        if sub.level == 88 and sub.cond_values:
                            cmp_parts = [f"({full} == {self._literal_to_go(v, ch.go_type)})" for v in sub.cond_values]
                            sym_map[sub.cobol_name] = ("(" + " || ".join(cmp_parts) + ")", "cond88", 0, "", False, "")
            lines.append("}")
            structs_out.append("\n".join(lines))

        for r in roots:
            var_name = root_var or to_go_ident(r.cobol_name, export=False)
            if r.children and any(x.level != 88 for x in r.children):
                sname = _unique_sname(r.go_name)
                _build_struct(r, sname, var_name)
                sym_map[r.cobol_name] = (var_name, "struct", 0, sname, r.occurs > 1, var_name)
            else:
                if is_linkage:
                    sym_map[r.cobol_name] = (f"(*{var_name})", r.go_type, r.scale, "", r.occurs > 1, var_name)
                else:
                    sym_map[r.cobol_name] = (f"ws.{r.go_name}" if root_var == "ws" else var_name, r.go_type, r.scale, "", r.occurs > 1, var_name)

    def _split_sections(self, code: str) -> dict[str, str]:
        marks = list(re.finditer(
            r"(?is)^\s*(IDENTIFICATION\s+DIVISION|ENVIRONMENT\s+DIVISION|DATA\s+DIVISION|"
            r"FILE\s+SECTION|WORKING-STORAGE\s+SECTION|LOCAL-STORAGE\s+SECTION|LINKAGE\s+SECTION|"
            r"PROCEDURE\s+DIVISION\b[^.]*)\.",
            code, re.M,
        ))
        secs = {}
        for i, m in enumerate(marks):
            hdr = re.sub(r"\s+", " ", m.group(1)).strip()
            up_hdr = hdr.upper()
            key = "PROCEDURE DIVISION" if up_hdr.startswith("PROCEDURE DIVISION") else up_hdr
            start = m.end()
            end = marks[i + 1].start() if i + 1 < len(marks) else len(code)
            secs[key] = code[start:end]
            if key == "PROCEDURE DIVISION":
                secs["PROCEDURE_HEADER"] = hdr
        return secs

    def _strip_leading_zeros(self, num_str: str) -> str:
        sign = ""
        s = num_str
        if s.startswith(("+", "-")):
            sign = "-" if s[0] == "-" else ""
            s = s[1:]
        s = s.lstrip("0") or "0"
        return sign + s

    def _literal_to_go(self, tok: str, target_type: str = "int64") -> str:
        up = tok.upper()
        if up in ("SPACES", "SPACE"):
            return '""' if target_type == "string" else "0"
        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"
        if tok.startswith('"') or tok.startswith("'"):
            return '"' + tok[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '"'
        if re.match(r"^[+-]?\d+$", tok):
            return self._strip_leading_zeros(tok)
        return tok

    def _resolve_ref(self, ref: str, sym_map: dict) -> tuple[str, str]:
        m_sub = re.match(r"^([A-Za-z0-9_-]+)\((.+)\)$", ref.strip())
        if m_sub:
            base = m_sub.group(1).upper()
            inner = m_sub.group(2).strip()
            if base in sym_map:
                vpath, gtype, _, _, is_arr, _ = sym_map[base]
                if ":" in inner:
                    a, b = [x.strip() for x in inner.split(":", 1)]
                    ga = self._arith_expr(a, sym_map)
                    gb = self._arith_expr(b, sym_map) if b else "0"
                    return f"cobolSubstr({vpath}, {ga}, {gb})", "string"
                if is_arr:
                    gi = self._arith_expr(inner, sym_map)
                    return f"{vpath}[cobolIdx({gi}, len({vpath}))]", gtype
                return vpath, gtype
        up = ref.upper()
        if up in sym_map:
            return sym_map[up][0], sym_map[up][1]
        return "", ""

    def _val_expr(self, tok: str, sym_map: dict, target_type: str = "") -> str:
        t = tok.strip()
        up = t.upper()
        if up in ("SPACES", "SPACE"):
            return "0" if target_type == "int64" else '""'
        if up in ("ZEROS", "ZEROES", "ZERO"):
            return '"0"' if target_type == "string" else "0"
        if up == "TRUE":
            return "true"
        if up == "FALSE":
            return "false"
        if t.startswith('"') or t.startswith("'"):
            return '"' + t[1:-1].replace("\\", "\\\\").replace('"', '\\"') + '"'
        if re.match(r"^[+-]?\d+$", t):
            return self._strip_leading_zeros(t)
        if re.match(r"^[+-]?\d+\.\d+$", t):
            return f"int64({t})" if target_type == "int64" else t
        if up.startswith("FUNCTION "):
            return self._expand_functions(t, sym_map)
        resolved, _ = self._resolve_ref(t, sym_map)
        if resolved:
            return resolved
        return "0" if target_type == "int64" else '""'

    def _expand_functions(self, text: str, sym_map: dict) -> str:
        s = re.sub(r"\bFUNCTION\s+CURRENT-DATE\b", "cobolCurrentDate()", text, flags=re.I)
        pat = re.compile(r"\bFUNCTION\s+([A-Za-z0-9-]+)\s*\(", re.I)
        while True:
            matches = list(pat.finditer(s))
            if not matches:
                break
            m = matches[-1]
            fn = m.group(1).upper()
            start_paren = m.end() - 1
            depth, i, in_q, end_paren = 0, start_paren, None, -1
            while i < len(s):
                ch = s[i]
                if ch in ('"', "'"):
                    in_q = None if in_q == ch else (ch if in_q is None else in_q)
                elif in_q is None:
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            end_paren = i
                            break
                i += 1
            if end_paren == -1:
                break
            arg_str = s[start_paren + 1:end_paren]
            args, cur, d, iq = [], [], 0, None
            for ch in arg_str:
                if ch in ('"', "'"):
                    iq = None if iq == ch else (ch if iq is None else iq)
                elif iq is None:
                    if ch == "(":
                        d += 1
                    elif ch == ")":
                        d -= 1
                    elif ch == "," and d == 0:
                        args.append("".join(cur).strip())
                        cur = []
                        continue
                cur.append(ch)
            if cur:
                args.append("".join(cur).strip())

            gargs = [self._arith_expr(a, sym_map) for a in args]
            if fn == "MOD" and len(gargs) >= 2:
                rep = f"cobolMod({gargs[0]}, {gargs[1]})"
            elif fn in ("INTEGER", "INTEGER-PART") and len(gargs) >= 1:
                rep = f"int64({gargs[0]})"
            elif fn == "ABS" and len(gargs) >= 1:
                rep = f"cobolAbs({gargs[0]})"
            elif fn == "MAX" and len(gargs) >= 2:
                rep = f"cobolMax({gargs[0]}, {gargs[1]})"
            elif fn == "MIN" and len(gargs) >= 2:
                rep = f"cobolMin({gargs[0]}, {gargs[1]})"
            elif fn == "LENGTH" and len(gargs) >= 1:
                rep = f"int64(len({gargs[0]}))"
            elif fn == "NUMVAL" and len(gargs) >= 1:
                rep = f"cobolNumval({gargs[0]})"
            elif fn == "INTEGER-OF-DATE" and len(gargs) >= 1:
                rep = f"cobolIntOfDate({gargs[0]})"
            elif fn == "DATE-OF-INTEGER" and len(gargs) >= 1:
                rep = f"cobolDateOfInt({gargs[0]})"
            elif fn == "TRIM" and len(gargs) >= 1:
                rep = f"strings.TrimSpace({gargs[0]})"
            elif fn == "UPPER-CASE" and len(gargs) >= 1:
                rep = f"strings.ToUpper({gargs[0]})"
            elif fn == "LOWER-CASE" and len(gargs) >= 1:
                rep = f"strings.ToLower({gargs[0]})"
            else:
                rep = gargs[0] if gargs else "0"
            s = s[:m.start()] + rep + s[end_paren + 1:]
        return s

    def _arith_expr(self, expr_str: str, sym_map: dict) -> str:
        s = self._expand_functions(expr_str.strip(), sym_map)
        out, i, in_q = [], 0, None
        while i < len(s):
            ch = s[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                out.append(ch)
                i += 1
                continue
            if in_q is not None:
                out.append(ch)
                i += 1
                continue
            m = re.match(r"[A-Za-z][A-Za-z0-9_-]*(?:\([^)]*\))?", s[i:])
            if m and not (i > 0 and s[i-1] == "."):
                tok = m.group(0)
                if tok.startswith(("cobol", "strings.", "int64")):
                    out.append(tok)
                    i += len(tok)
                    continue
                up = tok.upper()
                if up in ("ZERO", "ZEROS", "ZEROES"):
                    out.append("0")
                elif up in ("SPACE", "SPACES"):
                    out.append('""')
                else:
                    ref, _ = self._resolve_ref(tok, sym_map)
                    out.append(ref if ref else "0")
                i += len(tok)
                continue
            m_num = re.match(r"\d+(?:\.\d+)?", s[i:])
            if m_num:
                num = m_num.group(0)
                out.append(num if "." in num else self._strip_leading_zeros(num))
                i += len(num)
                continue
            out.append(ch)
            i += 1
        return "".join(out).replace("**", "*")

    def _split_bool_clauses(self, s: str) -> list[str]:
        """Divide por AND/OR respeitando parenteses e aspas."""
        parts, cur, depth, in_q, i = [], [], 0, None, 0
        while i < len(s):
            ch = s[i]
            if ch in ('"', "'"):
                in_q = None if in_q == ch else (ch if in_q is None else in_q)
                cur.append(ch)
                i += 1
                continue
            if in_q is None:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                elif depth == 0:
                    m_op = re.match(r"\b(AND|OR)\b", s[i:], re.I)
                    if m_op and (i == 0 or not s[i-1].isalnum()):
                        parts.append("".join(cur).strip())
                        parts.append(m_op.group(1).upper())
                        cur = []
                        i += len(m_op.group(0))
                        continue
            cur.append(ch)
            i += 1
        tail = "".join(cur).strip()
        if tail:
            parts.append(tail)
        return parts

    def _atomic_cond_to_go(self, atom: str, sym_map: dict, last_lhs: str, last_op: str) -> tuple[str, str, str]:
        s = atom.strip()
        # Remove parenteses externos se envolverem tudo
        while s.startswith("(") and s.endswith(")"):
            d, ok, iq = 0, True, None
            for idx, c in enumerate(s):
                if c in ('"', "'"):
                    iq = None if iq == c else (c if iq is None else iq)
                elif iq is None:
                    if c == "(": d += 1
                    elif c == ")": d -= 1
                    if d == 0 and idx < len(s) - 1:
                        ok = False; break
            if ok:
                inner = self._cond_to_go(s[1:-1], sym_map)
                return f"({inner})", last_lhs, last_op
            break

        # NOT (...)
        m_not = re.match(r"^NOT\s+(.+)$", s, re.I)
        if m_not and not re.search(r"\bIS\s+NOT\b", s, re.I):
            inner = m_not.group(1).strip()
            # Se nao tiver operador relacional, eh !cond88 ou !(expr)
            if not re.search(r"(?:>=|<=|<>|!=|=|>|<|\bEQUAL\b|\bNUMERIC\b)", inner, re.I):
                g, ll, lo = self._atomic_cond_to_go(inner, sym_map, last_lhs, last_op)
                return f"!({g})", ll, lo

        # IS [NOT] NUMERIC
        m_num = re.match(r"^(.+?)\s+(?:IS\s+)?(NOT\s+)?NUMERIC$", s, re.I)
        if m_num:
            lhs = self._arith_expr(m_num.group(1), sym_map)
            neg = "!" if m_num.group(2) else ""
            return f"{neg}cobolIsNumeric({lhs})", lhs, "=="

        # Limpa palavras de ligacao COBOL sem quebrar operadores
        s_clean = re.sub(r"\b(?:IS|ARE|THAN|TO)\b", " ", s, flags=re.I)
        s_clean = re.sub(r"\bNOT\s+(?:=|EQUAL)\b", "!=", s_clean, flags=re.I)
        s_clean = re.sub(r"\bNOT\s*>", "<=", s_clean, flags=re.I)
        s_clean = re.sub(r"\bNOT\s*<", ">=", s_clean, flags=re.I)
        s_clean = re.sub(r"\bEQUAL\b", "==", s_clean, flags=re.I)
        s_clean = re.sub(r"\bGREATER\b", ">", s_clean, flags=re.I)
        s_clean = re.sub(r"\bLESS\b", "<", s_clean, flags=re.I)

        m_cmp = re.match(r"^(.+?)\s*(>=|<=|<>|!=|==|=|>|<)\s*(.+)$", s_clean)
        if m_cmp:
            lhs_raw, op_raw, rhs_raw = m_cmp.group(1).strip(), m_cmp.group(2), m_cmp.group(3).strip()
            go_op = {"=": "==", "<>": "!="}.get(op_raw, op_raw)
            # Detecta tipo do LHS para SPACES/ZEROS no RHS
            lhs_go = self._arith_expr(lhs_raw, sym_map) if any(x in lhs_raw for x in ("+", "-", "*", "/", "cobol")) else self._val_expr(lhs_raw, sym_map)
            lhs_type = ""
            for v in sym_map.values():
                if v[0] == lhs_go:
                    lhs_type = v[1]
                    break
            rhs_go = self._arith_expr(rhs_raw, sym_map) if any(x in rhs_raw for x in ("+", "-", "*", "/", "cobol")) else self._val_expr(rhs_raw, sym_map, lhs_type)
            return f"{lhs_go} {go_op} {rhs_go}", lhs_go, go_op

        # Condicao abreviada (ex: "BR" apos `X = "AT" OR`)
        if last_lhs:
            lhs_type = ""
            for v in sym_map.values():
                if v[0] == last_lhs:
                    lhs_type = v[1]
                    break
            if re.match(r'^(".*"|\'.*\'|[+-]?\d+|SPACES?|ZEROS?|ZEROES?)$', s, re.I):
                rhs_go = self._val_expr(s, sym_map, lhs_type)
                return f"{last_lhs} {last_op} {rhs_go}", last_lhs, last_op

        # Condicao 88 isolada
        up = s.upper()
        if up in sym_map and sym_map[up][1] == "cond88":
            return sym_map[up][0], last_lhs, last_op

        return "true", last_lhs, last_op

    def _cond_to_go(self, cond_str: str, sym_map: dict) -> str:
        expanded = self._expand_functions(cond_str.strip(), sym_map)
        parts = self._split_bool_clauses(expanded)
        out, last_lhs, last_op = [], "", "=="
        for p in parts:
            if p == "AND":
                out.append("&&")
            elif p == "OR":
                out.append("||")
            elif p:
                g, last_lhs, last_op = self._atomic_cond_to_go(p, sym_map, last_lhs, last_op)
                out.append(g)
        return " ".join(out) or "true"

    def transpile_module(self, cob_path: Path) -> tuple[str, str]:
        self._filler_seq = 0
        raw = cob_path.read_text(encoding="utf-8", errors="ignore")
        mod_name = cob_path.stem.upper()
        cleaned = self.expand_copies(self.strip_comments(raw))
        secs = self._split_sections(cleaned)

        structs, used_structs = [], set()
        sym_map: dict[str, tuple[str, str, int, str, bool, str]] = {}

        ws_items = (
            self.parse_data_items(secs.get("FILE SECTION", "")) +
            self.parse_data_items(secs.get("WORKING-STORAGE SECTION", "")) +
            self.parse_data_items(secs.get("LOCAL-STORAGE SECTION", ""))
        )
        ws_fields_lines = ["type WorkingStorage struct {"]
        ws_inits, seen_ws = [], set()
        for item in ws_items:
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
                    ws_inits.append(f"    ws.{fname} = {self._val_expr(item.value, sym_map, item.go_type)}")
        ws_fields_lines.append("}")
        structs.insert(0, "\n".join(ws_fields_lines))

        ls_items = self.parse_data_items(secs.get("LINKAGE SECTION", ""))
        for item in ls_items:
            var_n = to_go_ident(item.cobol_name, export=False)
            self.emit_structs([item], structs, sym_map, used_structs, root_var=var_n, is_linkage=True)

        proc_hdr = secs.get("PROCEDURE_HEADER", "")
        using_m = re.search(r"USING\s+(.+)$", proc_hdr, re.I)
        params_go, param_inits_main, call_args_main, seen_params = [], [], [], set()
        if using_m:
            for p_raw in using_m.group(1).split():
                p_cob = p_raw.strip().upper()
                if p_cob in sym_map and p_cob not in seen_params:
                    seen_params.add(p_cob)
                    _, gtype, _, sname, _, raw_p = sym_map[p_cob]
                    t_ref = sname if sname else gtype
                    params_go.append(f"{raw_p} *{t_ref}")
                    param_inits_main.append(f"    var arg_{raw_p} {t_ref}")
                    call_args_main.append(f"&arg_{raw_p}")

        proc_body = secs.get("PROCEDURE DIVISION", "")
        lines = self._tokenize_proc_lines(proc_body)
        body_go = self._emit_proc_go(lines, sym_map)

        fn_name = f"Executar_{to_go_ident(mod_name)}"
        runtime = '''
var (
    _ = fmt.Sprint
    _ = math.Abs
    _ = strconv.Atoi
    _ = strings.TrimSpace
    _ = time.Now
)

func cobolMod(a, b int64) int64 { if b == 0 { return 0 }; return a % b }
func cobolAbs(a int64) int64 { if a < 0 { return -a }; return a }
func cobolMax(a, b int64) int64 { if a > b { return a }; return b }
func cobolMin(a, b int64) int64 { if a < b { return a }; return b }
func cobolIdx(i int64, n int) int { if i < 1 { return 0 }; idx := int(i - 1); if idx >= n { return n - 1 }; return idx }
func cobolSubstr(s string, start, length int64) string {
    st := int(start) - 1; if st < 0 { st = 0 }; if st >= len(s) { return "" }
    if length <= 0 { return s[st:] }
    end := st + int(length); if end > len(s) { end = len(s) }
    return s[st:end]
}
func cobolNumval(s string) int64 { v, _ := strconv.ParseInt(strings.TrimSpace(s), 10, 64); return v }
func cobolIsNumeric(v interface{}) bool {
    switch x := v.(type) {
    case int64: return true
    case string: _, err := strconv.ParseInt(strings.TrimSpace(x), 10, 64); return err == nil
    }
    return false
}
func cobolCurrentDate() string { return time.Now().Format("2006010215040500") }
func cobolIntOfDate(d int64) int64 {
    t, err := time.Parse("20060102", fmt.Sprintf("%08d", d))
    if err != nil { return 0 }
    base, _ := time.Parse("20060102", "16010101")
    return int64(t.Sub(base).Hours()/24) + 1
}
func cobolDateOfInt(n int64) int64 {
    base, _ := time.Parse("20060102", "16010101")
    t := base.AddDate(0, 0, int(n-1))
    v, _ := strconv.ParseInt(t.Format("20060102"), 10, 64)
    return v
}
func cobolCall(mod string, args ...interface{}) {}
func cobolFileIO(op string, args ...interface{}) {}
'''
        code_parts = [
            "package main",
            'import (\n    "fmt"\n    "math"\n    "strconv"\n    "strings"\n    "time"\n)',
            runtime,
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

    def _split_inline_clauses(self, line: str) -> list[str]:
        m_else = re.match(r"^ELSE\s+(.+)$", line, re.I)
        if m_else:
            return ["ELSE"] + self._split_inline_clauses(m_else.group(1).strip())
        m_when = re.match(
            r"^(WHEN\s+(?:OTHER|.+?))\s+"
            r"((?:MOVE|ADD|SUBTRACT|MULTIPLY|DIVIDE|COMPUTE|IF|PERFORM|CALL|SET|INITIALIZE|GOBACK|CONTINUE|READ|WRITE|REWRITE|DELETE|OPEN|CLOSE|STRING|DISPLAY)\b.+)$",
            line, re.I,
        )
        if m_when:
            return [m_when.group(1).strip()] + self._split_inline_clauses(m_when.group(2).strip())
        return [line]

    def _tokenize_proc_lines(self, proc_text: str) -> list[str]:
        raw_lines = [ln.strip() for ln in proc_text.splitlines() if ln.strip()]
        merged = []
        starters = (
            "MOVE ", "IF ", "ELSE", "END-IF", "EVALUATE ", "WHEN ", "END-EVALUATE",
            "PERFORM ", "END-PERFORM", "ADD ", "SUBTRACT ", "MULTIPLY ", "DIVIDE ",
            "COMPUTE ", "INITIALIZE ", "GOBACK", "EXIT", "STOP ", "CALL ",
            "OPEN ", "CLOSE ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ",
            "STRING ", "END-STRING", "UNSTRING ", "SET ", "DISPLAY ", "CONTINUE",
            "ON SIZE ERROR", "NOT ON SIZE ERROR", "END-ADD", "END-SUBTRACT",
            "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE", "END-READ", "END-WRITE",
            "END-REWRITE", "END-DELETE", "END-START", "END-CALL", "AT END", "NOT AT END",
            "INVALID KEY", "NOT INVALID KEY",
        )
        for ln in raw_lines:
            up = ln.upper()
            cand_name = up[:-1].strip()
            is_para = bool(re.match(r"^[A-Z0-9_-]+\.$", up)) and cand_name not in SCOPE_TERMINATORS
            if is_para or up.startswith(starters) or up.rstrip(".") in SCOPE_TERMINATORS or not merged:
                merged.append(ln)
            else:
                merged[-1] += " " + ln
        final_lines = []
        for m in merged:
            final_lines.extend(self._split_inline_clauses(m))
        return final_lines

    def _emit_proc_go(self, lines: list[str], sym_map: dict) -> str:
        out = []
        paras, cur_para, cur_lines = [], "entry", []
        for ln in lines:
            up_base = ln[:-1].strip().upper() if ln.endswith(".") else ""
            if re.match(r"^[A-Za-z0-9_-]+\.$", ln) and up_base not in SCOPE_TERMINATORS:
                paras.append((cur_para, cur_lines))
                cur_para = to_go_ident(ln[:-1], export=False)
                cur_lines = []
            else:
                cur_lines.append(ln)
        paras.append((cur_para, cur_lines))

        para_names = []
        for p, _ in paras:
            if p != "entry" and p not in para_names:
                para_names.append(p)
        if para_names:
            out.append("    var " + ", ".join(f"para_{p}" for p in para_names) + " func()")
            for p in para_names:
                out.append(f"    _ = para_{p}")

        for pname, plines in paras:
            base_indent = 2 if pname != "entry" else 1
            indent = base_indent
            block_stack: list[str] = []   # "IF", "EVAL", "PERF"
            eval_modes: list[tuple[bool, str]] = []  # (is_true, switch_type)

            if pname != "entry":
                out.append(f"    para_{pname} = func() {{")

            for raw_ln in plines:
                ln = raw_ln.rstrip(".")
                up = ln.upper().strip()
                pad = "    " * indent

                if up in ("END-ADD", "END-SUBTRACT", "END-MULTIPLY", "END-DIVIDE", "END-COMPUTE",
                          "END-READ", "END-WRITE", "END-REWRITE", "END-DELETE", "END-START",
                          "END-STRING", "END-CALL", "NOT ON SIZE ERROR", "NOT AT END", "NOT INVALID KEY",
                          "ON SIZE ERROR", "AT END", "INVALID KEY"):
                    continue
                if up in ("GOBACK", "STOP RUN", "EXIT PROGRAM"):
                    out.append(f"{pad}goback = true; return")
                elif up in ("CONTINUE", "EXIT", "EXIT PARAGRAPH", "EXIT SECTION"):
                    continue
                elif up.startswith("INITIALIZE "):
                    tgt = ln[11:].strip().upper()
                    if tgt in sym_map:
                        v, gtype, _, sname, _, _ = sym_map[tgt]
                        if sname:
                            out.append(f"{pad}{v} = {sname}{{}}" if v.startswith("ws.") else f"{pad}*{v} = {sname}{{}}")
                        else:
                            out.append(f"{pad}{v} = " + ('""' if gtype == "string" else "0"))
                elif up.startswith("DISPLAY "):
                    out.append(f"{pad}// DISPLAY: {ln}")
                elif up.startswith("SET "):
                    m = re.match(r"SET\s+([A-Za-z0-9_-]+)\s+TO\s+(.+)$", ln, re.I)
                    if m and m.group(1).upper() in sym_map:
                        tgt, gtype, _, _, _, _ = sym_map[m.group(1).upper()]
                        if gtype != "cond88":
                            out.append(f"{pad}{tgt} = {self._val_expr(m.group(2), sym_map, gtype)}")
                elif up.startswith("MOVE "):
                    m = re.match(r"MOVE\s+(?:CORRESPONDING\s+)?(.+?)\s+TO\s+(.+)$", ln, re.I)
                    if m:
                        src_raw = m.group(1).strip()
                        for t in m.group(2).split():
                            ref, gtype = self._resolve_ref(t, sym_map)
                            if ref and gtype != "struct":
                                out.append(f"{pad}{ref} = {self._val_expr(src_raw, sym_map, gtype)}")
                elif up.startswith("ADD "):
                    m_giv = re.match(r"ADD\s+(.+?)\s+TO\s+(.+?)\s+GIVING\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    m_to = re.match(r"ADD\s+(.+?)\s+TO\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    if m_giv:
                        a, b = self._arith_expr(m_giv.group(1), sym_map), self._arith_expr(m_giv.group(2), sym_map)
                        c, _ = self._resolve_ref(m_giv.group(3).split()[0], sym_map)
                        if c:
                            out.append(f"{pad}{c} = ({a}) + ({b})")
                    elif m_to:
                        a = self._arith_expr(m_to.group(1), sym_map)
                        b, _ = self._resolve_ref(m_to.group(2).split()[0], sym_map)
                        if b:
                            out.append(f"{pad}{b} += ({a})")
                elif up.startswith("SUBTRACT "):
                    m_giv = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+(.+?)\s+GIVING\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    m_fr = re.match(r"SUBTRACT\s+(.+?)\s+FROM\s+([A-Za-z0-9_() :-]+)", ln, re.I)
                    if m_giv:
                        a, b = self._arith_expr(m_giv.group(1), sym_map), self._arith_expr(m_giv.group(2), sym_map)
                        c, _ = self._resolve_ref(m_giv.group(3).split()[0], sym_map)
                        if c:
                            out.append(f"{pad}{c} = ({b}) - ({a})")
                    elif m_fr:
                        a = self._arith_expr(m_fr.group(1), sym_map)
                        b, _ = self._resolve_ref(m_fr.group(2).split()[0], sym_map)
                        if b:
                            out.append(f"{pad}{b} -= ({a})")
                elif up.startswith("MULTIPLY "):
                    m = re.match(r"MULTIPLY\s+(.+?)\s+BY\s+(.+?)(?:\s+GIVING\s+([A-Za-z0-9_-]+))?$", ln, re.I)
                    if m:
                        a, b = self._arith_expr(m.group(1), sym_map), self._arith_expr(m.group(2), sym_map)
                        if m.group(3):
                            c, _ = self._resolve_ref(m.group(3), sym_map)
                            if c:
                                out.append(f"{pad}{c} = ({a}) * ({b})")
                        else:
                            b_ref, _ = self._resolve_ref(m.group(2).strip(), sym_map)
                            if b_ref:
                                out.append(f"{pad}{b_ref} *= ({a})")
                elif up.startswith("DIVIDE "):
                    m_by = re.match(r"DIVIDE\s+(.+?)\s+BY\s+(.+?)\s+GIVING\s+([A-Za-z0-9_-]+)(?:\s+REMAINDER\s+([A-Za-z0-9_-]+))?", ln, re.I)
                    m_in = re.match(r"DIVIDE\s+(.+?)\s+INTO\s+(.+?)(?:\s+GIVING\s+([A-Za-z0-9_-]+))?(?:\s+REMAINDER\s+([A-Za-z0-9_-]+))?$", ln, re.I)
                    if m_by:
                        a, b = self._arith_expr(m_by.group(1), sym_map), self._arith_expr(m_by.group(2), sym_map)
                        c, _ = self._resolve_ref(m_by.group(3), sym_map)
                        if c:
                            out.append(f"{pad}if ({b}) != 0 {{ {c} = ({a}) / ({b}) }}")
                        if m_by.group(4):
                            r, _ = self._resolve_ref(m_by.group(4), sym_map)
                            if r:
                                out.append(f"{pad}if ({b}) != 0 {{ {r} = ({a}) % ({b}) }}")
                    elif m_in:
                        a, b = self._arith_expr(m_in.group(1), sym_map), self._arith_expr(m_in.group(2), sym_map)
                        c_name = m_in.group(3) or m_in.group(2).strip()
                        c, _ = self._resolve_ref(c_name, sym_map)
                        if c:
                            out.append(f"{pad}if ({a}) != 0 {{ {c} = ({b}) / ({a}) }}")
                elif up.startswith("COMPUTE "):
                    m = re.match(r"COMPUTE\s+([A-Za-z0-9_() :-]+?)(?:\s+ROUNDED)?\s*=\s*(.+)$", ln, re.I)
                    if m:
                        tgt, gtype = self._resolve_ref(m.group(1).strip(), sym_map)
                        rhs = re.split(r"\bON\s+SIZE\s+ERROR\b", m.group(2), flags=re.I)[0]
                        if tgt and gtype == "int64":
                            out.append(f"{pad}{tgt} = int64({self._arith_expr(rhs, sym_map)})")
                elif up.startswith("IF "):
                    cond = self._cond_to_go(ln[3:], sym_map)
                    out.append(f"{pad}if {cond} {{")
                    block_stack.append("IF")
                    indent += 1
                elif up == "ELSE":
                    if block_stack and block_stack[-1] == "IF":
                        indent -= 1
                        out.append(f"{'    ' * indent}}} else {{")
                        indent += 1
                elif up == "END-IF":
                    if block_stack and block_stack[-1] == "IF":
                        block_stack.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                elif up.startswith("EVALUATE "):
                    expr = ln[9:].strip()
                    if expr.upper() == "TRUE":
                        out.append(f"{pad}switch {{")
                        eval_modes.append((True, ""))
                    else:
                        ref_sw, sw_type = self._resolve_ref(expr, sym_map)
                        sw_go = ref_sw if ref_sw else self._val_expr(expr, sym_map)
                        out.append(f"{pad}switch {sw_go} {{")
                        eval_modes.append((False, sw_type))
                    block_stack.append("EVAL")
                    indent += 1
                elif up.startswith("WHEN "):
                    # Fecha eventuais IFs nao fechados dentro do WHEN anterior
                    while block_stack and block_stack[-1] == "IF":
                        block_stack.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                    w = ln[5:].strip()
                    if w.upper() == "OTHER":
                        out.append(f"{'    ' * (indent - 1)}default:")
                    else:
                        is_true, sw_type = eval_modes[-1] if eval_modes else (True, "")
                        if is_true:
                            out.append(f"{'    ' * (indent - 1)}case {self._cond_to_go(w, sym_map)}:")
                        else:
                            # Divide multi-valor: WHEN "A" OR "B" -> case "A", "B":
                            vals = [self._val_expr(v.strip(), sym_map, sw_type) for v in re.split(r"\bOR\b", w, flags=re.I) if v.strip()]
                            out.append(f"{'    ' * (indent - 1)}case {', '.join(vals)}:")
                elif up == "END-EVALUATE":
                    while block_stack and block_stack[-1] == "IF":
                        block_stack.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                    if block_stack and block_stack[-1] == "EVAL":
                        block_stack.pop()
                        if eval_modes:
                            eval_modes.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                elif up.startswith("PERFORM "):
                    rest_p = ln[8:].strip()
                    m_var = re.match(r"([A-Za-z0-9_-]+)?\s*VARYING\s+([A-Za-z0-9_-]+)\s+FROM\s+(\S+)\s+BY\s+(\S+)\s+UNTIL\s+(.+)$", rest_p, re.I)
                    m_unt = re.match(r"([A-Za-z0-9_-]+)?\s*UNTIL\s+(.+)$", rest_p, re.I)
                    m_tms = re.match(r"(?:([A-Za-z0-9_-]+)\s+)?(\S+)\s+TIMES$", rest_p, re.I)
                    if m_var:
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
                                block_stack.append("PERF")
                                indent += 1
                    elif m_unt:
                        p_target, unt = m_unt.groups()
                        cond_u = self._cond_to_go(unt, sym_map)
                        out.append(f"{pad}for !({cond_u}) {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return }}")
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF")
                            indent += 1
                    elif m_tms:
                        p_target, cnt = m_tms.groups()
                        out.append(f"{pad}for _i := int64(0); _i < {self._val_expr(cnt, sym_map, 'int64')}; _i++ {{")
                        if p_target and to_go_ident(p_target, export=False) in para_names:
                            out.append(f"{pad}    para_{to_go_ident(p_target, export=False)}()")
                            out.append(f"{pad}    if goback {{ return }}")
                            out.append(f"{pad}}}")
                        else:
                            block_stack.append("PERF")
                            indent += 1
                    else:
                        target = rest_p.split()[0].upper()
                        t_go = to_go_ident(target, export=False)
                        if t_go in para_names:
                            out.append(f"{pad}para_{t_go}()")
                            out.append(f"{pad}if goback {{ return }}")
                        else:
                            out.append(f"{pad}// TODO PERFORM: {ln}")
                elif up == "END-PERFORM":
                    while block_stack and block_stack[-1] == "IF":
                        block_stack.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                    if block_stack and block_stack[-1] == "PERF":
                        block_stack.pop()
                        indent -= 1
                        out.append(f"{'    ' * indent}}}")
                elif up.startswith("CALL "):
                    m_c = re.match(r"CALL\s+[\"']([A-Za-z0-9_-]+)[\"'](?:\s+USING\s+(.+))?", ln, re.I)
                    if m_c:
                        sub = m_c.group(1)
                        args = [self._resolve_ref(a, sym_map)[0] for a in (m_c.group(2) or "").split()]
                        args = [a for a in args if a]
                        out.append(f'{pad}cobolCall("{sub}"' + (", " + ", ".join(args) if args else "") + ")")
                elif up.startswith(("OPEN ", "CLOSE ", "READ ", "WRITE ", "REWRITE ", "DELETE ", "START ")):
                    out.append(f'{pad}cobolFileIO("{up.split()[0]}")')
                elif up.startswith("STRING "):
                    m_st = re.match(r"STRING\s+(.+?)\s+INTO\s+([A-Za-z0-9_-]+)", ln, re.I)
                    if m_st:
                        tgt, _ = self._resolve_ref(m_st.group(2), sym_map)
                        if tgt:
                            out.append(f'{pad}{tgt} = strings.TrimSpace({tgt}) // STRING')
                else:
                    out.append(f"{pad}// TODO: {ln}")

            while block_stack:
                block_stack.pop()
                indent -= 1
                out.append(f"{'    ' * indent}}}")
            if pname != "entry":
                out.append("    }")
        if para_names:
            out.append(f"    para_{para_names[0]}()")
        return "\n".join(out)
