<?php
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
