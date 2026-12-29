// API REST Java 17 100% JDK stdlib (sem Maven/Gradle/JDBC) — MEA App Builder v10.
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import javax.crypto.Mac;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;
import java.io.*;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class Server {
    static final int PBKDF2_ITER = 120_000;
    static final SecureRandom RNG = new SecureRandom();
    static final Pattern RE_LIST = Pattern.compile("^/api/([a-z][a-z0-9_]*)$");
    static final Pattern RE_ONE  = Pattern.compile("^/api/([a-z][a-z0-9_]*)/([0-9]+)$");
    static final Pattern RE_TR   = Pattern.compile("^/api/([a-z][a-z0-9_]*)/([0-9]+)/transition$");

    static Path BASE_DIR;
    static Path FE_DIR;
    static String DB_PATH;
    static String SQLITE_BIN;
    static String SECRET;
    static Map<String, Object> BLUEPRINT;
    static Map<String, Map<String, Object>> ENTITIES = new LinkedHashMap<>();

    // ---------- JSON Parser & Serializer (Zero deps) ----------
    static class JsonParser {
        final String s;
        int i = 0;
        JsonParser(String s) { this.s = s; }
        void ws() {
            while (i < s.length() && " \t\r\n".indexOf(s.charAt(i)) >= 0) i++;
        }
        Object parse() {
            ws();
            if (i >= s.length()) return null;
            char c = s.charAt(i);
            if (c == '{') return parseObj();
            if (c == '[') return parseArr();
            if (c == '"') return parseStr();
            if (c == 't') { i += 4; return Boolean.TRUE; }
            if (c == 'f') { i += 5; return Boolean.FALSE; }
            if (c == 'n') { i += 4; return null; }
            return parseNum();
        }
        Map<String, Object> parseObj() {
            Map<String, Object> m = new LinkedHashMap<>();
            i++; ws();
            if (i < s.length() && s.charAt(i) == '}') { i++; return m; }
            while (i < s.length()) {
                ws();
                String k = parseStr();
                ws(); i++; // ':'
                Object v = parse();
                m.put(k, v);
                ws();
                if (i < s.length() && s.charAt(i) == ',') { i++; continue; }
                if (i < s.length() && s.charAt(i) == '}') { i++; break; }
            }
            return m;
        }
        List<Object> parseArr() {
            List<Object> list = new ArrayList<>();
            i++; ws();
            if (i < s.length() && s.charAt(i) == ']') { i++; return list; }
            while (i < s.length()) {
                list.add(parse());
                ws();
                if (i < s.length() && s.charAt(i) == ',') { i++; continue; }
                if (i < s.length() && s.charAt(i) == ']') { i++; break; }
            }
            return list;
        }
        String parseStr() {
            i++; // '"'
            StringBuilder sb = new StringBuilder();
            while (i < s.length()) {
                char c = s.charAt(i++);
                if (c == '"') break;
                if (c == '\\' && i < s.length()) {
                    char e = s.charAt(i++);
                    switch (e) {
                        case '"' -> sb.append('"');
                        case '\\' -> sb.append('\\');
                        case '/' -> sb.append('/');
                        case 'b' -> sb.append('\b');
                        case 'f' -> sb.append('\f');
                        case 'n' -> sb.append('\n');
                        case 'r' -> sb.append('\r');
                        case 't' -> sb.append('\t');
                        case 'u' -> {
                            String hx = s.substring(i, i + 4);
                            sb.append((char) Integer.parseInt(hx, 16));
                            i += 4;
                        }
                        default -> sb.append(e);
                    }
                } else {
                    sb.append(c);
                }
            }
            return sb.toString();
        }
        Object parseNum() {
            int start = i;
            if (i < s.length() && s.charAt(i) == '-') i++;
            while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            boolean isFloat = false;
            if (i < s.length() && s.charAt(i) == '.') {
                isFloat = true; i++;
                while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            }
            if (i < s.length() && (s.charAt(i) == 'e' || s.charAt(i) == 'E')) {
                isFloat = true; i++;
                if (i < s.length() && (s.charAt(i) == '+' || s.charAt(i) == '-')) i++;
                while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            }
            String num = s.substring(start, i);
            return isFloat ? Double.parseDouble(num) : Long.parseLong(num);
        }
    }

    static String jsonEsc(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (int idx = 0; idx < s.length(); idx++) {
            char c = s.charAt(idx);
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> {
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                }
            }
        }
        return sb.append('"').toString();
    }

    @SuppressWarnings("unchecked")
    static String toJson(Object o) {
        if (o == null) return "null";
        if (o instanceof Double d) {
            if (Double.isFinite(d) && d == Math.rint(d) && Math.abs(d) < 9e15) {
                return Long.toString(d.longValue());
            }
            return d.toString();
        }
        if (o instanceof Boolean || o instanceof Number) return o.toString();
        if (o instanceof String s) return jsonEsc(s);
        if (o instanceof Map<?, ?> m) {
            StringBuilder sb = new StringBuilder("{");
            boolean first = true;
            for (Map.Entry<?, ?> e : m.entrySet()) {
                if (!first) sb.append(',');
                first = false;
                sb.append(jsonEsc(String.valueOf(e.getKey()))).append(':').append(toJson(e.getValue()));
            }
            return sb.append('}').toString();
        }
        if (o instanceof Collection<?> col) {
            StringBuilder sb = new StringBuilder("[");
            boolean first = true;
            for (Object it : col) {
                if (!first) sb.append(',');
                first = false;
                sb.append(toJson(it));
            }
            return sb.append(']').toString();
        }
        return jsonEsc(o.toString());
    }

    // ---------- Crypto: PBKDF2-HMAC-SHA256 + Token HMAC-SHA256 ----------
    static String toHex(byte[] b) {
        StringBuilder sb = new StringBuilder(b.length * 2);
        for (byte x : b) sb.append(String.format("%02x", x));
        return sb.toString();
    }
    static byte[] fromHex(String h) {
        byte[] out = new byte[h.length() / 2];
        for (int i = 0; i < out.length; i++) out[i] = (byte) Integer.parseInt(h.substring(2 * i, 2 * i + 2), 16);
        return out;
    }
    static String hashPassword(String pw, byte[] saltOpt) throws Exception {
        byte[] salt = saltOpt;
        if (salt == null) { salt = new byte[16]; RNG.nextBytes(salt); }
        PBEKeySpec spec = new PBEKeySpec(pw.toCharArray(), salt, PBKDF2_ITER, 256);
        byte[] dk = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
        return toHex(salt) + "$" + toHex(dk);
    }
    static boolean verifyPassword(String pw, String stored) {
        try {
            String[] parts = stored.split("\\$", 2);
            if (parts.length != 2) return false;
            byte[] salt = fromHex(parts[0]);
            byte[] expected = fromHex(parts[1]);
            PBEKeySpec spec = new PBEKeySpec(pw.toCharArray(), salt, PBKDF2_ITER, 256);
            byte[] cand = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
            return MessageDigest.isEqual(cand, expected);
        } catch (Exception e) {
            return false;
        }
    }
    static byte[] hmacSha256(String data, String secret) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return mac.doFinal(data.getBytes(StandardCharsets.UTF_8));
    }
    static String createToken(String user, String role) throws Exception {
        Map<String, Object> p = new LinkedHashMap<>();
        p.put("sub", user);
        p.put("role", role);
        p.put("exp", Instant.now().getEpochSecond() + 3600);
        String raw = Base64.getUrlEncoder().withoutPadding().encodeToString(toJson(p).getBytes(StandardCharsets.UTF_8));
        String sig = Base64.getUrlEncoder().withoutPadding().encodeToString(hmacSha256(raw, SECRET));
        return raw + "." + sig;
    }
    @SuppressWarnings("unchecked")
    static Map<String, Object> verifyToken(String tok) {
        try {
            if (tok == null || !tok.contains(".")) return null;
            String[] parts = tok.split("\\.", 2);
            String expSig = Base64.getUrlEncoder().withoutPadding().encodeToString(hmacSha256(parts[0], SECRET));
            if (!MessageDigest.isEqual(parts[1].getBytes(StandardCharsets.US_ASCII), expSig.getBytes(StandardCharsets.US_ASCII))) return null;
            String json = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
            Map<String, Object> p = (Map<String, Object>) new JsonParser(json).parse();
            if (asLong(p.get("exp")) < Instant.now().getEpochSecond()) return null;
            return p;
        } catch (Exception e) {
            return null;
        }
    }

    // ---------- SQLite3 CLI (Hex literals -> zero SQL injection) ----------
    static String sqlLit(Object v) {
        if (v == null) return "NULL";
        if (v instanceof Boolean b) return b ? "1" : "0";
        if (v instanceof Long || v instanceof Integer) return v.toString();
        if (v instanceof Double d) return Double.isFinite(d) ? Double.toString(d) : "0";
        byte[] bytes = String.valueOf(v).getBytes(StandardCharsets.UTF_8);
        return "CAST(X'" + toHex(bytes) + "' AS TEXT)";
    }
    static String execSQL(String sql, boolean asJson) throws Exception {
        List<String> cmd = new ArrayList<>();
        cmd.add(SQLITE_BIN);
        cmd.add("-cmd");
        cmd.add(".timeout 5000");
        if (asJson) cmd.add("-json");
        cmd.add(DB_PATH);
        ProcessBuilder pb = new ProcessBuilder(cmd);
        Process pr = pb.start();
        try (OutputStream os = pr.getOutputStream()) {
            os.write(sql.getBytes(StandardCharsets.UTF_8));
        }
        String out = new String(pr.getInputStream().readAllBytes(), StandardCharsets.UTF_8).trim();
        String err = new String(pr.getErrorStream().readAllBytes(), StandardCharsets.UTF_8).trim();
        int code = pr.waitFor();
        if (code != 0) throw new RuntimeException(err.isEmpty() ? out : err);
        return out;
    }
    @SuppressWarnings("unchecked")
    static List<Map<String, Object>> queryRows(String sql) throws Exception {
        String raw = execSQL(sql, true);
        if (raw.isEmpty()) return new ArrayList<>();
        Object parsed = new JsonParser(raw).parse();
        List<Map<String, Object>> res = new ArrayList<>();
        if (parsed instanceof List<?> lst) {
            for (Object it : lst) if (it instanceof Map<?, ?> m) res.add((Map<String, Object>) m);
        }
        return res;
    }
    static void initDB() throws Exception {
        String schema = Files.readString(BASE_DIR.resolve("schema.sql"), StandardCharsets.UTF_8);
        String sql = schema + "\n"
            + "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (" + sqlLit("admin") + ", " + sqlLit(hashPassword("Admin@123", null)) + ", " + sqlLit("admin") + ");\n"
            + "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (" + sqlLit("operador") + ", " + sqlLit(hashPassword("User@123", null)) + ", " + sqlLit("user") + ");\n";
        execSQL(sql, false);
    }

    // ---------- Helpers + DSL Rules ----------
    static Double asDouble(Object v) {
        if (v == null) return null;
        if (v instanceof Number n) return n.doubleValue();
        try { return Double.parseDouble(String.valueOf(v).trim()); } catch (Exception e) { return null; }
    }
    static long asLong(Object v) {
        Double d = asDouble(v);
        return d == null ? 0L : d.longValue();
    }
    static double round2(double v) { return Math.round(v * 100.0) / 100.0; }

    static boolean checkOp(Object actual, String op, Object expected) {
        if ("non_empty".equals(op)) return actual != null && !String.valueOf(actual).trim().isEmpty();
        if (actual == null) return false;
        Double af = asDouble(actual);
        Double ef = asDouble(expected);
        if (af != null && ef != null) {
            return switch (op) {
                case ">"  -> af > ef;
                case ">=" -> af >= ef;
                case "<"  -> af < ef;
                case "<=" -> af <= ef;
                case "==" -> af.doubleValue() == ef.doubleValue();
                case "!=" -> af.doubleValue() != ef.doubleValue();
                default -> false;
            };
        }
        String as = String.valueOf(actual);
        String es = String.valueOf(expected);
        if ("==".equals(op)) return as.equals(es);
        if ("!=".equals(op)) return !as.equals(es);
        return false;
    }

    @SuppressWarnings("unchecked")
    static List<Map<String, Object>> getRules() {
        Object r = BLUEPRINT.get("rules");
        if (r instanceof List<?> lst) return (List<Map<String, Object>>) lst;
        return Collections.emptyList();
    }
    static Map<String, Object> stateRule(String ename) {
        for (Map<String, Object> r : getRules()) {
            if ("state_transition".equals(r.get("type")) && ename.equals(r.get("entity"))) return r;
        }
        return null;
    }
    static List<String> applyCreateRules(String ename, Map<String, Object> payload) {
        List<String> errs = new ArrayList<>();
        Map<String, Object> st = stateRule(ename);
        if (st != null) payload.put(String.valueOf(st.get("field")), st.get("initial"));

        for (Map<String, Object> r : getRules()) {
            if ("validate".equals(r.get("type")) && ename.equals(r.get("entity"))) {
                String fld = String.valueOf(r.get("field"));
                if (!checkOp(payload.get(fld), String.valueOf(r.get("op")), r.get("value"))) {
                    Object msg = r.get("message");
                    errs.add(msg != null ? String.valueOf(msg) : ("Regra invalida em " + fld));
                }
            }
        }
        if (!errs.isEmpty()) return errs;

        for (Map<String, Object> r : getRules()) {
            if ("compute_if".equals(r.get("type")) && ename.equals(r.get("entity"))) {
                String target = String.valueOf(r.get("target_field"));
                if (checkOp(payload.get(String.valueOf(r.get("when_field"))), String.valueOf(r.get("op")), r.get("threshold"))) {
                    String formula = String.valueOf(r.get("formula"));
                    if ("percent_of".equals(formula)) {
                        double sf = asDouble(payload.get(String.valueOf(r.get("source_field"))));
                        double fac = asDouble(r.get("factor"));
                        payload.put(target, round2(sf * fac));
                    } else if ("set_value".equals(formula)) {
                        payload.put(target, r.get("then_value"));
                    } else {
                        payload.put(target, r.getOrDefault("else_value", 0.0));
                    }
                } else {
                    payload.put(target, r.getOrDefault("else_value", 0.0));
                }
            }
        }
        for (Map<String, Object> r : getRules()) {
            if ("derive".equals(r.get("type")) && ename.equals(r.get("entity"))) {
                double lv = Optional.ofNullable(asDouble(payload.get(String.valueOf(r.get("left"))))).orElse(0.0);
                double rv = Optional.ofNullable(asDouble(payload.get(String.valueOf(r.get("right"))))).orElse(0.0);
                String expr = String.valueOf(r.get("expr"));
                double res = switch (expr) {
                    case "add" -> lv + rv;
                    case "sub" -> lv - rv;
                    case "mul" -> lv * rv;
                    default -> 0.0;
                };
                payload.put(String.valueOf(r.get("target_field")), round2(res));
            }
        }
        return errs;
    }

    @SuppressWarnings("unchecked")
    static List<String> coerceFields(Map<String, Object> ent, Map<String, Object> body, Map<String, Object> out) {
        String ename = String.valueOf(ent.get("name"));
        Set<String> auto = new HashSet<>();
        for (Map<String, Object> r : getRules()) {
            if (!ename.equals(r.get("entity"))) continue;
            String rt = String.valueOf(r.get("type"));
            if ("compute_if".equals(rt) || "derive".equals(rt)) auto.add(String.valueOf(r.get("target_field")));
            if ("state_transition".equals(rt)) auto.add(String.valueOf(r.get("field")));
        }
        List<String> errs = new ArrayList<>();
        for (Map<String, Object> f : (List<Map<String, Object>>) ent.get("fields")) {
            String fn = String.valueOf(f.get("name"));
            String ft = String.valueOf(f.get("type"));
            Object raw = body.get(fn);
            boolean empty = (raw == null) || (raw instanceof String st && st.trim().isEmpty());
            if (empty) {
                if (auto.contains(fn)) {
                    out.put(fn, ("str".equals(ft)) ? "" : 0.0);
                    continue;
                }
                if (!Boolean.FALSE.equals(f.get("required"))) errs.add("Campo obrigatorio ausente: " + fn);
                continue;
            }
            if ("int".equals(ft)) {
                Double d = asDouble(raw);
                if (d == null) errs.add("Tipo invalido para " + fn); else out.put(fn, d.longValue());
            } else if ("float".equals(ft)) {
                Double d = asDouble(raw);
                if (d == null) errs.add("Tipo invalido para " + fn); else out.put(fn, d);
            } else if ("bool".equals(ft)) {
                out.put(fn, Boolean.TRUE.equals(raw) ? 1 : 0);
            } else {
                out.put(fn, String.valueOf(raw).trim());
            }
        }
        return errs;
    }

    @SuppressWarnings("unchecked")
    static boolean hasRole(Map<String, Object> ent, String key, String role, List<String> defRoles) {
        Object o = ent.get(key);
        if (o instanceof List<?> lst) {
            for (Object it : lst) if (role.equals(String.valueOf(it))) return true;
            return false;
        }
        return defRoles.contains(role);
    }

    static void sendJson(HttpExchange ex, int code, Object data) throws IOException {
        byte[] raw = toJson(data).getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(code, raw.length);
        try (OutputStream os = ex.getResponseBody()) { os.write(raw); }
    }
    static void sendFile(HttpExchange ex, Path p, String ctype) throws IOException {
        if (!Files.exists(p)) { sendJson(ex, 404, Map.of("error", "Arquivo nao encontrado")); return; }
        byte[] raw = Files.readAllBytes(p);
        ex.getResponseHeaders().set("Content-Type", ctype);
        ex.sendResponseHeaders(200, raw.length);
        try (OutputStream os = ex.getResponseBody()) { os.write(raw); }
    }
    static Map<String, Object> authUser(HttpExchange ex) {
        String hdr = ex.getRequestHeaders().getFirst("Authorization");
        if (hdr == null || !hdr.startsWith("Bearer ")) return null;
        return verifyToken(hdr.substring(7).trim());
    }
    @SuppressWarnings("unchecked")
    static Map<String, Object> readJsonBody(HttpExchange ex) throws IOException {
        String raw = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8).trim();
        if (raw.isEmpty()) return new LinkedHashMap<>();
        try {
            Object p = new JsonParser(raw).parse();
            return (p instanceof Map<?, ?> m) ? (Map<String, Object>) m : new LinkedHashMap<>();
        } catch (Exception e) {
            return new LinkedHashMap<>();
        }
    }

    @SuppressWarnings("unchecked")
    static void handle(HttpExchange ex) throws IOException {
        try {
            String path = ex.getRequestURI().getPath();
            String method = ex.getRequestMethod();

            if ("GET".equals(method)) {
                if ("/".equals(path)) { sendFile(ex, FE_DIR.resolve("index.html"), "text/html; charset=utf-8"); return; }
                if ("/style.css".equals(path)) { sendFile(ex, FE_DIR.resolve("style.css"), "text/css; charset=utf-8"); return; }
                if ("/api_client.js".equals(path)) { sendFile(ex, FE_DIR.resolve("api_client.js"), "application/javascript; charset=utf-8"); return; }
                if ("/api/health".equals(path)) { sendJson(ex, 200, Map.of("status", "ok", "app", BLUEPRINT.get("app"), "backend", "java")); return; }
                if ("/api/me".equals(path)) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    sendJson(ex, 200, Map.of("user", u.get("sub"), "role", u.get("role"))); return;
                }
                Matcher mL = RE_LIST.matcher(path);
                if (mL.matches() && ENTITIES.containsKey(mL.group(1))) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    Map<String, Object> ent = ENTITIES.get(mL.group(1));
                    if (!hasRole(ent, "roles_read", String.valueOf(u.get("role")), List.of("admin", "user"))) { sendJson(ex, 403, Map.of("error", "Sem permissao")); return; }
                    sendJson(ex, 200, queryRows("SELECT * FROM " + ent.get("table") + " ORDER BY id DESC;")); return;
                }
                Matcher mO = RE_ONE.matcher(path);
                if (mO.matches() && ENTITIES.containsKey(mO.group(1))) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    Map<String, Object> ent = ENTITIES.get(mO.group(1));
                    if (!hasRole(ent, "roles_read", String.valueOf(u.get("role")), List.of("admin", "user"))) { sendJson(ex, 403, Map.of("error", "Sem permissao")); return; }
                    List<Map<String, Object>> rows = queryRows("SELECT * FROM " + ent.get("table") + " WHERE id = " + mO.group(2) + ";");
                    if (rows.isEmpty()) sendJson(ex, 404, Map.of("error", "Nao encontrado")); else sendJson(ex, 200, rows.get(0));
                    return;
                }
            }

            if ("POST".equals(method)) {
                Map<String, Object> body = readJsonBody(ex);
                if ("/api/login".equals(path)) {
                    String uname = String.valueOf(body.getOrDefault("username", "")).trim();
                    String pwd = String.valueOf(body.getOrDefault("password", ""));
                    List<Map<String, Object>> rows = queryRows("SELECT id, username, password_hash, role FROM users WHERE username = " + sqlLit(uname) + ";");
                    if (rows.isEmpty() || !verifyPassword(pwd, String.valueOf(rows.get(0).get("password_hash")))) {
                        sendJson(ex, 401, Map.of("error", "Credenciais invalidas")); return;
                    }
                    String role = String.valueOf(rows.get(0).get("role"));
                    sendJson(ex, 200, Map.of("token", createToken(uname, role), "user", uname, "role", role)); return;
                }
                Matcher mC = RE_LIST.matcher(path);
                if (mC.matches() && ENTITIES.containsKey(mC.group(1))) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    Map<String, Object> ent = ENTITIES.get(mC.group(1));
                    if (!hasRole(ent, "roles_write", String.valueOf(u.get("role")), List.of("admin", "user"))) { sendJson(ex, 403, Map.of("error", "Sem permissao")); return; }
                    Map<String, Object> coerced = new LinkedHashMap<>();
                    List<String> cErrs = coerceFields(ent, body, coerced);
                    if (!cErrs.isEmpty()) { sendJson(ex, 400, Map.of("errors", cErrs)); return; }
                    List<String> rErrs = applyCreateRules(String.valueOf(ent.get("name")), coerced);
                    if (!rErrs.isEmpty()) { sendJson(ex, 400, Map.of("errors", rErrs)); return; }
                    List<String> cols = new ArrayList<>();
                    List<String> vals = new ArrayList<>();
                    for (Map<String, Object> f : (List<Map<String, Object>>) ent.get("fields")) {
                        String fn = String.valueOf(f.get("name"));
                        cols.add(fn);
                        vals.add(sqlLit(coerced.get(fn)));
                    }
                    cols.add("owner");
                    vals.add(sqlLit(u.get("sub")));
                    String sql = "INSERT INTO " + ent.get("table") + " (" + String.join(", ", cols) + ") VALUES (" + String.join(", ", vals) + "); "
                        + "SELECT * FROM " + ent.get("table") + " WHERE id = last_insert_rowid();";
                    List<Map<String, Object>> rows = queryRows(sql);
                    sendJson(ex, 201, rows.get(0)); return;
                }
                Matcher mT = RE_TR.matcher(path);
                if (mT.matches() && ENTITIES.containsKey(mT.group(1))) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    Map<String, Object> ent = ENTITIES.get(mT.group(1));
                    if (!hasRole(ent, "roles_write", String.valueOf(u.get("role")), List.of("admin", "user"))) { sendJson(ex, 403, Map.of("error", "Sem permissao")); return; }
                    Map<String, Object> info = stateRule(String.valueOf(ent.get("name")));
                    if (info == null) { sendJson(ex, 400, Map.of("error", "Entidade sem maquina de estados")); return; }
                    String rid = mT.group(2);
                    List<Map<String, Object>> rows = queryRows("SELECT * FROM " + ent.get("table") + " WHERE id = " + rid + ";");
                    if (rows.isEmpty()) { sendJson(ex, 404, Map.of("error", "Registro nao encontrado")); return; }
                    String sf = String.valueOf(info.get("field"));
                    String cur = String.valueOf(rows.get(0).get(sf));
                    String nxt = String.valueOf(body.getOrDefault("next", "")).trim();
                    Map<String, Object> trans = (Map<String, Object>) info.get("transitions");
                    List<Object> allowed = (List<Object>) trans.getOrDefault(cur, Collections.emptyList());
                    boolean ok = false;
                    for (Object a : allowed) if (nxt.equals(String.valueOf(a))) ok = true;
                    if (!ok) { sendJson(ex, 400, Map.of("error", "Transicao invalida: " + cur + " -> " + nxt)); return; }
                    List<Map<String, Object>> upd = queryRows("UPDATE " + ent.get("table") + " SET " + sf + " = " + sqlLit(nxt) + " WHERE id = " + rid + "; SELECT * FROM " + ent.get("table") + " WHERE id = " + rid + ";");
                    sendJson(ex, 200, upd.get(0)); return;
                }
            }

            if ("DELETE".equals(method)) {
                Matcher mD = RE_ONE.matcher(path);
                if (mD.matches() && ENTITIES.containsKey(mD.group(1))) {
                    Map<String, Object> u = authUser(ex);
                    if (u == null) { sendJson(ex, 401, Map.of("error", "Nao autenticado")); return; }
                    Map<String, Object> ent = ENTITIES.get(mD.group(1));
                    if (!hasRole(ent, "roles_delete", String.valueOf(u.get("role")), List.of("admin"))) { sendJson(ex, 403, Map.of("error", "Somente admin pode excluir")); return; }
                    List<Map<String, Object>> rows = queryRows("DELETE FROM " + ent.get("table") + " WHERE id = " + mD.group(2) + "; SELECT changes() AS deleted_count;");
                    if (!rows.isEmpty() && asLong(rows.get(0).get("deleted_count")) > 0) sendJson(ex, 200, Map.of("deleted", true));
                    else sendJson(ex, 404, Map.of("error", "Nao encontrado"));
                    return;
                }
            }

            sendJson(ex, 404, Map.of("error", "Rota inexistente"));
        } catch (Exception e) {
            sendJson(ex, 500, Map.of("error", String.valueOf(e.getMessage())));
        }
    }

    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        String host = "127.0.0.1";
        int port = 8080;
        String dbArg = "";
        for (int i = 0; i < args.length; i++) {
            if ("--host".equals(args[i]) && i + 1 < args.length) host = args[++i];
            else if ("--port".equals(args[i]) && i + 1 < args.length) port = Integer.parseInt(args[++i]);
            else if ("--db".equals(args[i]) && i + 1 < args.length) dbArg = args[++i];
        }

        BASE_DIR = Path.of(Server.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toAbsolutePath();
        if (!Files.exists(BASE_DIR.resolve("blueprint.json"))) BASE_DIR = Path.of("").toAbsolutePath();
        FE_DIR = BASE_DIR.resolve("frontend");
        DB_PATH = dbArg.isEmpty() ? BASE_DIR.resolve("app.db").toString() : dbArg;
        SQLITE_BIN = Optional.ofNullable(System.getenv("MEA_SQLITE3")).filter(s -> !s.isEmpty()).orElse("sqlite3");
        String secEnv = System.getenv("MEA_APP_SECRET");
        if (secEnv != null && !secEnv.isEmpty()) SECRET = secEnv;
        else { byte[] b = new byte[32]; RNG.nextBytes(b); SECRET = toHex(b); }

        String bpTxt = Files.readString(BASE_DIR.resolve("blueprint.json"), StandardCharsets.UTF_8);
        BLUEPRINT = (Map<String, Object>) new JsonParser(bpTxt).parse();
        for (Map<String, Object> e : (List<Map<String, Object>>) BLUEPRINT.get("entities")) {
            ENTITIES.put(String.valueOf(e.get("table")), e);
        }

        initDB();

        HttpServer srv = HttpServer.create(new InetSocketAddress(host, port), 0);
        srv.createContext("/", Server::handle);
        srv.setExecutor(Executors.newCachedThreadPool());
        srv.start();
        System.out.println("READY " + srv.getAddress().getPort());
        System.out.flush();
    }
}
