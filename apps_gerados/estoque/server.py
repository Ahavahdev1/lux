# -*- coding: utf-8 -*-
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
