# -*- coding: utf-8 -*-
"""Persistencia SQLite 100% parametrizada (zero SQL injection)."""
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from auth import hash_password


class Repository:
    def __init__(self, db_path: Path, schema_path: Path, blueprint: Dict[str, Any]):
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)
        self.blueprint = blueprint
        self.entities_by_table = {e["table"]: e for e in blueprint["entities"]}
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(str(self.db_path))
        c.row_factory = sqlite3.Row
        return c

    def _init_db(self):
        schema = self.schema_path.read_text(encoding="utf-8")
        conn = self._conn()
        try:
            conn.executescript(schema)
            # Usuarios demo padrao (hash PBKDF2, nunca texto puro no banco!)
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

    def insert_row(self, table: str, data: Dict[str, Any], owner: str) -> Dict[str, Any]:
        ent = self.entities_by_table[table]
        cols = [f["name"] for f in ent["fields"]]
        vals = [data.get(c) for c in cols]
        cols_sql = ", ".join(cols + ["owner"])
        ph = ", ".join(["?"] * (len(cols) + 1))
        conn = self._conn()
        try:
            cur = conn.execute(f"INSERT INTO {table} ({cols_sql}) VALUES ({ph})", vals + [owner])
            conn.commit()
            row_id = int(cur.lastrowid)
        finally:
            conn.close()
        return self.get_row(table, row_id) or {"id": row_id}

    def update_field(self, table: str, row_id: int, field: str, value: Any) -> Optional[Dict[str, Any]]:
        ent = self.entities_by_table[table]
        allowed_fields = {f["name"] for f in ent["fields"]}
        if field not in allowed_fields:
            raise ValueError("Campo invalido")
        conn = self._conn()
        try:
            conn.execute(f"UPDATE {table} SET {field} = ? WHERE id = ?", (value, row_id))
            conn.commit()
        finally:
            conn.close()
        return self.get_row(table, row_id)

    def delete_row(self, table: str, row_id: int) -> bool:
        if table not in self.entities_by_table:
            raise ValueError("Tabela invalida")
        conn = self._conn()
        try:
            cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
