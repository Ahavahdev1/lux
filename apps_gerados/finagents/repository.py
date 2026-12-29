# -*- coding: utf-8 -*-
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
