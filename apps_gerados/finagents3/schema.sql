-- Gerado deterministicamente pelo MEA Zero-LLM App Builder v10.1
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS fornecedors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    cnpj TEXT NOT NULL,
    owner TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_fornecedors_owner ON fornecedors(owner);

CREATE TABLE IF NOT EXISTS notafiscals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_id INTEGER NOT NULL REFERENCES fornecedors(id) ON DELETE RESTRICT,
    numero TEXT NOT NULL,
    cfop TEXT NOT NULL,
    valor REAL NOT NULL,
    status TEXT NOT NULL,
    owner TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_notafiscals_owner ON notafiscals(owner);
CREATE INDEX IF NOT EXISTS idx_notafiscals_fornecedor_id ON notafiscals(fornecedor_id);

CREATE TABLE IF NOT EXISTS conciliacaos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nota_id INTEGER NOT NULL REFERENCES notafiscals(id) ON DELETE RESTRICT,
    valor_pago REAL NOT NULL,
    status TEXT NOT NULL,
    owner TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_conciliacaos_owner ON conciliacaos(owner);
CREATE INDEX IF NOT EXISTS idx_conciliacaos_nota_id ON conciliacaos(nota_id);
