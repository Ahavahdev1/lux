# -*- coding: utf-8 -*-
"""
MEA Zero-LLM Poliglota Multi-Layer App Builder v10.1
Suporta:
  - 6 backends no mesmo BlueprintIR: python, go, node, php, java, rust
  - Multi-entidade com FOREIGN KEY real (PRAGMA foreign_keys = ON + HTTP 409)
  - Regras DSL locais (validate, compute_if, derive, state_transition)
  - Regras DSL cross-entidade (adjust_parent c/ estorno + rollup no pai)
  - Frontend TS (--strict) + HTML com abas e <select> automatico para FKs
  - Promocao atomica apos 5 gates reais (SQLite + Build/AST + tsc + Contrato + E2E HTTP)
"""
import ast
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mea_app_backend_go import gen_auth_go, gen_go_mod, gen_main_go, gen_repository_go, gen_rules_go
from mea_app_backends_extra import gen_router_php, gen_server_node
from mea_app_backends_jvm_rust import gen_server_java, gen_server_rust


_SAFE_ID = re.compile(r"^[a-z][a-z0-9_]*$")
_VALID_TYPES = {"int", "float", "str", "bool", "fk"}
_VALID_OPS = {">", ">=", "<", "<=", "==", "!=", "non_empty"}
_VALID_ON_DELETE = {"RESTRICT", "CASCADE", "SET NULL"}


def _slug(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_]+", "_", s.strip().lower()).strip("_")
    return s if (s and s[0].isalpha()) else f"app_{s or 'mea'}"


def validar_ir(ir: Dict[str, Any]) -> Dict[str, Any]:
    """Valida invariantes do contrato unico (inclusive FKs e regras cross-entidade)."""
    if not isinstance(ir, dict):
        raise ValueError("IR deve ser um dict JSON.")
    app = _slug(str(ir.get("app", "")))
    entities = ir.get("entities", [])
    if not entities:
        raise ValueError("IR precisa de pelo menos 1 entidade em 'entities'.")

    ent_map: Dict[str, Dict[str, Any]] = {}
    table_to_ent: Dict[str, str] = {}
    norm_entities: List[Dict[str, Any]] = []

    # 1a passada: registra entidades e campos base
    for ent in entities:
        ename = ent["name"].strip()
        table = _slug(ent.get("table") or ename.lower() + "s")
        if not _SAFE_ID.match(table):
            raise ValueError(f"Nome de tabela invalido: {table}")
        fields = ent.get("fields", [])
        if not fields:
            raise ValueError(f"Entidade {ename} precisa de campos.")
        fmap: Dict[str, dict] = {}
        norm_fields = []
        for f in fields:
            fname = _slug(f["name"])
            ftype = f.get("type", "str")
            if ftype not in _VALID_TYPES:
                raise ValueError(f"Tipo invalido '{ftype}' em {ename}.{fname}")
            nf = dict(f)
            nf["name"] = fname
            nf["type"] = ftype
            fmap[fname] = nf
            norm_fields.append(nf)
        ne = dict(ent)
        ne["name"] = ename
        ne["table"] = table
        ne["fields"] = norm_fields
        norm_entities.append(ne)
        ent_map[ename] = {"table": table, "fields": fmap}
        table_to_ent[table] = ename

    # 2a passada: valida referencias FK
    for ent in norm_entities:
        for f in ent["fields"]:
            if f["type"] == "fk":
                ref_tbl = _slug(str(f.get("references", "")))
                if ref_tbl not in table_to_ent:
                    raise ValueError(f"FK {ent['name']}.{f['name']} referencia tabela inexistente: {ref_tbl}")
                f["references"] = ref_tbl
                on_del = str(f.get("on_delete", "RESTRICT")).upper()
                if on_del not in _VALID_ON_DELETE:
                    raise ValueError(f"on_delete invalido: {on_del}")
                f["on_delete"] = on_del
                if not f.get("display_field"):
                    p_ent = table_to_ent[ref_tbl]
                    p_fields = ent_map[p_ent]["fields"]
                    first_str = next((fn for fn, fd in p_fields.items() if fd["type"] == "str"), "id")
                    f["display_field"] = first_str

    # 3a passada: valida regras (locais e cross-entidade)
    for r in ir.get("rules", []):
        rt = r.get("type")
        en = r.get("entity")
        if en not in ent_map:
            raise ValueError(f"Regra referencia entidade inexistente: {en}")
        fmap = ent_map[en]["fields"]
        if rt == "validate":
            if r["field"] not in fmap:
                raise ValueError(f"validate: campo '{r['field']}' ausente em {en}")
            if r["op"] not in _VALID_OPS:
                raise ValueError(f"validate: operador invalido '{r['op']}'")
        elif rt == "compute_if":
            for fk in ("when_field", "target_field"):
                if r[fk] not in fmap:
                    raise ValueError(f"compute_if: campo '{r[fk]}' ausente em {en}")
            if r["op"] not in _VALID_OPS:
                raise ValueError(f"compute_if: operador invalido '{r['op']}'")
            if r.get("formula") == "percent_of" and r.get("source_field") not in fmap:
                raise ValueError(f"compute_if: source_field '{r.get('source_field')}' ausente em {en}")
        elif rt == "derive":
            for fk in ("target_field", "left", "right"):
                if r[fk] not in fmap:
                    raise ValueError(f"derive: campo '{r[fk]}' ausente em {en}")
            if r.get("expr") not in ("add", "sub", "mul"):
                raise ValueError(f"derive: expr invalida '{r.get('expr')}'")
        elif rt == "state_transition":
            if r["field"] not in fmap:
                raise ValueError(f"state_transition: campo '{r['field']}' ausente em {en}")
            trans = r.get("transitions", {})
            if r["initial"] not in trans:
                raise ValueError(f"state_transition: initial '{r['initial']}' fora de transitions")
            for _, dests in trans.items():
                for d in dests:
                    if d not in trans:
                        raise ValueError(f"state_transition: destino '{d}' fora de transitions")
        elif rt == "adjust_parent":
            if r["fk_field"] not in fmap or fmap[r["fk_field"]]["type"] != "fk":
                raise ValueError(f"adjust_parent: fk_field '{r['fk_field']}' invalido em {en}")
            if r["child_field"] not in fmap:
                raise ValueError(f"adjust_parent: child_field '{r['child_field']}' ausente em {en}")
            pe = r["parent_entity"]
            if pe not in ent_map or r["parent_field"] not in ent_map[pe]["fields"]:
                raise ValueError(f"adjust_parent: parent '{pe}.{r.get('parent_field')}' inexistente")
            if r.get("op", "sub") not in ("sub", "add"):
                raise ValueError(f"adjust_parent: op invalida '{r.get('op')}'")
        elif rt == "rollup":
            if r["fk_field"] not in fmap or fmap[r["fk_field"]]["type"] != "fk":
                raise ValueError(f"rollup: fk_field '{r['fk_field']}' invalido em {en}")
            if r["child_field"] not in fmap:
                raise ValueError(f"rollup: child_field '{r['child_field']}' ausente em {en}")
            pe = r["parent_entity"]
            if pe not in ent_map or r["parent_field"] not in ent_map[pe]["fields"]:
                raise ValueError(f"rollup: parent '{pe}.{r.get('parent_field')}' inexistente")
            if r.get("agg", "sum") not in ("sum", "count"):
                raise ValueError(f"rollup: agg invalido '{r.get('agg')}'")
        else:
            raise ValueError(f"Tipo de regra desconhecido: {rt}")

    out = dict(ir)
    out["app"] = app
    out["entities"] = norm_entities
    return out


# ---------------------------------------------------------------------------
# PARSER DETERMINISTICO PT-BR -> IR (suporta multi-entidade e FKs!)
# ---------------------------------------------------------------------------
def parse_prompt_to_ir(prompt: str, backend_override: Optional[str] = None) -> Dict[str, Any]:
    """
    Formato aceito (1 ou N entidades):
      app <nome> [backend go|node|php|java|rust|python]
      entidade Cliente(nome:str, email:str)
      entidade Pedido(cliente_id:fk->clientes.nome, total:float, status:str)
      validar total > 0
      status criado -> pago -> enviado
    """
    m_app = re.search(r"\bapp\s+([a-zA-Z0-9_]+)", prompt, re.I)
    app_name = _slug(m_app.group(1)) if m_app else "mea_app"

    backend = backend_override or "python"
    if not backend_override:
        m_bk = re.search(r"\bbackend\s+(python|go|node|js|php|java|rust)\b", prompt, re.I)
        if m_bk:
            backend = "node" if m_bk.group(1).lower() == "js" else m_bk.group(1).lower()

    ent_matches = list(re.finditer(r"entidade\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]+)\)", prompt, re.I))
    if not ent_matches:
        raise ValueError("Use o formato: app <nome> entidade <Nome>(campo1:tipo, campo2:fk->tabela.campo) ...")

    entities = []
    ent_fields_map: Dict[str, set] = {}
    for m_ent in ent_matches:
        ename = m_ent.group(1)
        table = _slug(ename + "s")
        fields = []
        f_names = set()
        for part in m_ent.group(2).split(","):
            if ":" not in part:
                continue
            fn_raw, spec_raw = [x.strip() for x in part.split(":", 1)]
            fn = _slug(fn_raw)
            if spec_raw.lower().startswith("fk->"):
                ref_part = spec_raw[4:].strip()
                if "." in ref_part:
                    ref_tbl, disp = ref_part.split(".", 1)
                else:
                    ref_tbl, disp = ref_part, "id"
                fields.append({
                    "name": fn,
                    "type": "fk",
                    "references": _slug(ref_tbl),
                    "display_field": _slug(disp) if disp != "id" else "id",
                    "on_delete": "RESTRICT",
                    "required": True,
                })
            else:
                ft = spec_raw.lower()
                ft_norm = {
                    "int": "int", "integer": "int", "float": "float", "num": "float", "number": "float",
                    "str": "str", "string": "str", "text": "str", "bool": "bool", "boolean": "bool",
                }.get(ft, "str")
                fields.append({"name": fn, "type": ft_norm, "required": True})
            f_names.add(fn)
        entities.append({
            "name": ename,
            "table": table,
            "fields": fields,
            "roles_read": ["admin", "user"],
            "roles_write": ["admin", "user"],
            "roles_delete": ["admin"],
        })
        ent_fields_map[ename] = f_names

    rules = []
    # Associa validar/status a primeira entidade que contem o campo
    for mv in re.finditer(r"validar\s+([a-zA-Z0-9_]+)\s*(>|>=|<|<=|==|!=)\s*([0-9.]+)", prompt, re.I):
        vf, op, val_s = _slug(mv.group(1)), mv.group(2), mv.group(3)
        val = float(val_s) if "." in val_s else int(val_s)
        for ename, fset in ent_fields_map.items():
            if vf in fset:
                rules.append({"type": "validate", "entity": ename, "field": vf, "op": op, "value": val, "message": f"{vf} deve satisfazer {op} {val}"})
                break

    m_st = re.search(r"(?:status|estado)\s+([a-zA-Z0-9_]+(?:\s*->\s*[a-zA-Z0-9_]+)+)", prompt, re.I)
    if m_st:
        seq = [x.strip().lower() for x in m_st.group(1).split("->") if x.strip()]
        trans = {st: ([seq[i + 1]] if i + 1 < len(seq) else []) for i, st in enumerate(seq)}
        for ename, fset in ent_fields_map.items():
            sf = "status" if "status" in fset else ("estado" if "estado" in fset else "")
            if sf:
                rules.append({"type": "state_transition", "entity": ename, "field": sf, "initial": seq[0], "transitions": trans})
                break

    return validar_ir({
        "app": app_name,
        "stack": {"backend": backend, "db": "sqlite", "frontend": "ts", "auth": "pbkdf2_hmac"},
        "entities": entities,
        "rules": rules,
    })


# ---------------------------------------------------------------------------
# GERADORES DETERMINISTICOS (Multi-entidade + FK + Cross-entidade)
# ---------------------------------------------------------------------------
def _sql_type(t: str) -> str:
    return {"int": "INTEGER", "float": "REAL", "str": "TEXT", "bool": "INTEGER", "fk": "INTEGER"}[t]


def _ts_type(t: str) -> str:
    return {"int": "number", "float": "number", "str": "string", "bool": "boolean", "fk": "number"}[t]


def _gen_schema_sql(ir: Dict[str, Any]) -> str:
    lines = [
        "-- Gerado deterministicamente pelo MEA Zero-LLM App Builder v10.1",
        "PRAGMA foreign_keys = ON;",
        "",
        "CREATE TABLE IF NOT EXISTS users (",
        "    id INTEGER PRIMARY KEY AUTOINCREMENT,",
        "    username TEXT UNIQUE NOT NULL,",
        "    password_hash TEXT NOT NULL,",
        "    role TEXT NOT NULL CHECK(role IN ('admin', 'user')),",
        "    created_at TEXT DEFAULT (datetime('now'))",
        ");",
        "",
    ]
    for ent in ir["entities"]:
        table = ent["table"]
        lines.append(f"CREATE TABLE IF NOT EXISTS {table} (")
        cols = ["    id INTEGER PRIMARY KEY AUTOINCREMENT"]
        fk_idxs = []
        for f in ent["fields"]:
            nn = " NOT NULL" if f.get("required", True) else ""
            if f["type"] == "fk":
                cols.append(f"    {f['name']} INTEGER{nn} REFERENCES {f['references']}(id) ON DELETE {f.get('on_delete', 'RESTRICT')}")
                fk_idxs.append(f"CREATE INDEX IF NOT EXISTS idx_{table}_{f['name']} ON {table}({f['name']});")
            else:
                cols.append(f"    {f['name']} {_sql_type(f['type'])}{nn}")
        cols.append("    owner TEXT NOT NULL")
        cols.append("    created_at TEXT DEFAULT (datetime('now'))")
        lines.append(",\n".join(cols))
        lines.append(");")
        lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table}_owner ON {table}(owner);")
        lines.extend(fk_idxs)
        lines.append("")
    return "\n".join(lines)


def _gen_rules_py(ir: Dict[str, Any]) -> str:
    rules_repr = repr(ir.get("rules", []))
    return f'''# -*- coding: utf-8 -*-
"""Regras de negocio compiladas da DSL declarativa (locais + cross-entidade)."""
from typing import Any, Dict, List, Optional, Tuple

RULES: List[Dict[str, Any]] = {rules_repr}


def _check_op(actual: Any, op: str, expected: Any) -> bool:
    if op == "non_empty":
        return actual is not None and str(actual).strip() != ""
    if actual is None:
        return False
    if op == ">":  return actual > expected
    if op == ">=": return actual >= expected
    if op == "<":  return actual < expected
    if op == "<=": return actual <= expected
    if op == "==": return actual == expected
    if op == "!=": return actual != expected
    return False


def initial_state(entity: str) -> Optional[Tuple[str, str]]:
    for r in RULES:
        if r["type"] == "state_transition" and r["entity"] == entity:
            return r["field"], r["initial"]
    return None


def state_field_info(entity: str) -> Optional[Dict[str, Any]]:
    for r in RULES:
        if r["type"] == "state_transition" and r["entity"] == entity:
            return r
    return None


def recompute_computed_fields(entity: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Recalcula compute_if + derive (usado no create e apos rollup no pai)."""
    out = dict(payload)
    for r in RULES:
        if r["type"] == "compute_if" and r["entity"] == entity:
            cond = _check_op(out.get(r["when_field"]), r["op"], r.get("threshold"))
            if cond:
                formula = r.get("formula", "set_value")
                if formula == "percent_of":
                    val = round(float(out[r["source_field"]]) * float(r["factor"]), 2)
                elif formula == "set_value":
                    val = r.get("then_value")
                else:
                    val = r.get("else_value", 0.0)
                out[r["target_field"]] = val
            else:
                out[r["target_field"]] = r.get("else_value", 0.0)

    for r in RULES:
        if r["type"] == "derive" and r["entity"] == entity:
            lv = float(out.get(r["left"], 0.0))
            rv = float(out.get(r["right"], 0.0))
            expr = r["expr"]
            if expr == "add":   res = lv + rv
            elif expr == "sub": res = lv - rv
            elif expr == "mul": res = lv * rv
            else:               res = 0.0
            out[r["target_field"]] = round(res, 2)
    return out


def apply_create_rules(entity: str, data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], List[str]]:
    payload = dict(data)
    errors: List[str] = []

    st = initial_state(entity)
    if st is not None:
        payload[st[0]] = st[1]

    for r in RULES:
        if r["type"] == "validate" and r["entity"] == entity:
            if not _check_op(payload.get(r["field"]), r["op"], r.get("value")):
                errors.append(r.get("message", f"Regra invalida em {{r['field']}}"))

    if errors:
        return False, payload, errors

    return True, recompute_computed_fields(entity, payload), []


def cross_rules_for(entity: str, rule_type: str) -> List[Dict[str, Any]]:
    return [r for r in RULES if r["type"] == rule_type and r["entity"] == entity]


def computed_field_names(entity: str) -> List[str]:
    names = []
    for r in RULES:
        if r["entity"] == entity and r["type"] in ("compute_if", "derive"):
            if r["target_field"] not in names:
                names.append(r["target_field"])
    return names


def validate_transition(entity: str, current: str, nxt: str) -> Tuple[bool, str]:
    info = state_field_info(entity)
    if not info:
        return False, "Entidade nao possui maquina de estados."
    allowed = info["transitions"].get(current, [])
    if nxt in allowed:
        return True, ""
    return False, f"Transicao invalida: {{current!r}} -> {{nxt!r}} (permitidas: {{allowed}})"
'''


def _gen_auth_py() -> str:
    return '''# -*- coding: utf-8 -*-
"""Autenticacao deterministica: PBKDF2-HMAC-SHA256 + Token HMAC-SHA256 + RBAC."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

_ITER = 120_000


def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITER)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt_hex, dk_hex = stored.split("$", 1)
    cand = hash_password(password, salt_hex=salt_hex).split("$", 1)[1]
    return hmac.compare_digest(cand, dk_hex)


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _b64d(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(username: str, role: str, secret: str, ttl_sec: int = 3600) -> str:
    payload = {"sub": username, "role": role, "exp": int(time.time()) + ttl_sec}
    raw = _b64e(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).digest()
    return f"{raw}.{_b64e(sig)}"


def verify_token(token: str, secret: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    raw, sig_b64 = token.split(".", 1)
    expected = _b64e(hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected):
        return None
    try:
        payload = json.loads(_b64d(raw).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
'''


def _gen_repository_py() -> str:
    return '''# -*- coding: utf-8 -*-
"""Persistencia SQLite 100% parametrizada com PRAGMA foreign_keys = ON e transacoes cross-entidade."""
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from auth import hash_password
from rules import computed_field_names, cross_rules_for, recompute_computed_fields


class IntegrityConstraintError(Exception):
    pass


class BusinessRuleError(Exception):
    pass


class Repository:
    def __init__(self, db_path: Path, schema_path: Path, blueprint: Dict[str, Any]):
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)
        self.blueprint = blueprint
        self.entities_by_table = {e["table"]: e for e in blueprint["entities"]}
        self.entities_by_name = {e["name"]: e for e in blueprint["entities"]}
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(str(self.db_path))
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        return c

    def _init_db(self):
        schema = self.schema_path.read_text(encoding="utf-8")
        conn = self._conn()
        try:
            conn.executescript(schema)
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute(
                "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                ("admin", hash_password("Admin@123"), "admin"),
            )
            conn.execute(
                "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                ("operador", hash_password("User@123"), "user"),
            )
            conn.commit()
        finally:
            conn.close()

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        conn = self._conn()
        try:
            row = conn.execute("SELECT id, username, password_hash, role FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def list_rows(self, table: str) -> List[Dict[str, Any]]:
        if table not in self.entities_by_table:
            raise ValueError("Tabela invalida")
        conn = self._conn()
        try:
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_row(self, table: str, row_id: int) -> Optional[Dict[str, Any]]:
        if table not in self.entities_by_table:
            raise ValueError("Tabela invalida")
        conn = self._conn()
        try:
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def _apply_rollup_tx(self, conn: sqlite3.Connection, child_ent: Dict[str, Any], child_row: Dict[str, Any]):
        for rr in cross_rules_for(child_ent["name"], "rollup"):
            p_ent = self.entities_by_name[rr["parent_entity"]]
            p_tbl = p_ent["table"]
            fk_val = child_row.get(rr["fk_field"])
            if fk_val is None:
                continue
            if rr.get("agg", "sum") == "count":
                agg_row = conn.execute(
                    f"SELECT COUNT(*) AS val FROM {child_ent['table']} WHERE {rr['fk_field']} = ?", (fk_val,)
                ).fetchone()
            else:
                agg_row = conn.execute(
                    f"SELECT COALESCE(SUM({rr['child_field']}), 0.0) AS val FROM {child_ent['table']} WHERE {rr['fk_field']} = ?", (fk_val,)
                ).fetchone()
            new_agg = round(float(agg_row["val"]), 2)
            p_row = conn.execute(f"SELECT * FROM {p_tbl} WHERE id = ?", (fk_val,)).fetchone()
            if not p_row:
                continue
            p_dict = dict(p_row)
            p_dict[rr["parent_field"]] = new_agg
            p_upd = recompute_computed_fields(p_ent["name"], p_dict)
            upd_fields = [rr["parent_field"]] + [cf for cf in computed_field_names(p_ent["name"]) if cf != rr["parent_field"]]
            set_sql = ", ".join(f"{uf} = ?" for uf in upd_fields)
            conn.execute(f"UPDATE {p_tbl} SET {set_sql} WHERE id = ?", [p_upd[uf] for uf in upd_fields] + [fk_val])

    def insert_row(self, table: str, data: Dict[str, Any], owner: str) -> Dict[str, Any]:
        ent = self.entities_by_table[table]
        cols = [f["name"] for f in ent["fields"]]
        vals = [data.get(c) for c in cols]
        cols_sql = ", ".join(cols + ["owner"])
        ph = ", ".join(["?"] * (len(cols) + 1))

        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")

            # 1) Regras adjust_parent (ex: valida e baixa estoque do Produto antes de inserir ItemPedido)
            for ar in cross_rules_for(ent["name"], "adjust_parent"):
                p_ent = self.entities_by_name[ar["parent_entity"]]
                p_tbl = p_ent["table"]
                fk_id = data.get(ar["fk_field"])
                delta = float(data.get(ar["child_field"], 0.0))
                p_row = conn.execute(f"SELECT * FROM {p_tbl} WHERE id = ?", (fk_id,)).fetchone()
                if not p_row:
                    raise IntegrityConstraintError(f"Referencia {p_tbl}(id={fk_id}) inexistente")
                cur_val = float(p_row[ar["parent_field"]])
                novo_val = cur_val - delta if ar.get("op", "sub") == "sub" else cur_val + delta
                min_after = ar.get("min_after")
                if min_after is not None and novo_val < float(min_after):
                    raise BusinessRuleError(ar.get("message", f"Valor insuficiente em {p_ent['name']}.{ar['parent_field']}"))
                # Mantem int se campo pai for int
                p_ftype = next(f["type"] for f in p_ent["fields"] if f["name"] == ar["parent_field"])
                novo_store = int(round(novo_val)) if p_ftype == "int" else round(novo_val, 2)
                conn.execute(f"UPDATE {p_tbl} SET {ar['parent_field']} = ? WHERE id = ?", (novo_store, fk_id))

            # 2) Insere registro filho (SQLite valida todas as FKs!)
            cur = conn.execute(f"INSERT INTO {table} ({cols_sql}) VALUES ({ph})", vals + [owner])
            row_id = int(cur.lastrowid)
            created = dict(conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone())

            # 3) Rollup no pai (ex: atualiza Pedido.total -> desconto -> total_liquido)
            self._apply_rollup_tx(conn, ent, created)
            conn.commit()
            return created
        except sqlite3.IntegrityError as e:
            conn.rollback()
            raise IntegrityConstraintError(str(e))
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def update_field(self, table: str, row_id: int, field: str, value: Any) -> Optional[Dict[str, Any]]:
        ent = self.entities_by_table[table]
        allowed_fields = {f["name"] for f in ent["fields"]}
        if field not in allowed_fields:
            raise ValueError("Campo invalido")
        conn = self._conn()
        try:
            conn.execute(f"UPDATE {table} SET {field} = ? WHERE id = ?", (value, row_id))
            conn.commit()
        except sqlite3.IntegrityError as e:
            conn.rollback()
            raise IntegrityConstraintError(str(e))
        finally:
            conn.close()
        return self.get_row(table, row_id)

    def delete_row(self, table: str, row_id: int) -> bool:
        if table not in self.entities_by_table:
            raise ValueError("Tabela invalida")
        ent = self.entities_by_table[table]
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
            if not row:
                conn.rollback()
                return False
            row_dict = dict(row)

            cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
            if cur.rowcount <= 0:
                conn.rollback()
                return False

            # Estorna adjust_parent se configurado (ex: devolve estoque ao excluir ItemPedido)
            for ar in cross_rules_for(ent["name"], "adjust_parent"):
                if not ar.get("restore_on_delete", False):
                    continue
                p_ent = self.entities_by_name[ar["parent_entity"]]
                p_tbl = p_ent["table"]
                fk_id = row_dict.get(ar["fk_field"])
                delta = float(row_dict.get(ar["child_field"], 0.0))
                p_row = conn.execute(f"SELECT * FROM {p_tbl} WHERE id = ?", (fk_id,)).fetchone()
                if p_row:
                    cur_val = float(p_row[ar["parent_field"]])
                    restored = cur_val + delta if ar.get("op", "sub") == "sub" else cur_val - delta
                    p_ftype = next(f["type"] for f in p_ent["fields"] if f["name"] == ar["parent_field"])
                    store_val = int(round(restored)) if p_ftype == "int" else round(restored, 2)
                    conn.execute(f"UPDATE {p_tbl} SET {ar['parent_field']} = ? WHERE id = ?", (store_val, fk_id))

            self._apply_rollup_tx(conn, ent, row_dict)
            conn.commit()
            return True
        except sqlite3.IntegrityError as e:
            conn.rollback()
            raise IntegrityConstraintError(str(e))
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
'''


def _gen_server_py() -> str:
    return '''# -*- coding: utf-8 -*-
"""API REST HTTP stdlib (Multi-entidade + FK 409 + Cross-entity rules) — MEA v10.1."""
import argparse
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from auth import create_token, verify_password, verify_token
from repository import BusinessRuleError, IntegrityConstraintError, Repository
from rules import apply_create_rules, state_field_info, validate_transition

BASE_DIR = Path(__file__).resolve().parent
BLUEPRINT = json.loads((BASE_DIR / "blueprint.json").read_text(encoding="utf-8"))
FRONTEND_DIR = BASE_DIR / "frontend"
SECRET = os.environ.get("MEA_APP_SECRET") or secrets.token_hex(32)
ENTITIES = {e["table"]: e for e in BLUEPRINT["entities"]}
REPO: Optional[Repository] = None


def _coerce_fields(ent: Dict[str, Any], body: Dict[str, Any]) -> Tuple[Dict[str, Any], list]:
    out: Dict[str, Any] = {}
    errs = []
    auto_fields = set()
    for r in BLUEPRINT.get("rules", []):
        if r["entity"] != ent["name"]:
            continue
        if r["type"] in ("compute_if", "derive"):
            auto_fields.add(r["target_field"])
        if r["type"] == "state_transition":
            auto_fields.add(r["field"])

    for f in ent["fields"]:
        fn, ft = f["name"], f["type"]
        raw = body.get(fn)
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            if fn in auto_fields:
                out[fn] = 0.0 if ft == "float" else (0 if ft in ("int", "fk", "bool") else "")
                continue
            if f.get("required", True):
                errs.append(f"Campo obrigatorio ausente: {fn}")
            else:
                out[fn] = None
            continue
        try:
            if ft in ("int", "fk"): out[fn] = int(raw)
            elif ft == "float":      out[fn] = float(raw)
            elif ft == "bool":       out[fn] = 1 if bool(raw) else 0
            else:                    out[fn] = str(raw).strip()
        except Exception:
            errs.append(f"Tipo invalido para {fn} (esperado {ft})")
    return out, errs


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, data: Any):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path, ctype: str):
        if not path.exists():
            self._send_json(404, {"error": "Arquivo nao encontrado"})
            return
        raw = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def _auth(self) -> Optional[Dict[str, Any]]:
        hdr = self.headers.get("Authorization", "")
        if not hdr.startswith("Bearer "):
            return None
        return verify_token(hdr[7:].strip(), SECRET)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            return self._send_file(FRONTEND_DIR / "index.html", "text/html; charset=utf-8")
        if path == "/style.css":
            return self._send_file(FRONTEND_DIR / "style.css", "text/css; charset=utf-8")
        if path == "/api_client.js":
            return self._send_file(FRONTEND_DIR / "api_client.js", "application/javascript; charset=utf-8")
        if path == "/api/health":
            return self._send_json(200, {"status": "ok", "app": BLUEPRINT["app"], "backend": "python"})
        if path == "/api/me":
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            return self._send_json(200, {"user": u["sub"], "role": u["role"]})

        m_list = re.match(r"^/api/([a-z][a-z0-9_]*)$", path)
        if m_list and m_list.group(1) in ENTITIES:
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            ent = ENTITIES[m_list.group(1)]
            if u["role"] not in ent.get("roles_read", ["admin", "user"]):
                return self._send_json(403, {"error": "Sem permissao"})
            return self._send_json(200, REPO.list_rows(ent["table"]))

        m_one = re.match(r"^/api/([a-z][a-z0-9_]*)/([0-9]+)$", path)
        if m_one and m_one.group(1) in ENTITIES:
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            ent = ENTITIES[m_one.group(1)]
            if u["role"] not in ent.get("roles_read", ["admin", "user"]):
                return self._send_json(403, {"error": "Sem permissao"})
            row = REPO.get_row(ent["table"], int(m_one.group(2)))
            return self._send_json(200, row) if row else self._send_json(404, {"error": "Nao encontrado"})

        return self._send_json(404, {"error": "Rota inexistente"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        body = self._read_json()

        if path == "/api/login":
            user = REPO.get_user(str(body.get("username", "")).strip())
            if not user or not verify_password(str(body.get("password", "")), user["password_hash"]):
                return self._send_json(401, {"error": "Credenciais invalidas"})
            tok = create_token(user["username"], user["role"], SECRET)
            return self._send_json(200, {"token": tok, "user": user["username"], "role": user["role"]})

        m_create = re.match(r"^/api/([a-z][a-z0-9_]*)$", path)
        if m_create and m_create.group(1) in ENTITIES:
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            ent = ENTITIES[m_create.group(1)]
            if u["role"] not in ent.get("roles_write", ["admin", "user"]):
                return self._send_json(403, {"error": "Sem permissao"})
            coerced, c_errs = _coerce_fields(ent, body)
            if c_errs:
                return self._send_json(400, {"errors": c_errs})
            ok, processed, r_errs = apply_create_rules(ent["name"], coerced)
            if not ok:
                return self._send_json(400, {"errors": r_errs})
            try:
                created = REPO.insert_row(ent["table"], processed, owner=u["sub"])
                return self._send_json(201, created)
            except BusinessRuleError as e:
                return self._send_json(400, {"errors": [str(e)]})
            except IntegrityConstraintError as e:
                return self._send_json(409, {"error": f"Violacao de chave estrangeira: {e}"})

        m_tr = re.match(r"^/api/([a-z][a-z0-9_]*)/([0-9]+)/transition$", path)
        if m_tr and m_tr.group(1) in ENTITIES:
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            ent = ENTITIES[m_tr.group(1)]
            if u["role"] not in ent.get("roles_write", ["admin", "user"]):
                return self._send_json(403, {"error": "Sem permissao"})
            info = state_field_info(ent["name"])
            if not info:
                return self._send_json(400, {"error": "Entidade sem maquina de estados"})
            row_id = int(m_tr.group(2))
            row = REPO.get_row(ent["table"], row_id)
            if not row:
                return self._send_json(404, {"error": "Registro nao encontrado"})
            nxt = str(body.get("next", "")).strip()
            ok, msg = validate_transition(ent["name"], str(row[info["field"]]), nxt)
            if not ok:
                return self._send_json(400, {"error": msg})
            updated = REPO.update_field(ent["table"], row_id, info["field"], nxt)
            return self._send_json(200, updated)

        return self._send_json(404, {"error": "Rota inexistente"})

    def do_DELETE(self):
        path = self.path.split("?", 1)[0]
        m_del = re.match(r"^/api/([a-z][a-z0-9_]*)/([0-9]+)$", path)
        if m_del and m_del.group(1) in ENTITIES:
            u = self._auth()
            if not u:
                return self._send_json(401, {"error": "Nao autenticado"})
            ent = ENTITIES[m_del.group(1)]
            if u["role"] not in ent.get("roles_delete", ["admin"]):
                return self._send_json(403, {"error": "Somente admin pode excluir"})
            try:
                ok = REPO.delete_row(ent["table"], int(m_del.group(2)))
                return self._send_json(200, {"deleted": True}) if ok else self._send_json(404, {"error": "Nao encontrado"})
            except IntegrityConstraintError as e:
                return self._send_json(409, {"error": f"Registro possui vinculos ativos: {e}"})
        return self._send_json(404, {"error": "Rota inexistente"})


def main():
    global REPO
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--db", default=str(BASE_DIR / "app.db"))
    args = ap.parse_args()
    REPO = Repository(Path(args.db), BASE_DIR / "schema.sql", BLUEPRINT)
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"READY {srv.server_address[1]}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
'''


def _gen_api_client_ts(ir: Dict[str, Any]) -> str:
    """Emite interfaces e metodos tipados para TODAS as entidades do IR."""
    interfaces = []
    methods = []
    for ent in ir["entities"]:
        ename = ent["name"]
        table = ent["table"]
        flines = ["  id?: number;"]
        for f in ent["fields"]:
            flines.append(f"  {f['name']}: {_ts_type(f['type'])};")
        flines.append("  owner?: string;")
        interfaces.append(f"export interface {ename} {{\n" + "\n".join(flines) + "\n}")
        methods.append(f'''
  async list{ename}(): Promise<{ename}[]> {{
    const res = await fetch("/api/{table}", {{ headers: this.headers() }});
    if (!res.ok) throw new Error("Erro ao listar {table}");
    return res.json();
  }}
  async create{ename}(payload: Partial<{ename}>): Promise<{ename}> {{
    const res = await fetch("/api/{table}", {{
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    }});
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }}
  async transition{ename}(id: number, next: string): Promise<{ename}> {{
    const res = await fetch(`/api/{table}/${{id}}/transition`, {{
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({{ next }}),
    }});
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }}
  async delete{ename}(id: number): Promise<void> {{
    const res = await fetch(`/api/{table}/${{id}}`, {{
      method: "DELETE",
      headers: this.headers(),
    }});
    if (!res.ok) throw new Error(await res.text());
  }}''')

    ifaces_str = "\n\n".join(interfaces)
    methods_str = "\n".join(methods)
    return f'''// Gerado automaticamente do mesmo Blueprint IR (multi-entidade) que o backend (Zero-LLM).
{ifaces_str}

export interface LoginResponse {{
  token: string;
  user: string;
  role: string;
}}

export class MeaApiClient {{
  private token: string = "";

  async login(username: string, password: string): Promise<LoginResponse> {{
    const res = await fetch("/api/login", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ username, password }}),
    }});
    if (!res.ok) throw new Error("Credenciais invalidas");
    const data: LoginResponse = await res.json();
    this.token = data.token;
    return data;
  }}

  private headers(): Record<string, string> {{
    return {{
      "Content-Type": "application/json",
      "Authorization": this.token ? `Bearer ${{this.token}}` : "",
    }};
  }}

  async listTable<T = Record<string, unknown>>(table: string): Promise<T[]> {{
    const res = await fetch(`/api/${{table}}`, {{ headers: this.headers() }});
    if (!res.ok) throw new Error(`Erro ao listar ${{table}}`);
    return res.json();
  }}
  async createRow<T = Record<string, unknown>>(table: string, payload: Record<string, unknown>): Promise<T> {{
    const res = await fetch(`/api/${{table}}`, {{
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify(payload),
    }});
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }}
  async transitionRow<T = Record<string, unknown>>(table: string, id: number, next: string): Promise<T> {{
    const res = await fetch(`/api/${{table}}/${{id}}/transition`, {{
      method: "POST",
      headers: this.headers(),
      body: JSON.stringify({{ next }}),
    }});
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }}
  async deleteRow(table: string, id: number): Promise<void> {{
    const res = await fetch(`/api/${{table}}/${{id}}`, {{
      method: "DELETE",
      headers: this.headers(),
    }});
    if (!res.ok) throw new Error(await res.text());
  }}
{methods_str}
}}
'''


def _gen_frontend_html_css(ir: Dict[str, Any]) -> Tuple[str, str]:
    """UI multi-entidade com abas, <select> automatico para FKs e resolucao de nomes."""
    meta_entities = []
    for ent in ir["entities"]:
        auto_f = set()
        trans_map = {}
        state_f = ""
        for r in ir.get("rules", []):
            if r["entity"] != ent["name"]:
                continue
            if r["type"] in ("compute_if", "derive"):
                auto_f.add(r["target_field"])
        for r in ir.get("rules", []):
            if r["type"] == "rollup" and r["parent_entity"] == ent["name"]:
                auto_f.add(r["parent_field"])
            if r["type"] == "state_transition":
                auto_f.add(r["field"])
                state_f = r["field"]
                trans_map = r["transitions"]
        meta_entities.append({
            "name": ent["name"],
            "table": ent["table"],
            "fields": ent["fields"],
            "auto_fields": sorted(auto_f),
            "state_field": state_f,
            "transitions": trans_map,
        })
    meta_json = json.dumps(meta_entities, ensure_ascii=False)

    html = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{ir["app"]} — MEA Zero-LLM</title>
  <link rel="stylesheet" href="/style.css" />
</head>
<body>
  <main class="container">
    <header>
      <h1>{ir["app"]}</h1>
      <span class="badge">MEA v10.1 Zero-LLM</span>
    </header>
    <section id="auth-box" class="card">
      <h2>Login</h2>
      <input id="u" placeholder="usuario (admin / operador)" value="admin" />
      <input id="p" type="password" placeholder="senha" value="Admin@123" />
      <button id="btn-login">Entrar</button>
      <p id="auth-msg" class="msg"></p>
    </section>
    <section id="app-box" class="card hidden">
      <nav id="tabs" class="tabs"></nav>
      <h2 id="ent-title"></h2>
      <form id="frm"></form>
      <p id="app-msg" class="msg"></p>
      <table>
        <thead><tr id="thead"></tr></thead>
        <tbody id="tbody"></tbody>
      </table>
    </section>
  </main>
  <script type="module">
    import {{ MeaApiClient }} from "/api_client.js";
    const api = new MeaApiClient();
    const ENTITIES = {meta_json};
    let activeIdx = 0;
    const cache = {{}};
    const msg = (id, t, err=false) => {{ const el = document.getElementById(id); el.textContent = t; el.className = err ? "msg err" : "msg ok"; }};

    async function refreshCache() {{
      await Promise.all(ENTITIES.map(async (e) => {{
        cache[e.table] = await api.listTable(e.table);
      }}));
    }}

    function resolveFK(f, val) {{
      const rows = cache[f.references] || [];
      const found = rows.find(r => r.id === val);
      if (!found) return String(val ?? "");
      const label = found[f.display_field] ?? found.id;
      return `${{label}} (#${{found.id}})`;
    }}

    function renderTabs() {{
      const nav = document.getElementById("tabs");
      if (ENTITIES.length <= 1) {{ nav.innerHTML = ""; return; }}
      nav.innerHTML = ENTITIES.map((e, idx) =>
        `<button type="button" class="tab ${{idx === activeIdx ? "active" : ""}}" data-tab="${{idx}}">${{e.name}}</button>`
      ).join("");
      nav.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => {{
        activeIdx = Number(b.dataset.tab);
        msg("app-msg", "");
        renderActive();
      }});
    }}

    function renderForm(ent) {{
      const frm = document.getElementById("frm");
      const inputs = ent.fields.filter(f => !ent.auto_fields.includes(f.name)).map(f => {{
        if (f.type === "fk") {{
          const opts = (cache[f.references] || []).map(r => {{
            const label = r[f.display_field] ?? r.id;
            return `<option value="${{r.id}}">#${{r.id}} · ${{label}}</option>`;
          }}).join("");
          return `<select id="f_${{f.name}}" required><option value="">-- ${{f.name}} --</option>${{opts}}</select>`;
        }}
        const itype = (f.type === "int" || f.type === "float") ? "number" : "text";
        const step = f.type === "float" ? ' step="0.01"' : "";
        return `<input id="f_${{f.name}}" type="${{itype}}"${{step}} placeholder="${{f.name}}" required />`;
      }}).join("");
      frm.innerHTML = inputs + '<button type="submit">Criar</button>';
      frm.onsubmit = async (ev) => {{
        ev.preventDefault();
        const payload = {{}};
        for (const f of ent.fields) {{
          if (ent.auto_fields.includes(f.name)) continue;
          payload[f.name] = document.getElementById("f_" + f.name).value;
        }}
        try {{
          await api.createRow(ent.table, payload);
          msg("app-msg", `${{ent.name}} criado com sucesso!`);
          await refreshCache();
          renderActive();
        }} catch (e) {{ msg("app-msg", e.message, true); }}
      }};
    }}

    function renderTable(ent) {{
      const rows = cache[ent.table] || [];
      document.getElementById("thead").innerHTML = "<th>id</th>" + ent.fields.map(f => `<th>${{f.name}}</th>`).join("") + "<th>acoes</th>";
      document.getElementById("tbody").innerHTML = rows.map(r => {{
        const acts = [];
        if (ent.state_field && ent.transitions[r[ent.state_field]]) {{
          for (const nx of ent.transitions[r[ent.state_field]]) acts.push(`<button data-tr="${{r.id}}|${{nx}}">-> ${{nx}}</button>`);
        }}
        acts.push(`<button class="danger" data-del="${{r.id}}">Excluir</button>`);
        const tds = ent.fields.map(f => `<td>${{f.type === "fk" ? resolveFK(f, r[f.name]) : (r[f.name] ?? "")}}</td>`).join("");
        return `<tr><td>${{r.id}}</td>${{tds}}<td>${{acts.join(" ")}}</td></tr>`;
      }}).join("");
      document.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {{
        try {{ await api.deleteRow(ent.table, Number(b.dataset.del)); await refreshCache(); renderActive(); msg("app-msg", "Excluido."); }}
        catch (e) {{ msg("app-msg", e.message, true); }}
      }});
      document.querySelectorAll("[data-tr]").forEach(b => b.onclick = async () => {{
        const [id, nx] = b.dataset.tr.split("|");
        try {{ await api.transitionRow(ent.table, Number(id), nx); await refreshCache(); renderActive(); }}
        catch (e) {{ msg("app-msg", e.message, true); }}
      }});
    }}

    function renderActive() {{
      const ent = ENTITIES[activeIdx];
      renderTabs();
      document.getElementById("ent-title").textContent = ent.name;
      renderForm(ent);
      renderTable(ent);
    }}

    document.getElementById("btn-login").onclick = async () => {{
      try {{
        const d = await api.login(document.getElementById("u").value, document.getElementById("p").value);
        msg("auth-msg", `Logado como ${{d.user}} (${{d.role}})`);
        document.getElementById("auth-box").classList.add("hidden");
        document.getElementById("app-box").classList.remove("hidden");
        await refreshCache();
        renderActive();
      }} catch (e) {{ msg("auth-msg", e.message, true); }}
    }};
  </script>
</body>
</html>
'''
    css = '''* { box-sizing: border-box; font-family: system-ui, sans-serif; }
body { margin: 0; background: #0f172a; color: #e2e8f0; }
.container { max-width: 1080px; margin: 24px auto; padding: 0 16px; }
header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.badge { background: #0ea5e9; color: #082f49; padding: 4px 10px; border-radius: 999px; font-weight: 700; font-size: 12px; }
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; margin-bottom: 16px; }
.hidden { display: none; }
.tabs { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.tab { background: #0f172a; color: #94a3b8; border: 1px solid #334155; }
.tab.active { background: #0ea5e9; color: #082f49; border-color: #0ea5e9; }
input, select, button { padding: 8px 12px; margin: 4px; border-radius: 6px; border: 1px solid #475569; }
input, select { background: #0f172a; color: #e2e8f0; }
button { background: #38bdf8; color: #082f49; font-weight: 600; border: none; cursor: pointer; }
button.danger { background: #f87171; color: #450a0a; }
table { width: 100%; border-collapse: collapse; margin-top: 12px; }
th, td { border-bottom: 1px solid #334155; padding: 8px; text-align: left; }
.msg.ok { color: #4ade80; } .msg.err { color: #f87171; }
'''
    return html, css


# ---------------------------------------------------------------------------
# RUNNER DOS 5 GATES + E2E MULTI-ENTIDADE + PROMOCAO ATOMICA
# ---------------------------------------------------------------------------
def _http(url: str, method: str = "GET", body: Any = None, token: str = "") -> Tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Content-Type": "application/json"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read().decode("utf-8", errors="replace")
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def _run_e2e(app_dir: Path, ir: Dict[str, Any]) -> Tuple[bool, List[str]]:
    logs: List[str] = []
    db_file = app_dir / "e2e_tmp.db"
    backend = ir.get("stack", {}).get("backend", "python")
    env = os.environ.copy()
    free_port = None
    if backend == "go":
        exe_name = "server.exe" if os.name == "nt" else "server"
        cmd_srv = [str(app_dir / exe_name), "--port", "0", "--db", str(db_file)]
    elif backend in ("node", "js"):
        cmd_srv = [shutil.which("node") or "node", str(app_dir / "server.mjs"), "--port", "0", "--db", str(db_file)]
    elif backend == "java":
        cmd_srv = [shutil.which("java") or "java", "-cp", str(app_dir), "Server", "--port", "0", "--db", str(db_file)]
    elif backend == "rust":
        exe_rs = "server_rs.exe" if os.name == "nt" else "server_rs"
        cmd_srv = [str(app_dir / exe_rs), "--port", "0", "--db", str(db_file)]
    elif backend == "php":
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            free_port = s.getsockname()[1]
        env["MEA_DB_PATH"] = str(db_file)
        cmd_srv = [shutil.which("php") or "php", "-S", f"127.0.0.1:{free_port}", str(app_dir / "router.php")]
    else:
        cmd_srv = [sys.executable, str(app_dir / "server.py"), "--port", "0", "--db", str(db_file)]

    proc = subprocess.Popen(cmd_srv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env)
    try:
        if backend == "php":
            port = free_port
            ok_up = False
            for _ in range(40):
                if proc.poll() is not None:
                    break
                try:
                    st_h, _ = _http(f"http://127.0.0.1:{port}/api/health")
                    if st_h == 200:
                        ok_up = True
                        break
                except Exception:
                    pass
                time.sleep(0.1)
            if not ok_up:
                return False, [f"Servidor PHP nao iniciou: {proc.stderr.read() if proc.stderr else ''}"]
        else:
            line = proc.stdout.readline().strip() if proc.stdout else ""
            if not line.startswith("READY "):
                return False, [f"Servidor {backend} nao iniciou: {line} | {proc.stderr.read() if proc.stderr else ''}"]
            port = int(line.split()[1])

        base = f"http://127.0.0.1:{port}"

        def check(nome: str, cond: bool, det: str = ""):
            if not cond:
                raise AssertionError(f"{nome} FALHOU: {det}")
            logs.append(f"[OK] {nome}")

        st, d = _http(f"{base}/api/health")
        check("health 200", st == 200 and d.get("app") == ir["app"], str((st, d)))
        st, html = _http(f"{base}/")
        check("frontend html 200", st == 200 and "<html" in str(html).lower(), str(st))
        st, _ = _http(f"{base}/api_client.js")
        check("frontend api_client.js 200", st == 200, str(st))

        first_tbl = ir["entities"][0]["table"]
        st, _ = _http(f"{base}/api/{first_tbl}")
        check("sem token -> 401", st == 401, str(st))
        st, _ = _http(f"{base}/api/login", "POST", {"username": "admin", "password": "errada"})
        check("senha errada -> 401", st == 401, str(st))
        st, adm = _http(f"{base}/api/login", "POST", {"username": "admin", "password": "Admin@123"})
        check("login admin -> 200", st == 200 and "token" in adm, str(st))
        st, usr = _http(f"{base}/api/login", "POST", {"username": "operador", "password": "User@123"})
        check("login operador -> 200", st == 200 and usr.get("role") == "user", str(st))
        tok_adm, tok_usr = adm["token"], usr["token"]

        # ---------- FLUXO MULTI-ENTIDADE (FK + adjust_parent + rollup) ----------
        if len(ir["entities"]) > 1:
            created_ids: Dict[str, int] = {}
            ent_by_table = {e["table"]: e for e in ir["entities"]}
            ent_by_name = {e["name"]: e for e in ir["entities"]}
            rules_all = ir.get("rules", [])

            for ent in ir["entities"]:
                ename = ent["name"]
                tbl = ent["table"]
                e_rules = [r for r in rules_all if r["entity"] == ename]
                auto_f = {r["target_field"] for r in e_rules if r["type"] in ("compute_if", "derive")}
                fk_fields = [f for f in ent["fields"] if f["type"] == "fk"]

                # Testa FK inexistente (99999) na primeira entidade que tiver FK
                if fk_fields and not any("FK invalida" in lg for lg in logs):
                    bad_fk_payload = {}
                    for f in ent["fields"]:
                        if f["name"] in auto_f: continue
                        if f["type"] == "fk": bad_fk_payload[f["name"]] = 99999 if f["name"] == fk_fields[0]["name"] else created_ids[f["references"]]
                        elif f["type"] == "str": bad_fk_payload[f["name"]] = "teste"
                        elif f["type"] == "int": bad_fk_payload[f["name"]] = 1
                        elif f["type"] == "float": bad_fk_payload[f["name"]] = 10.0
                        elif f["type"] == "bool": bad_fk_payload[f["name"]] = True
                    st, d_fk = _http(f"{base}/api/{tbl}", "POST", bad_fk_payload, tok_adm)
                    check(f"FK invalida {ename}.{fk_fields[0]['name']}=99999 -> 400/409", st in (400, 409), str((st, d_fk)))

                # Testa regra adjust_parent insuficiente (ex: qtd 999 > estoque 5)
                adj_rules = [r for r in e_rules if r["type"] == "adjust_parent"]
                if adj_rules:
                    ar = adj_rules[0]
                    over_p = {}
                    for f in ent["fields"]:
                        if f["name"] in auto_f: continue
                        if f["type"] == "fk": over_p[f["name"]] = created_ids[f["references"]]
                        elif f["name"] == ar["child_field"]: over_p[f["name"]] = 999
                        elif f["type"] == "str": over_p[f["name"]] = "excesso"
                        elif f["type"] == "int": over_p[f["name"]] = 2
                        elif f["type"] == "float": over_p[f["name"]] = 500.0
                    st, d_ov = _http(f"{base}/api/{tbl}", "POST", over_p, tok_adm)
                    check(f"adjust_parent bloqueia {ename}.{ar['child_field']}=999 -> 400", st == 400, str((st, d_ov)))

                rollup_targets = {(r["parent_entity"], r["parent_field"]) for r in rules_all if r["type"] == "rollup"}
                val_by_field = {r["field"]: r for r in e_rules if r["type"] == "validate"}

                # Se entidade tem validate > 0, valida rejeicao antes do create valido
                for vf, vr in val_by_field.items():
                    if vr["op"] in (">", ">=") and not any(f"validate {ename}.{vf}" in lg for lg in logs):
                        bad_vp = {}
                        for f in ent["fields"]:
                            if f["name"] in auto_f: continue
                            if f["type"] == "fk": bad_vp[f["name"]] = created_ids[f["references"]]
                            elif f["name"] == vf: bad_vp[f["name"]] = -1
                            elif f["type"] == "str": bad_vp[f["name"]] = "x"
                            elif f["type"] == "int": bad_vp[f["name"]] = 1
                            elif f["type"] == "float": bad_vp[f["name"]] = 10.0
                        st_v, _ = _http(f"{base}/api/{tbl}", "POST", bad_vp, tok_adm)
                        check(f"validate {ename}.{vf} invalido -> 400", st_v == 400, str(st_v))

                parent_before = {}
                for ar in adj_rules:
                    p_tbl = ent_by_name[ar["parent_entity"]]["table"]
                    _, pr_b = _http(f"{base}/api/{p_tbl}/{created_ids[p_tbl]}", "GET", token=tok_adm)
                    parent_before[ar["parent_entity"]] = float(pr_b.get(ar["parent_field"], 0))

                # Cria registro valido respeitando FKs e regras validate
                payload = {}
                for f in ent["fields"]:
                    if f["name"] in auto_f:
                        continue
                    if f["type"] == "fk":
                        payload[f["name"]] = created_ids[f["references"]]
                    elif f["type"] == "str":
                        payload[f["name"]] = f"{ename.lower()}_ok"
                    elif f["type"] == "int":
                        v_i = 5 if f["name"] == "estoque" else 2
                        if f["name"] in val_by_field and isinstance(val_by_field[f["name"]].get("value"), (int, float)):
                            v_i = max(v_i, int(val_by_field[f["name"]]["value"]) + 5)
                        payload[f["name"]] = v_i
                    elif f["type"] == "float":
                        if (ename, f["name"]) in rollup_targets:
                            payload[f["name"]] = 0.0
                        else:
                            v_f = 500.0 if f["name"] in ("preco_unit", "preco") else 100.0
                            if f["name"] in val_by_field and isinstance(val_by_field[f["name"]].get("value"), (int, float)):
                                v_f = max(v_f, float(val_by_field[f["name"]]["value"]) + 10.0)
                            payload[f["name"]] = v_f
                    elif f["type"] == "bool":
                        payload[f["name"]] = True

                st, cr = _http(f"{base}/api/{tbl}", "POST", payload, tok_adm)
                check(f"create {ename} -> 201", st == 201 and "id" in cr, str((st, cr)))
                created_ids[tbl] = int(cr["id"])

                # Verifica adjust_parent dinamicamente (antes +/- delta)
                for ar in adj_rules:
                    p_tbl = ent_by_name[ar["parent_entity"]]["table"]
                    delta = float(payload.get(ar["child_field"], 0))
                    esp_p = parent_before[ar["parent_entity"]] - delta if ar.get("op", "sub") == "sub" else parent_before[ar["parent_entity"]] + delta
                    _, p_row = _http(f"{base}/api/{p_tbl}/{created_ids[p_tbl]}", "GET", token=tok_adm)
                    check(f"adjust_parent {ar['parent_entity']}.{ar['parent_field']}={esp_p:g}", float(p_row.get(ar["parent_field"], -1)) == esp_p, str(p_row))

                # Verifica rollup + compute_if + derive dinamicamente no pai
                for rr in [r for r in e_rules if r["type"] == "rollup"]:
                    p_ent = ent_by_name[rr["parent_entity"]]
                    _, p_row = _http(f"{base}/api/{p_ent['table']}/{created_ids[p_ent['table']]}", "GET", token=tok_adm)
                    esp_agg = float(cr.get(rr["child_field"], 0.0)) if rr.get("agg", "sum") == "sum" else 1.0
                    check(f"rollup {p_ent['name']}.{rr['parent_field']}={esp_agg:g}", float(p_row.get(rr["parent_field"], -1)) == esp_agg, str(p_row))
                    if "desconto" in p_row and "total_liquido" in p_row and esp_agg > 500:
                        esp_desc = round(esp_agg * 0.10, 2)
                        esp_liq = round(esp_agg - esp_desc, 2)
                        check(f"rollup reacionou Pedido desconto={esp_desc} & liquido={esp_liq}",
                              float(p_row["desconto"]) == esp_desc and float(p_row["total_liquido"]) == esp_liq, str(p_row))

            # Testa ON DELETE RESTRICT no pai (ex: tentar excluir Cliente com Pedido vinculado -> 409)
            restrict_fk = next((f for e in ir["entities"] for f in e["fields"] if f["type"] == "fk" and f.get("on_delete") == "RESTRICT"), None)
            if restrict_fk:
                p_tbl = restrict_fk["references"]
                st, d_del = _http(f"{base}/api/{p_tbl}/{created_ids[p_tbl]}", "DELETE", token=tok_adm)
                check(f"ON DELETE RESTRICT em {p_tbl} -> 409", st == 409, str((st, d_del)))

            # Exclui na ordem inversa (filhos -> pais) e verifica estorno + RBAC
            ultimo = ir["entities"][-1]
            st_u, _ = _http(f"{base}/api/{ultimo['table']}/{created_ids[ultimo['table']]}", "DELETE", token=tok_usr)
            check("RBAC DELETE user -> 403", st_u == 403, str(st_u))

            for ent in reversed(ir["entities"]):
                st_d, _ = _http(f"{base}/api/{ent['table']}/{created_ids[ent['table']]}", "DELETE", token=tok_adm)
                check(f"DELETE {ent['name']} -> 200", st_d == 200, str(st_d))

            return True, logs

        # ---------- FLUXO SINGLE-ENTITY (100% compativel com os 6 backends) ----------
        ent = ir["entities"][0]
        table, ename = ent["table"], ent["name"]
        rules = [r for r in ir.get("rules", []) if r["entity"] == ename]
        auto_f = {r["target_field"] for r in rules if r["type"] in ("compute_if", "derive")}
        val_rules = [r for r in rules if r["type"] == "validate"]
        comp_rules = [r for r in rules if r["type"] == "compute_if"]

        valid_payload: Dict[str, Any] = {}
        for f in ent["fields"]:
            if f["name"] in auto_f: continue
            if f["type"] == "str":     valid_payload[f["name"]] = "teste_mea"
            elif f["type"] == "int":   valid_payload[f["name"]] = 10
            elif f["type"] == "float": valid_payload[f["name"]] = 1000.0
            elif f["type"] == "bool":  valid_payload[f["name"]] = True

        if val_rules:
            vr = val_rules[0]
            bad = dict(valid_payload)
            bad[vr["field"]] = 0 if vr["op"] in (">", "!=") else -999
            st, d = _http(f"{base}/api/{table}", "POST", bad, tok_adm)
            check(f"regra validate ({vr['field']} invalido -> 400)", st == 400, str((st, d)))

        st, created = _http(f"{base}/api/{table}", "POST", valid_payload, tok_adm)
        check("create valido -> 201", st == 201 and "id" in created, str((st, created)))
        rid = created["id"]
        for cr in comp_rules:
            if cr.get("formula") == "percent_of":
                esp = round(float(valid_payload[cr["source_field"]]) * float(cr["factor"]), 2)
                check(f"compute_if {cr['target_field']}={esp}", created.get(cr["target_field"]) == esp, str(created))
        for dr in [r for r in rules if r["type"] == "derive"]:
            lv = float(created.get(dr["left"], 0.0))
            rv = float(created.get(dr["right"], 0.0))
            esp_d = round({"add": lv + rv, "sub": lv - rv, "mul": lv * rv}[dr["expr"]], 2)
            check(f"derive {dr['target_field']}={esp_d}", float(created.get(dr["target_field"], -1)) == esp_d, str(created))

        st, rows = _http(f"{base}/api/{table}", "GET", token=tok_adm)
        check("GET list contem registro", st == 200 and any(r["id"] == rid for r in rows), str(st))

        st_rule = next((r for r in rules if r["type"] == "state_transition"), None)
        if st_rule:
            init_s = st_rule["initial"]
            allowed = st_rule["transitions"].get(init_s, [])
            invalids = [s for s in st_rule["transitions"] if s != init_s and s not in allowed]
            if invalids:
                st, _ = _http(f"{base}/api/{table}/{rid}/transition", "POST", {"next": invalids[0]}, tok_adm)
                check(f"transicao invalida {init_s}->{invalids[0]} -> 400", st == 400, str(st))
            if allowed:
                st, upd = _http(f"{base}/api/{table}/{rid}/transition", "POST", {"next": allowed[0]}, tok_adm)
                check(f"transicao valida {init_s}->{allowed[0]} -> 200", st == 200 and upd.get(st_rule["field"]) == allowed[0], str((st, upd)))

        st, _ = _http(f"{base}/api/{table}/{rid}", "DELETE", token=tok_usr)
        check("RBAC DELETE user -> 403", st == 403, str(st))
        st, _ = _http(f"{base}/api/{table}/{rid}", "DELETE", token=tok_adm)
        check("RBAC DELETE admin -> 200", st == 200, str(st))
        return True, logs
    except Exception as e:
        logs.append(f"[FAIL] {e}")
        return False, logs
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if db_file.exists():
            try:
                db_file.unlink()
            except Exception:
                pass


def construir_app_zero_llm(ir_raw: Dict[str, Any], out_root: Path = Path("apps_gerados")) -> Dict[str, Any]:
    t0 = time.perf_counter()
    ir = validar_ir(ir_raw)
    gates: List[Tuple[str, bool, str]] = []
    backend = ir.get("stack", {}).get("backend", "python")

    with tempfile.TemporaryDirectory() as tmpd:
        app_tmp = Path(tmpd) / ir["app"]
        fe_dir = app_tmp / "frontend"
        fe_dir.mkdir(parents=True, exist_ok=True)

        schema_sql = _gen_schema_sql(ir)
        (app_tmp / "blueprint.json").write_text(json.dumps(ir, ensure_ascii=False, indent=2), encoding="utf-8")
        (app_tmp / "schema.sql").write_text(schema_sql, encoding="utf-8")

        if backend == "go":
            (app_tmp / "go.mod").write_text(gen_go_mod(), encoding="utf-8")
            (app_tmp / "auth.go").write_text(gen_auth_go(), encoding="utf-8")
            (app_tmp / "rules.go").write_text(gen_rules_go(), encoding="utf-8")
            (app_tmp / "repository.go").write_text(gen_repository_go(), encoding="utf-8")
            (app_tmp / "main.go").write_text(gen_main_go(), encoding="utf-8")
        elif backend in ("node", "js"):
            (app_tmp / "server.mjs").write_text(gen_server_node(), encoding="utf-8")
        elif backend == "php":
            (app_tmp / "router.php").write_text(gen_router_php(), encoding="utf-8")
        elif backend == "java":
            (app_tmp / "Server.java").write_text(gen_server_java(), encoding="utf-8")
        elif backend == "rust":
            (app_tmp / "server.rs").write_text(gen_server_rust(), encoding="utf-8")
        else:
            (app_tmp / "rules.py").write_text(_gen_rules_py(ir), encoding="utf-8")
            (app_tmp / "auth.py").write_text(_gen_auth_py(), encoding="utf-8")
            (app_tmp / "repository.py").write_text(_gen_repository_py(), encoding="utf-8")
            (app_tmp / "server.py").write_text(_gen_server_py(), encoding="utf-8")

        ts_code = _gen_api_client_ts(ir)
        html_code, css_code = _gen_frontend_html_css(ir)
        (fe_dir / "api_client.ts").write_text(ts_code, encoding="utf-8")
        (fe_dir / "index.html").write_text(html_code, encoding="utf-8")
        (fe_dir / "style.css").write_text(css_code, encoding="utf-8")

        # GATE 1: SQLite real
        sqlite_bin = shutil.which("sqlite3")
        if sqlite_bin:
            rp = subprocess.run([sqlite_bin, ":memory:"], input=schema_sql, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            gates.append(("SQLite schema.sql", rp.returncode == 0, rp.stderr.strip()))
        else:
            gates.append(("SQLite schema.sql", False, "sqlite3 ausente"))

        # GATE 2: Build / AST do backend
        if backend == "go":
            go_bin = shutil.which("go")
            exe_name = "server.exe" if os.name == "nt" else "server"
            gp = subprocess.run([go_bin, "build", "-o", str(app_tmp / exe_name), "."], cwd=str(app_tmp), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45) if go_bin else None
            gates.append(("Go build Zero-CGO", bool(gp and gp.returncode == 0), (gp.stdout + gp.stderr).strip() if gp else "go ausente"))
        elif backend in ("node", "js"):
            nb = shutil.which("node")
            np = subprocess.run([nb, "--check", str(app_tmp / "server.mjs")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15) if nb else None
            gates.append(("Node --check ESM", bool(np and np.returncode == 0), (np.stdout + np.stderr).strip() if np else "node ausente"))
        elif backend == "php":
            pb = shutil.which("php")
            pp = subprocess.run([pb, "-l", str(app_tmp / "router.php")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15) if pb else None
            gates.append(("PHP -l syntax check", bool(pp and pp.returncode == 0), (pp.stdout + pp.stderr).strip() if pp else "php ausente"))
        elif backend == "java":
            jb = shutil.which("javac")
            jp = subprocess.run([jb, str(app_tmp / "Server.java")], cwd=str(app_tmp), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30) if jb else None
            gates.append(("Java 17 javac build", bool(jp and jp.returncode == 0), (jp.stdout + jp.stderr).strip() if jp else "javac ausente"))
        elif backend == "rust":
            rb = shutil.which("rustc")
            exe_rs = "server_rs.exe" if os.name == "nt" else "server_rs"
            rp = subprocess.run([rb, "--edition=2021", "-O", str(app_tmp / "server.rs"), "-o", str(app_tmp / exe_rs)], cwd=str(app_tmp), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60) if rb else None
            gates.append(("Rust rustc -O build", bool(rp and rp.returncode == 0), (rp.stdout + rp.stderr).strip() if rp else "rustc ausente"))
        else:
            py_ok, py_err = True, ""
            for pyf in app_tmp.glob("*.py"):
                try:
                    ast.parse(pyf.read_text(encoding="utf-8"))
                except SyntaxError as e:
                    py_ok, py_err = False, f"{pyf.name}: {e}"
                    break
            gates.append(("AST Python backend", py_ok, py_err))

        # GATE 3: TypeScript --strict
        tsc_bin = shutil.which("tsc")
        if tsc_bin:
            tp = subprocess.run([tsc_bin, str(fe_dir / "api_client.ts"), "--strict", "--target", "ES2020", "--module", "ES2020", "--outDir", str(fe_dir), "--noEmitOnError"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            gates.append(("TypeScript tsc --strict", tp.returncode == 0, (tp.stdout + tp.stderr).strip()))
        else:
            gates.append(("TypeScript tsc --strict", False, "tsc ausente"))

        # GATE 4: Auditoria de contrato de rotas TS <-> Backend
        srv_map = {"go": "main.go", "node": "server.mjs", "js": "server.mjs", "php": "router.php", "java": "Server.java", "rust": "server.rs"}
        srv_txt = (app_tmp / srv_map.get(backend, "server.py")).read_text(encoding="utf-8")
        rotas_ts = set(re.findall(r"/api/([a-z0-9_]+)", ts_code))
        tabelas_ir = {e["table"] for e in ir["entities"]}
        c_ok = rotas_ts.issubset({"login"} | tabelas_ir) and ("/api/login" in srv_txt) and ("transition" in srv_txt)
        gates.append(("Contrato rotas TS<->API", c_ok, f"ts={sorted(rotas_ts)}"))

        # GATE 5: E2E HTTP real
        e2e_logs: List[str] = []
        if all(g[1] for g in gates):
            e2e_ok, e2e_logs = _run_e2e(app_tmp, ir)
            gates.append(("E2E HTTP real (Auth+CRUD+FK+Regras+RBAC)", e2e_ok, e2e_logs[-1] if e2e_logs else ""))
        else:
            gates.append(("E2E HTTP real", False, "abortado por gate anterior"))

        if not all(g[1] for g in gates):
            return {"ok": False, "app": ir["app"], "gates": gates, "e2e_logs": e2e_logs, "ms": round((time.perf_counter() - t0) * 1000, 1)}

        out_root.mkdir(parents=True, exist_ok=True)
        destino = out_root / ir["app"]
        staging = out_root / f".staging_{ir['app']}_{os.getpid()}"
        if staging.exists():
            shutil.rmtree(staging)
        shutil.copytree(app_tmp, staging, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".mea_secret"))
        for tent in range(4):
            try:
                if destino.exists():
                    shutil.rmtree(destino)
                staging.rename(destino)
                break
            except PermissionError as pe:
                if tent < 3:
                    time.sleep(0.2)
                    continue
                shutil.rmtree(staging, ignore_errors=True)
                return {
                    "ok": False,
                    "app": ir["app"],
                    "gates": gates + [(f"Promocao para {destino}", False, f"Pasta em uso (feche o servidor rodando nela): {pe}")],
                    "e2e_logs": e2e_logs,
                    "ms": round((time.perf_counter() - t0) * 1000, 1),
                }

        return {
            "ok": True,
            "app": ir["app"],
            "destino": str(destino),
            "gates": gates,
            "e2e_logs": e2e_logs,
            "arquivos": sorted(str(p.relative_to(destino).as_posix()) for p in destino.rglob("*") if p.is_file()),
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        }


# ---------------------------------------------------------------------------
# DEMO COMPLETA: 6 BACKENDS SINGLE-ENTITY + ERP MULTI-ENTIDADE (4 TABELAS + FK + ROLLUP + ESTOQUE)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 95)
    print("MEA ZERO-LLM POLIGLOTA APP BUILDER v10.1 — 6 BACKENDS + ERP MULTI-ENTIDADE FK")
    print("=" * 95)

    ir_pedidos = {
        "app": "gestao_pedidos",
        "stack": {"backend": "python", "db": "sqlite", "frontend": "ts", "auth": "pbkdf2_hmac"},
        "entities": [{
            "name": "Pedido", "table": "pedidos",
            "fields": [
                {"name": "cliente", "type": "str", "required": True},
                {"name": "total", "type": "float", "required": True},
                {"name": "desconto", "type": "float", "required": False},
                {"name": "total_liquido", "type": "float", "required": False},
                {"name": "status", "type": "str", "required": False},
            ],
            "roles_read": ["admin", "user"], "roles_write": ["admin", "user"], "roles_delete": ["admin"],
        }],
        "rules": [
            {"type": "validate", "entity": "Pedido", "field": "total", "op": ">", "value": 0, "message": "Total deve ser maior que zero"},
            {"type": "compute_if", "entity": "Pedido", "when_field": "total", "op": ">", "threshold": 500, "target_field": "desconto", "formula": "percent_of", "source_field": "total", "factor": 0.10, "else_value": 0.0},
            {"type": "derive", "entity": "Pedido", "target_field": "total_liquido", "expr": "sub", "left": "total", "right": "desconto"},
            {"type": "state_transition", "entity": "Pedido", "field": "status", "initial": "criado", "transitions": {"criado": ["pago", "cancelado"], "pago": ["enviado"], "enviado": [], "cancelado": []}},
        ],
    }

    ir_erp = {
        "app": "erp_vendas",
        "stack": {"backend": "python", "db": "sqlite", "frontend": "ts", "auth": "pbkdf2_hmac"},
        "entities": [
            {
                "name": "Cliente", "table": "clientes",
                "fields": [{"name": "nome", "type": "str", "required": True}, {"name": "email", "type": "str", "required": True}],
                "roles_read": ["admin", "user"], "roles_write": ["admin", "user"], "roles_delete": ["admin"],
            },
            {
                "name": "Produto", "table": "produtos",
                "fields": [{"name": "nome", "type": "str", "required": True}, {"name": "preco", "type": "float", "required": True}, {"name": "estoque", "type": "int", "required": True}],
                "roles_read": ["admin", "user"], "roles_write": ["admin", "user"], "roles_delete": ["admin"],
            },
            {
                "name": "Pedido", "table": "pedidos",
                "fields": [
                    {"name": "cliente_id", "type": "fk", "references": "clientes", "display_field": "nome", "on_delete": "RESTRICT", "required": True},
                    {"name": "total", "type": "float", "required": False},
                    {"name": "desconto", "type": "float", "required": False},
                    {"name": "total_liquido", "type": "float", "required": False},
                    {"name": "status", "type": "str", "required": False},
                ],
                "roles_read": ["admin", "user"], "roles_write": ["admin", "user"], "roles_delete": ["admin"],
            },
            {
                "name": "ItemPedido", "table": "itens_pedido",
                "fields": [
                    {"name": "pedido_id", "type": "fk", "references": "pedidos", "display_field": "id", "on_delete": "RESTRICT", "required": True},
                    {"name": "produto_id", "type": "fk", "references": "produtos", "display_field": "nome", "on_delete": "RESTRICT", "required": True},
                    {"name": "qtd", "type": "int", "required": True},
                    {"name": "preco_unit", "type": "float", "required": True},
                    {"name": "subtotal", "type": "float", "required": False},
                ],
                "roles_read": ["admin", "user"], "roles_write": ["admin", "user"], "roles_delete": ["admin"],
            },
        ],
        "rules": [
            {"type": "validate", "entity": "Produto", "field": "estoque", "op": ">=", "value": 0, "message": "Estoque nao pode ser negativo"},
            {"type": "compute_if", "entity": "Pedido", "when_field": "total", "op": ">", "threshold": 500, "target_field": "desconto", "formula": "percent_of", "source_field": "total", "factor": 0.10, "else_value": 0.0},
            {"type": "derive", "entity": "Pedido", "target_field": "total_liquido", "expr": "sub", "left": "total", "right": "desconto"},
            {"type": "state_transition", "entity": "Pedido", "field": "status", "initial": "criado", "transitions": {"criado": ["pago", "cancelado"], "pago": ["enviado"], "enviado": [], "cancelado": []}},
            {"type": "validate", "entity": "ItemPedido", "field": "qtd", "op": ">", "value": 0, "message": "Quantidade deve ser maior que zero"},
            {"type": "derive", "entity": "ItemPedido", "target_field": "subtotal", "expr": "mul", "left": "qtd", "right": "preco_unit"},
            {"type": "adjust_parent", "entity": "ItemPedido", "fk_field": "produto_id", "parent_entity": "Produto", "parent_field": "estoque", "child_field": "qtd", "op": "sub", "min_after": 0, "restore_on_delete": True, "message": "Estoque insuficiente no Produto"},
            {"type": "rollup", "entity": "ItemPedido", "fk_field": "pedido_id", "parent_entity": "Pedido", "parent_field": "total", "child_field": "subtotal", "agg": "sum"},
        ],
    }

    suite = [
        ("PYTHON (gestao_pedidos)",      ir_pedidos),
        ("GO     (gestao_pedidos_go)",   {**json.loads(json.dumps(ir_pedidos)), "app": "gestao_pedidos_go",   "stack": {**ir_pedidos["stack"], "backend": "go"}}),
        ("NODE   (gestao_pedidos_node)", {**json.loads(json.dumps(ir_pedidos)), "app": "gestao_pedidos_node", "stack": {**ir_pedidos["stack"], "backend": "node"}}),
        ("PHP    (gestao_pedidos_php)",  {**json.loads(json.dumps(ir_pedidos)), "app": "gestao_pedidos_php",  "stack": {**ir_pedidos["stack"], "backend": "php"}}),
        ("JAVA17 (gestao_pedidos_java)", {**json.loads(json.dumps(ir_pedidos)), "app": "gestao_pedidos_java", "stack": {**ir_pedidos["stack"], "backend": "java"}}),
        ("RUST   (gestao_pedidos_rust)", {**json.loads(json.dumps(ir_pedidos)), "app": "gestao_pedidos_rust", "stack": {**ir_pedidos["stack"], "backend": "rust"}}),
        ("ERP MULTI-ENTIDADE FK + ESTOQUE + ROLLUP (erp_vendas)", ir_erp),
    ]
    for titulo, ir in suite:
        res = construir_app_zero_llm(ir)
        print(f"\n>>> {titulo} | {'CERTIFICADO' if res['ok'] else 'FALHOU'} em {res['ms']} ms")
        for gname, gok, gdet in res["gates"]:
            print(f"    [{'PASS' if gok else 'FAIL'}] {gname:<42} {gdet if not gok else ''}")
        if res["ok"]:
            print(f"    E2E ({len(res['e2e_logs'])}): " + " | ".join(l.replace("[OK] ", "") for l in res["e2e_logs"]))
