# -*- coding: utf-8 -*-
"""
Backends Node/JS (ESM stdlib) e PHP 8.2 (stdlib, sem Composer/pdo_sqlite)
para o MEA Zero-LLM App Builder v10.
Consomem EXATAMENTE o mesmo BlueprintIR + schema.sql + frontend TS.
"""


def gen_server_node() -> str:
    return r'''// API REST Node.js 100% stdlib (Zero-LLM, sem npm install) gerada pelo MEA App Builder v10.
import http from "node:http";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BLUEPRINT = JSON.parse(fs.readFileSync(path.join(__dirname, "blueprint.json"), "utf8"));
const FRONTEND_DIR = path.join(__dirname, "frontend");
const ENTITIES = Object.fromEntries(BLUEPRINT.entities.map((e) => [e.table, e]));
const SECRET = process.env.MEA_APP_SECRET || crypto.randomBytes(32).toString("hex");
const SQLITE_BIN = process.env.MEA_SQLITE3 || "sqlite3";
const PBKDF2_ITER = 120000;

function parseArgs(argv) {
  const out = { host: "127.0.0.1", port: 8080, db: path.join(__dirname, "app.db") };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--host" && argv[i + 1]) out.host = argv[++i];
    else if (argv[i] === "--port" && argv[i + 1]) out.port = Number(argv[++i]);
    else if (argv[i] === "--db" && argv[i + 1]) out.db = argv[++i];
  }
  return out;
}

const ARGS = parseArgs(process.argv);

function hashPassword(password, saltHex = null) {
  const salt = saltHex ? Buffer.from(saltHex, "hex") : crypto.randomBytes(16);
  const dk = crypto.pbkdf2Sync(String(password), salt, PBKDF2_ITER, 32, "sha256");
  return `${salt.toString("hex")}$${dk.toString("hex")}`;
}

function verifyPassword(password, stored) {
  if (!stored || !String(stored).includes("$")) return false;
  const [saltHex, dkHex] = String(stored).split("$", 2);
  const candHex = hashPassword(password, saltHex).split("$", 2)[1];
  const a = Buffer.from(candHex, "hex");
  const b = Buffer.from(dkHex, "hex");
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function createToken(username, role, ttlSec = 3600) {
  const payload = { sub: username, role, exp: Math.floor(Date.now() / 1000) + ttlSec };
  const raw = Buffer.from(JSON.stringify(payload), "utf8").toString("base64url");
  const sig = crypto.createHmac("sha256", SECRET).update(raw).digest("base64url");
  return `${raw}.${sig}`;
}

function verifyToken(token) {
  if (!token || !token.includes(".")) return null;
  const [raw, sigB64] = token.split(".", 2);
  const expB64 = crypto.createHmac("sha256", SECRET).update(raw).digest("base64url");
  const a = Buffer.from(sigB64, "ascii");
  const b = Buffer.from(expB64, "ascii");
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  try {
    const payload = JSON.parse(Buffer.from(raw, "base64url").toString("utf8"));
    if (Number(payload.exp || 0) < Math.floor(Date.now() / 1000)) return null;
    return payload;
  } catch {
    return null;
  }
}

function sqlLit(v) {
  if (v === null || v === undefined) return "NULL";
  if (typeof v === "boolean") return v ? "1" : "0";
  if (typeof v === "number") return Number.isFinite(v) ? String(v) : "0";
  // Hex literal evita 100% qualquer SQL injection
  return `CAST(X'${Buffer.from(String(v), "utf8").toString("hex")}' AS TEXT)`;
}

function execSQL(sql, asJson = false) {
  const args = ["-cmd", ".timeout 5000"];
  if (asJson) args.push("-json");
  args.push(ARGS.db);
  const res = spawnSync(SQLITE_BIN, args, { input: sql, encoding: "utf8" });
  if (res.error) throw res.error;
  if (res.status !== 0) throw new Error((res.stderr || res.stdout || "sqlite3 error").trim());
  return (res.stdout || "").trim();
}

function queryRows(sql) {
  const raw = execSQL(sql, true);
  if (!raw) return [];
  const parsed = JSON.parse(raw);
  return Array.isArray(parsed) ? parsed : [];
}

function initDB() {
  const schema = fs.readFileSync(path.join(__dirname, "schema.sql"), "utf8");
  const sql = `${schema}\n` +
    `INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (${sqlLit("admin")}, ${sqlLit(hashPassword("Admin@123"))}, ${sqlLit("admin")});\n` +
    `INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (${sqlLit("operador")}, ${sqlLit(hashPassword("User@123"))}, ${sqlLit("user")});\n`;
  execSQL(sql, false);
}

function checkOp(actual, op, expected) {
  if (op === "non_empty") return actual !== null && actual !== undefined && String(actual).trim() !== "";
  if (actual === null || actual === undefined) return false;
  if (op === ">") return actual > expected;
  if (op === ">=") return actual >= expected;
  if (op === "<") return actual < expected;
  if (op === "<=") return actual <= expected;
  if (op === "==") return actual == expected;
  if (op === "!=") return actual != expected;
  return false;
}

function stateRule(entityName) {
  return (BLUEPRINT.rules || []).find((r) => r.type === "state_transition" && r.entity === entityName) || null;
}

function applyCreateRules(entityName, data) {
  const payload = { ...data };
  const errors = [];
  const rules = BLUEPRINT.rules || [];

  const st = stateRule(entityName);
  if (st) payload[st.field] = st.initial;

  for (const r of rules) {
    if (r.type === "validate" && r.entity === entityName) {
      if (!checkOp(payload[r.field], r.op, r.value)) {
        errors.push(r.message || `Regra invalida em ${r.field}`);
      }
    }
  }
  if (errors.length > 0) return { ok: false, payload, errors };

  for (const r of rules) {
    if (r.type === "compute_if" && r.entity === entityName) {
      if (checkOp(payload[r.when_field], r.op, r.threshold)) {
        if (r.formula === "percent_of") {
          payload[r.target_field] = Math.round(Number(payload[r.source_field]) * Number(r.factor) * 100) / 100;
        } else if (r.formula === "set_value") {
          payload[r.target_field] = r.then_value;
        } else {
          payload[r.target_field] = r.else_value ?? 0.0;
        }
      } else {
        payload[r.target_field] = r.else_value ?? 0.0;
      }
    }
  }

  for (const r of rules) {
    if (r.type === "derive" && r.entity === entityName) {
      const lv = Number(payload[r.left] ?? 0);
      const rv = Number(payload[r.right] ?? 0);
      let res = 0;
      if (r.expr === "add") res = lv + rv;
      else if (r.expr === "sub") res = lv - rv;
      else if (r.expr === "mul") res = lv * rv;
      payload[r.target_field] = Math.round(res * 100) / 100;
    }
  }

  return { ok: true, payload, errors: [] };
}

function coerceFields(ent, body) {
  const autoFields = new Set();
  for (const r of BLUEPRINT.rules || []) {
    if (r.entity !== ent.name) continue;
    if (r.type === "compute_if" || r.type === "derive") autoFields.add(r.target_field);
    if (r.type === "state_transition") autoFields.add(r.field);
  }
  const out = {};
  const errs = [];
  for (const f of ent.fields) {
    const raw = body[f.name];
    const empty = raw === undefined || raw === null || (typeof raw === "string" && raw.trim() === "");
    if (empty) {
      if (autoFields.has(f.name)) {
        out[f.name] = f.type === "float" || f.type === "int" || f.type === "bool" ? 0 : "";
        continue;
      }
      if (f.required !== false) errs.push(`Campo obrigatorio ausente: ${f.name}`);
      continue;
    }
    if (f.type === "int") {
      const n = Number(raw);
      if (!Number.isFinite(n)) errs.push(`Tipo invalido para ${f.name} (esperado int)`);
      else out[f.name] = Math.trunc(n);
    } else if (f.type === "float") {
      const n = Number(raw);
      if (!Number.isFinite(n)) errs.push(`Tipo invalido para ${f.name} (esperado float)`);
      else out[f.name] = n;
    } else if (f.type === "bool") {
      out[f.name] = raw ? 1 : 0;
    } else {
      out[f.name] = String(raw).trim();
    }
  }
  return { out, errs };
}

function sendJSON(res, code, data) {
  const raw = Buffer.from(JSON.stringify(data), "utf8");
  res.writeHead(code, { "Content-Type": "application/json; charset=utf-8", "Content-Length": raw.length });
  res.end(raw);
}

function sendFile(res, filePath, ctype) {
  if (!fs.existsSync(filePath)) return sendJSON(res, 404, { error: "Arquivo nao encontrado" });
  const raw = fs.readFileSync(filePath);
  res.writeHead(200, { "Content-Type": ctype, "Content-Length": raw.length });
  res.end(raw);
}

function readJSON(req) {
  return new Promise((resolve) => {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      if (chunks.length === 0) return resolve({});
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString("utf8")));
      } catch {
        resolve({});
      }
    });
  });
}

function authUser(req) {
  const hdr = req.headers.authorization || "";
  if (!hdr.startsWith("Bearer ")) return null;
  return verifyToken(hdr.slice(7).trim());
}

initDB();

const server = http.createServer(async (req, res) => {
  try {
    const pathname = (req.url || "/").split("?", 1)[0];
    const method = req.method || "GET";

    if (method === "GET") {
      if (pathname === "/") return sendFile(res, path.join(FRONTEND_DIR, "index.html"), "text/html; charset=utf-8");
      if (pathname === "/style.css") return sendFile(res, path.join(FRONTEND_DIR, "style.css"), "text/css; charset=utf-8");
      if (pathname === "/api_client.js") return sendFile(res, path.join(FRONTEND_DIR, "api_client.js"), "application/javascript; charset=utf-8");
      if (pathname === "/api/health") return sendJSON(res, 200, { status: "ok", app: BLUEPRINT.app, backend: "node" });
      if (pathname === "/api/me") {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        return sendJSON(res, 200, { user: u.sub, role: u.role });
      }
      const mList = pathname.match(/^\/api\/([a-z][a-z0-9_]*)$/);
      if (mList && ENTITIES[mList[1]]) {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        const ent = ENTITIES[mList[1]];
        if (!(ent.roles_read || ["admin", "user"]).includes(u.role)) return sendJSON(res, 403, { error: "Sem permissao" });
        return sendJSON(res, 200, queryRows(`SELECT * FROM ${ent.table} ORDER BY id DESC;`));
      }
      const mOne = pathname.match(/^\/api\/([a-z][a-z0-9_]*)\/([0-9]+)$/);
      if (mOne && ENTITIES[mOne[1]]) {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        const ent = ENTITIES[mOne[1]];
        if (!(ent.roles_read || ["admin", "user"]).includes(u.role)) return sendJSON(res, 403, { error: "Sem permissao" });
        const rows = queryRows(`SELECT * FROM ${ent.table} WHERE id = ${Number(mOne[2])};`);
        return rows.length ? sendJSON(res, 200, rows[0]) : sendJSON(res, 404, { error: "Nao encontrado" });
      }
    }

    if (method === "POST") {
      const body = await readJSON(req);
      if (pathname === "/api/login") {
        const uname = String(body.username || "").trim();
        const rows = queryRows(`SELECT id, username, password_hash, role FROM users WHERE username = ${sqlLit(uname)};`);
        if (!rows.length || !verifyPassword(String(body.password || ""), rows[0].password_hash)) {
          return sendJSON(res, 401, { error: "Credenciais invalidas" });
        }
        const tok = createToken(rows[0].username, rows[0].role);
        return sendJSON(res, 200, { token: tok, user: rows[0].username, role: rows[0].role });
      }
      const mCreate = pathname.match(/^\/api\/([a-z][a-z0-9_]*)$/);
      if (mCreate && ENTITIES[mCreate[1]]) {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        const ent = ENTITIES[mCreate[1]];
        if (!(ent.roles_write || ["admin", "user"]).includes(u.role)) return sendJSON(res, 403, { error: "Sem permissao" });
        const { out, errs } = coerceFields(ent, body);
        if (errs.length) return sendJSON(res, 400, { errors: errs });
        const { ok, payload, errors } = applyCreateRules(ent.name, out);
        if (!ok) return sendJSON(res, 400, { errors });
        const cols = ent.fields.map((f) => f.name).concat(["owner"]);
        const vals = ent.fields.map((f) => sqlLit(payload[f.name])).concat([sqlLit(u.sub)]);
        const rows = queryRows(
          `INSERT INTO ${ent.table} (${cols.join(", ")}) VALUES (${vals.join(", ")}); ` +
          `SELECT * FROM ${ent.table} WHERE id = last_insert_rowid();`
        );
        return sendJSON(res, 201, rows[0]);
      }
      const mTr = pathname.match(/^\/api\/([a-z][a-z0-9_]*)\/([0-9]+)\/transition$/);
      if (mTr && ENTITIES[mTr[1]]) {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        const ent = ENTITIES[mTr[1]];
        if (!(ent.roles_write || ["admin", "user"]).includes(u.role)) return sendJSON(res, 403, { error: "Sem permissao" });
        const info = stateRule(ent.name);
        if (!info) return sendJSON(res, 400, { error: "Entidade sem maquina de estados" });
        const rid = Number(mTr[2]);
        const rows = queryRows(`SELECT * FROM ${ent.table} WHERE id = ${rid};`);
        if (!rows.length) return sendJSON(res, 404, { error: "Registro nao encontrado" });
        const cur = String(rows[0][info.field]);
        const nxt = String(body.next || "").trim();
        const allowed = info.transitions[cur] || [];
        if (!allowed.includes(nxt)) {
          return sendJSON(res, 400, { error: `Transicao invalida: ${cur} -> ${nxt}` });
        }
        const upd = queryRows(`UPDATE ${ent.table} SET ${info.field} = ${sqlLit(nxt)} WHERE id = ${rid}; SELECT * FROM ${ent.table} WHERE id = ${rid};`);
        return sendJSON(res, 200, upd[0]);
      }
    }

    if (method === "DELETE") {
      const mDel = pathname.match(/^\/api\/([a-z][a-z0-9_]*)\/([0-9]+)$/);
      if (mDel && ENTITIES[mDel[1]]) {
        const u = authUser(req);
        if (!u) return sendJSON(res, 401, { error: "Nao autenticado" });
        const ent = ENTITIES[mDel[1]];
        if (!(ent.roles_delete || ["admin"]).includes(u.role)) return sendJSON(res, 403, { error: "Somente admin pode excluir" });
        const rid = Number(mDel[2]);
        const rows = queryRows(`DELETE FROM ${ent.table} WHERE id = ${rid}; SELECT changes() AS deleted_count;`);
        return rows.length && Number(rows[0].deleted_count) > 0
          ? sendJSON(res, 200, { deleted: true })
          : sendJSON(res, 404, { error: "Nao encontrado" });
      }
    }

    sendJSON(res, 404, { error: "Rota inexistente" });
  } catch (err) {
    sendJSON(res, 500, { error: String(err?.message || err) });
  }
});

server.listen(ARGS.port, ARGS.host, () => {
  const addr = server.address();
  process.stdout.write(`READY ${addr.port}\n`);
});
'''


def gen_router_php() -> str:
    return r'''<?php
// API REST PHP 8.2 100% stdlib (sem Composer e sem depender de pdo_sqlite) — MEA App Builder v10.
declare(strict_types=1);

$BASE_DIR = __DIR__;
$BLUEPRINT = json_decode(file_get_contents($BASE_DIR . '/blueprint.json'), true);
$FRONTEND_DIR = $BASE_DIR . '/frontend';
$DB_PATH = getenv('MEA_DB_PATH') ?: ($BASE_DIR . '/app.db');
$SQLITE_BIN = getenv('MEA_SQLITE3') ?: 'sqlite3';

$SECRET = getenv('MEA_APP_SECRET');
if (!$SECRET) {
    $secFile = $BASE_DIR . '/.mea_secret';
    if (file_exists($secFile)) {
        $SECRET = trim(file_get_contents($secFile));
    } else {
        $SECRET = bin2hex(random_bytes(32));
        file_put_contents($secFile, $SECRET);
    }
}

$ENTITIES = [];
foreach ($BLUEPRINT['entities'] as $e) {
    $ENTITIES[$e['table']] = $e;
}

function b64url_encode(string $s): string {
    return rtrim(strtr(base64_encode($s), '+/', '-_'), '=');
}
function b64url_decode(string $s): string {
    $pad = (4 - strlen($s) % 4) % 4;
    return base64_decode(strtr($s . str_repeat('=', $pad), '-_', '+/'));
}

function hash_pw(string $pw, ?string $saltHex = null): string {
    $salt = $saltHex ? hex2bin($saltHex) : random_bytes(16);
    $dkHex = hash_pbkdf2('sha256', $pw, $salt, 120000, 64, false);
    return bin2hex($salt) . '$' . $dkHex;
}
function verify_pw(string $pw, string $stored): bool {
    if (!str_contains($stored, '$')) return false;
    [$saltHex, $dkHex] = explode('$', $stored, 2);
    $cand = explode('$', hash_pw($pw, $saltHex), 2)[1];
    return hash_equals($dkHex, $cand);
}

function create_token(string $user, string $role, string $secret, int $ttl = 3600): string {
    $raw = b64url_encode(json_encode(['sub' => $user, 'role' => $role, 'exp' => time() + $ttl]));
    $sig = b64url_encode(hash_hmac('sha256', $raw, $secret, true));
    return $raw . '.' . $sig;
}
function verify_token(string $tok, string $secret): ?array {
    if (!$tok || !str_contains($tok, '.')) return null;
    [$raw, $sig] = explode('.', $tok, 2);
    $exp = b64url_encode(hash_hmac('sha256', $raw, $secret, true));
    if (!hash_equals($exp, $sig)) return null;
    $payload = json_decode(b64url_decode($raw), true);
    if (!is_array($payload) || (int)($payload['exp'] ?? 0) < time()) return null;
    return $payload;
}

function sql_lit(mixed $v): string {
    if ($v === null) return 'NULL';
    if (is_bool($v)) return $v ? '1' : '0';
    if (is_int($v) || is_float($v)) return (string)$v;
    return "CAST(X'" . bin2hex((string)$v) . "' AS TEXT)";
}

function exec_sql(string $sql, bool $asJson = false): string {
    global $SQLITE_BIN, $DB_PATH;
    $cmd = [$SQLITE_BIN, '-cmd', '.timeout 5000'];
    if ($asJson) $cmd[] = '-json';
    $cmd[] = $DB_PATH;
    $desc = [0 => ['pipe', 'r'], 1 => ['pipe', 'w'], 2 => ['pipe', 'w']];
    $proc = proc_open($cmd, $desc, $pipes);
    if (!is_resource($proc)) throw new RuntimeException('Falha ao abrir sqlite3');
    fwrite($pipes[0], $sql);
    fclose($pipes[0]);
    $out = stream_get_contents($pipes[1]);
    $err = stream_get_contents($pipes[2]);
    fclose($pipes[1]);
    fclose($pipes[2]);
    $code = proc_close($proc);
    if ($code !== 0) throw new RuntimeException(trim($err ?: $out ?: 'sqlite3 error'));
    return trim($out);
}

function query_rows(string $sql): array {
    $raw = exec_sql($sql, true);
    if ($raw === '') return [];
    $arr = json_decode($raw, true);
    return is_array($arr) ? $arr : [];
}

function init_db_if_needed(): void {
    global $BASE_DIR, $DB_PATH;
    if (file_exists($DB_PATH) && filesize($DB_PATH) > 0) return;
    $schema = file_get_contents($BASE_DIR . '/schema.sql');
    $sql = $schema . "\n"
        . "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (" . sql_lit('admin') . ", " . sql_lit(hash_pw('Admin@123')) . ", " . sql_lit('admin') . ");\n"
        . "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (" . sql_lit('operador') . ", " . sql_lit(hash_pw('User@123')) . ", " . sql_lit('user') . ");\n";
    exec_sql($sql, false);
}

function check_op(mixed $actual, string $op, mixed $expected): bool {
    if ($op === 'non_empty') return $actual !== null && trim((string)$actual) !== '';
    if ($actual === null) return false;
    return match ($op) {
        '>'  => $actual > $expected,
        '>=' => $actual >= $expected,
        '<'  => $actual < $expected,
        '<=' => $actual <= $expected,
        '==' => $actual == $expected,
        '!=' => $actual != $expected,
        default => false,
    };
}

function state_rule(string $ename): ?array {
    global $BLUEPRINT;
    foreach ($BLUEPRINT['rules'] ?? [] as $r) {
        if ($r['type'] === 'state_transition' && $r['entity'] === $ename) return $r;
    }
    return null;
}

function apply_create_rules(string $ename, array $data): array {
    global $BLUEPRINT;
    $payload = $data;
    $errors = [];
    $rules = $BLUEPRINT['rules'] ?? [];

    $st = state_rule($ename);
    if ($st) $payload[$st['field']] = $st['initial'];

    foreach ($rules as $r) {
        if ($r['type'] === 'validate' && $r['entity'] === $ename) {
            if (!check_op($payload[$r['field']] ?? null, $r['op'], $r['value'] ?? null)) {
                $errors[] = $r['message'] ?? ('Regra invalida em ' . $r['field']);
            }
        }
    }
    if ($errors) return [false, $payload, $errors];

    foreach ($rules as $r) {
        if ($r['type'] === 'compute_if' && $r['entity'] === $ename) {
            if (check_op($payload[$r['when_field']] ?? null, $r['op'], $r['threshold'] ?? null)) {
                if (($r['formula'] ?? '') === 'percent_of') {
                    $payload[$r['target_field']] = round((float)$payload[$r['source_field']] * (float)$r['factor'], 2);
                } elseif (($r['formula'] ?? '') === 'set_value') {
                    $payload[$r['target_field']] = $r['then_value'];
                } else {
                    $payload[$r['target_field']] = $r['else_value'] ?? 0.0;
                }
            } else {
                $payload[$r['target_field']] = $r['else_value'] ?? 0.0;
            }
        }
    }

    foreach ($rules as $r) {
        if ($r['type'] === 'derive' && $r['entity'] === $ename) {
            $lv = (float)($payload[$r['left']] ?? 0);
            $rv = (float)($payload[$r['right']] ?? 0);
            $res = match ($r['expr']) {
                'add' => $lv + $rv,
                'sub' => $lv - $rv,
                'mul' => $lv * $rv,
                default => 0.0,
            };
            $payload[$r['target_field']] = round($res, 2);
        }
    }
    return [true, $payload, []];
}

function coerce_fields(array $ent, array $body): array {
    global $BLUEPRINT;
    $auto = [];
    foreach ($BLUEPRINT['rules'] ?? [] as $r) {
        if ($r['entity'] !== $ent['name']) continue;
        if ($r['type'] === 'compute_if' || $r['type'] === 'derive') $auto[$r['target_field']] = true;
        if ($r['type'] === 'state_transition') $auto[$r['field']] = true;
    }
    $out = [];
    $errs = [];
    foreach ($ent['fields'] as $f) {
        $fn = $f['name'];
        $ft = $f['type'];
        $raw = $body[$fn] ?? null;
        $empty = ($raw === null) || (is_string($raw) && trim($raw) === '');
        if ($empty) {
            if (isset($auto[$fn])) {
                $out[$fn] = ($ft === 'float' || $ft === 'int' || $ft === 'bool') ? 0 : '';
                continue;
            }
            if ($f['required'] ?? true) $errs[] = "Campo obrigatorio ausente: $fn";
            continue;
        }
        if ($ft === 'int') {
            if (!is_numeric($raw)) $errs[] = "Tipo invalido para $fn";
            else $out[$fn] = (int)$raw;
        } elseif ($ft === 'float') {
            if (!is_numeric($raw)) $errs[] = "Tipo invalido para $fn";
            else $out[$fn] = (float)$raw;
        } elseif ($ft === 'bool') {
            $out[$fn] = $raw ? 1 : 0;
        } else {
            $out[$fn] = trim((string)$raw);
        }
    }
    return [$out, $errs];
}

function send_json(int $code, mixed $data): never {
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

function send_file(string $path, string $ctype): never {
    if (!file_exists($path)) send_json(404, ['error' => 'Arquivo nao encontrado']);
    http_response_code(200);
    header('Content-Type: ' . $ctype);
    readfile($path);
    exit;
}

function auth_user(): ?array {
    global $SECRET;
    $hdr = $_SERVER['HTTP_AUTHORIZATION'] ?? '';
    if (!str_starts_with($hdr, 'Bearer ')) return null;
    return verify_token(trim(substr($hdr, 7)), $SECRET);
}

function read_json_body(): array {
    $raw = file_get_contents('php://input');
    if (!$raw) return [];
    $d = json_decode($raw, true);
    return is_array($d) ? $d : [];
}

try {
    init_db_if_needed();
    $path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

    if ($method === 'GET') {
        if ($path === '/') send_file($FRONTEND_DIR . '/index.html', 'text/html; charset=utf-8');
        if ($path === '/style.css') send_file($FRONTEND_DIR . '/style.css', 'text/css; charset=utf-8');
        if ($path === '/api_client.js') send_file($FRONTEND_DIR . '/api_client.js', 'application/javascript; charset=utf-8');
        if ($path === '/api/health') send_json(200, ['status' => 'ok', 'app' => $BLUEPRINT['app'], 'backend' => 'php']);
        if ($path === '/api/me') {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            send_json(200, ['user' => $u['sub'], 'role' => $u['role']]);
        }
        if (preg_match('#^/api/([a-z][a-z0-9_]*)$#', $path, $m) && isset($ENTITIES[$m[1]])) {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            $ent = $ENTITIES[$m[1]];
            if (!in_array($u['role'], $ent['roles_read'] ?? ['admin', 'user'], true)) send_json(403, ['error' => 'Sem permissao']);
            send_json(200, query_rows("SELECT * FROM {$ent['table']} ORDER BY id DESC;"));
        }
        if (preg_match('#^/api/([a-z][a-z0-9_]*)/([0-9]+)$#', $path, $m) && isset($ENTITIES[$m[1]])) {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            $ent = $ENTITIES[$m[1]];
            if (!in_array($u['role'], $ent['roles_read'] ?? ['admin', 'user'], true)) send_json(403, ['error' => 'Sem permissao']);
            $rows = query_rows("SELECT * FROM {$ent['table']} WHERE id = " . (int)$m[2] . ";");
            if (!$rows) send_json(404, ['error' => 'Nao encontrado']);
            send_json(200, $rows[0]);
        }
    }

    if ($method === 'POST') {
        $body = read_json_body();
        if ($path === '/api/login') {
            $uname = trim((string)($body['username'] ?? ''));
            $rows = query_rows("SELECT id, username, password_hash, role FROM users WHERE username = " . sql_lit($uname) . ";");
            if (!$rows || !verify_pw((string)($body['password'] ?? ''), (string)$rows[0]['password_hash'])) {
                send_json(401, ['error' => 'Credenciais invalidas']);
            }
            $tok = create_token($rows[0]['username'], $rows[0]['role'], $SECRET);
            send_json(200, ['token' => $tok, 'user' => $rows[0]['username'], 'role' => $rows[0]['role']]);
        }
        if (preg_match('#^/api/([a-z][a-z0-9_]*)$#', $path, $m) && isset($ENTITIES[$m[1]])) {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            $ent = $ENTITIES[$m[1]];
            if (!in_array($u['role'], $ent['roles_write'] ?? ['admin', 'user'], true)) send_json(403, ['error' => 'Sem permissao']);
            [$coerced, $cErrs] = coerce_fields($ent, $body);
            if ($cErrs) send_json(400, ['errors' => $cErrs]);
            [$ok, $processed, $rErrs] = apply_create_rules($ent['name'], $coerced);
            if (!$ok) send_json(400, ['errors' => $rErrs]);
            $cols = [];
            $vals = [];
            foreach ($ent['fields'] as $f) {
                $cols[] = $f['name'];
                $vals[] = sql_lit($processed[$f['name']] ?? null);
            }
            $cols[] = 'owner';
            $vals[] = sql_lit($u['sub']);
            $sql = "INSERT INTO {$ent['table']} (" . implode(', ', $cols) . ") VALUES (" . implode(', ', $vals) . "); SELECT * FROM {$ent['table']} WHERE id = last_insert_rowid();";
            $rows = query_rows($sql);
            send_json(201, $rows[0]);
        }
        if (preg_match('#^/api/([a-z][a-z0-9_]*)/([0-9]+)/transition$#', $path, $m) && isset($ENTITIES[$m[1]])) {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            $ent = $ENTITIES[$m[1]];
            if (!in_array($u['role'], $ent['roles_write'] ?? ['admin', 'user'], true)) send_json(403, ['error' => 'Sem permissao']);
            $info = state_rule($ent['name']);
            if (!$info) send_json(400, ['error' => 'Entidade sem maquina de estados']);
            $rid = (int)$m[2];
            $rows = query_rows("SELECT * FROM {$ent['table']} WHERE id = $rid;");
            if (!$rows) send_json(404, ['error' => 'Registro nao encontrado']);
            $cur = (string)$rows[0][$info['field']];
            $nxt = trim((string)($body['next'] ?? ''));
            $allowed = $info['transitions'][$cur] ?? [];
            if (!in_array($nxt, $allowed, true)) send_json(400, ['error' => "Transicao invalida: $cur -> $nxt"]);
            $upd = query_rows("UPDATE {$ent['table']} SET {$info['field']} = " . sql_lit($nxt) . " WHERE id = $rid; SELECT * FROM {$ent['table']} WHERE id = $rid;");
            send_json(200, $upd[0]);
        }
    }

    if ($method === 'DELETE') {
        if (preg_match('#^/api/([a-z][a-z0-9_]*)/([0-9]+)$#', $path, $m) && isset($ENTITIES[$m[1]])) {
            $u = auth_user();
            if (!$u) send_json(401, ['error' => 'Nao autenticado']);
            $ent = $ENTITIES[$m[1]];
            if (!in_array($u['role'], $ent['roles_delete'] ?? ['admin'], true)) send_json(403, ['error' => 'Somente admin pode excluir']);
            $rid = (int)$m[2];
            $rows = query_rows("DELETE FROM {$ent['table']} WHERE id = $rid; SELECT changes() AS deleted_count;");
            if ($rows && (int)$rows[0]['deleted_count'] > 0) send_json(200, ['deleted' => true]);
            send_json(404, ['error' => 'Nao encontrado']);
        }
    }

    send_json(404, ['error' => 'Rota inexistente']);
} catch (Throwable $ex) {
    send_json(500, ['error' => $ex->getMessage()]);
}
'''
