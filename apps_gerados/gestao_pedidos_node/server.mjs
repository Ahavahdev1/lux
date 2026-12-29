// API REST Node.js 100% stdlib (Zero-LLM, sem npm install) gerada pelo MEA App Builder v10.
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
