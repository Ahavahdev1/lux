# -*- coding: utf-8 -*-
"""
Backend Go 100% stdlib / Zero-CGO / Zero-LLM para o MEA App Builder v10.
Consome EXATAMENTE o mesmo BlueprintIR (blueprint.json + schema.sql + frontend TS) do backend Python.
"""


def gen_go_mod() -> str:
    return "module mea_app\n\ngo 1.20\n"


def gen_auth_go() -> str:
    return r'''package main

import (
    "crypto/hmac"
    "crypto/rand"
    "crypto/sha256"
    "encoding/base64"
    "encoding/binary"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "strings"
    "time"
)

const pbkdf2Iter = 120000

func pbkdf2SHA256(password, salt []byte, iter int) []byte {
    var blk [4]byte
    binary.BigEndian.PutUint32(blk[:], 1)

    mac := hmac.New(sha256.New, password)
    mac.Write(salt)
    mac.Write(blk[:])
    u := mac.Sum(nil)

    t := make([]byte, len(u))
    copy(t, u)

    for i := 2; i <= iter; i++ {
        mac.Reset()
        mac.Write(u)
        u = mac.Sum(nil)
        for j := range t {
            t[j] ^= u[j]
        }
    }
    return t
}

func randomHex(nBytes int) string {
    b := make([]byte, nBytes)
    _, _ = rand.Read(b)
    return hex.EncodeToString(b)
}

func HashPassword(password string) string {
    salt := make([]byte, 16)
    _, _ = rand.Read(salt)
    dk := pbkdf2SHA256([]byte(password), salt, pbkdf2Iter)
    return fmt.Sprintf("%s$%s", hex.EncodeToString(salt), hex.EncodeToString(dk))
}

func VerifyPassword(password, stored string) bool {
    parts := strings.SplitN(stored, "$", 2)
    if len(parts) != 2 {
        return false
    }
    salt, err := hex.DecodeString(parts[0])
    if err != nil {
        return false
    }
    expected, err := hex.DecodeString(parts[1])
    if err != nil {
        return false
    }
    cand := pbkdf2SHA256([]byte(password), salt, pbkdf2Iter)
    return hmac.Equal(cand, expected)
}

type TokenPayload struct {
    Sub  string `json:"sub"`
    Role string `json:"role"`
    Exp  int64  `json:"exp"`
}

func CreateToken(username, role, secret string, ttlSec int64) string {
    p := TokenPayload{
        Sub:  username,
        Role: role,
        Exp:  time.Now().Unix() + ttlSec,
    }
    rawJSON, _ := json.Marshal(p)
    raw := base64.RawURLEncoding.EncodeToString(rawJSON)

    mac := hmac.New(sha256.New, []byte(secret))
    mac.Write([]byte(raw))
    sig := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
    return raw + "." + sig
}

func VerifyToken(token, secret string) (*TokenPayload, bool) {
    parts := strings.SplitN(token, ".", 2)
    if len(parts) != 2 {
        return nil, false
    }
    raw, sigB64 := parts[0], parts[1]
    mac := hmac.New(sha256.New, []byte(secret))
    mac.Write([]byte(raw))
    expected := base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
    if !hmac.Equal([]byte(sigB64), []byte(expected)) {
        return nil, false
    }
    dec, err := base64.RawURLEncoding.DecodeString(raw)
    if err != nil {
        return nil, false
    }
    var p TokenPayload
    if err := json.Unmarshal(dec, &p); err != nil {
        return nil, false
    }
    if p.Exp < time.Now().Unix() {
        return nil, false
    }
    return &p, true
}
'''


def gen_rules_go() -> str:
    return r'''package main

import (
    "fmt"
    "math"
    "strconv"
    "strings"
)

func asFloat(v any) (float64, bool) {
    switch x := v.(type) {
    case float64:
        return x, true
    case int:
        return float64(x), true
    case int64:
        return float64(x), true
    case string:
        f, err := strconv.ParseFloat(strings.TrimSpace(x), 64)
        return f, err == nil
    default:
        return 0, false
    }
}

func checkOp(actual any, op string, expected any) bool {
    if op == "non_empty" {
        if actual == nil {
            return false
        }
        return strings.TrimSpace(fmt.Sprint(actual)) != ""
    }
    if actual == nil {
        return false
    }
    af, aOk := asFloat(actual)
    ef, eOk := asFloat(expected)
    if aOk && eOk {
        switch op {
        case ">":
            return af > ef
        case ">=":
            return af >= ef
        case "<":
            return af < ef
        case "<=":
            return af <= ef
        case "==":
            return af == ef
        case "!=":
            return af != ef
        }
    }
    as := fmt.Sprint(actual)
    es := fmt.Sprint(expected)
    switch op {
    case "==":
        return as == es
    case "!=":
        return as != es
    }
    return false
}

func round2(v float64) float64 {
    return math.Round(v*100) / 100
}

func initialState(bp *Blueprint, entity string) (string, string, bool) {
    for _, r := range bp.Rules {
        if r.Type == "state_transition" && r.Entity == entity {
            return r.Field, r.Initial, true
        }
    }
    return "", "", false
}

func stateFieldRule(bp *Blueprint, entity string) *RuleSpec {
    for i := range bp.Rules {
        r := &bp.Rules[i]
        if r.Type == "state_transition" && r.Entity == entity {
            return r
        }
    }
    return nil
}

func applyCreateRules(bp *Blueprint, entity string, data map[string]any) (bool, map[string]any, []string) {
    payload := make(map[string]any, len(data))
    for k, v := range data {
        payload[k] = v
    }
    var errs []string

    // 1) Estado inicial (state_transition)
    if sf, initVal, ok := initialState(bp, entity); ok {
        payload[sf] = initVal
    }

    // 2) Validacoes (validate)
    for _, r := range bp.Rules {
        if r.Type == "validate" && r.Entity == entity {
            if !checkOp(payload[r.Field], r.Op, r.Value) {
                msg := r.Message
                if msg == "" {
                    msg = fmt.Sprintf("Regra invalida em %s", r.Field)
                }
                errs = append(errs, msg)
            }
        }
    }
    if len(errs) > 0 {
        return false, payload, errs
    }

    // 3) Calculos condicionais (compute_if)
    for _, r := range bp.Rules {
        if r.Type == "compute_if" && r.Entity == entity {
            cond := checkOp(payload[r.WhenField], r.Op, r.Threshold)
            if cond {
                switch r.Formula {
                case "percent_of":
                    sf, _ := asFloat(payload[r.SourceField])
                    payload[r.TargetField] = round2(sf * r.Factor)
                case "set_value":
                    payload[r.TargetField] = r.ThenValue
                default:
                    payload[r.TargetField] = r.ElseValue
                }
            } else {
                payload[r.TargetField] = r.ElseValue
            }
        }
    }

    // 4) Campos derivados (derive)
    for _, r := range bp.Rules {
        if r.Type == "derive" && r.Entity == entity {
            lv, _ := asFloat(payload[r.Left])
            rv, _ := asFloat(payload[r.Right])
            var res float64
            switch r.Expr {
            case "add":
                res = lv + rv
            case "sub":
                res = lv - rv
            case "mul":
                res = lv * rv
            }
            payload[r.TargetField] = round2(res)
        }
    }

    return true, payload, nil
}

func validateTransition(bp *Blueprint, entity, current, nxt string) (bool, string) {
    info := stateFieldRule(bp, entity)
    if info == nil {
        return false, "Entidade nao possui maquina de estados."
    }
    allowed := info.Transitions[current]
    for _, a := range allowed {
        if a == nxt {
            return true, ""
        }
    }
    return false, fmt.Sprintf("Transicao invalida: %q -> %q (permitidas: %v)", current, nxt, allowed)
}
'''


def gen_repository_go() -> str:
    return r'''package main

import (
    "bytes"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "os"
    "os/exec"
    "strconv"
    "strings"
)

type Repository struct {
    dbPath     string
    sqliteBin  string
    blueprint  *Blueprint
    entByTable map[string]*EntitySpec
}

func sqlLit(v any) string {
    switch x := v.(type) {
    case nil:
        return "NULL"
    case int:
        return strconv.Itoa(x)
    case int64:
        return strconv.FormatInt(x, 10)
    case float64:
        return strconv.FormatFloat(x, 'f', -1, 64)
    case bool:
        if x {
            return "1"
        }
        return "0"
    default:
        // Hex literal evita 100% qualquer risco de SQL injection sem precisar de CGO
        return "CAST(X'" + hex.EncodeToString([]byte(fmt.Sprint(x))) + "' AS TEXT)"
    }
}

func NewRepository(dbPath, schemaPath string, bp *Blueprint) (*Repository, error) {
    bin := os.Getenv("MEA_SQLITE3")
    if bin == "" {
        p, err := exec.LookPath("sqlite3")
        if err != nil {
            return nil, fmt.Errorf("sqlite3 nao encontrado no PATH: %w", err)
        }
        bin = p
    }
    r := &Repository{
        dbPath:     dbPath,
        sqliteBin:  bin,
        blueprint:  bp,
        entByTable: make(map[string]*EntitySpec),
    }
    for i := range bp.Entities {
        e := &bp.Entities[i]
        r.entByTable[e.Table] = e
    }
    schemaBytes, err := os.ReadFile(schemaPath)
    if err != nil {
        return nil, err
    }
    initSQL := string(schemaBytes) + "\n" +
        fmt.Sprintf("INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (%s, %s, %s);\n",
            sqlLit("admin"), sqlLit(HashPassword("Admin@123")), sqlLit("admin")) +
        fmt.Sprintf("INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (%s, %s, %s);\n",
            sqlLit("operador"), sqlLit(HashPassword("User@123")), sqlLit("user"))
    if _, err := r.execSQL(initSQL, false); err != nil {
        return nil, fmt.Errorf("falha ao inicializar SQLite: %w", err)
    }
    return r, nil
}

func (r *Repository) execSQL(sql string, asJSON bool) (string, error) {
    args := []string{"-cmd", ".timeout 5000", "-cmd", "PRAGMA foreign_keys = ON;"}
    if asJSON {
        args = append(args, "-json")
    }
    args = append(args, r.dbPath)
    cmd := exec.Command(r.sqliteBin, args...)
    cmd.Stdin = strings.NewReader(sql)
    var out, errBuf bytes.Buffer
    cmd.Stdout = &out
    cmd.Stderr = &errBuf
    if err := cmd.Run(); err != nil {
        return "", fmt.Errorf("%w: %s", err, strings.TrimSpace(errBuf.String()))
    }
    return strings.TrimSpace(out.String()), nil
}

func (r *Repository) queryRows(sql string) ([]map[string]any, error) {
    raw, err := r.execSQL(sql, true)
    if err != nil {
        return nil, err
    }
    if raw == "" {
        return []map[string]any{}, nil
    }
    var rows []map[string]any
    if err := json.Unmarshal([]byte(raw), &rows); err != nil {
        return nil, fmt.Errorf("erro parse JSON sqlite3 (%q): %w", raw, err)
    }
    if rows == nil {
        return []map[string]any{}, nil
    }
    return rows, nil
}

func (r *Repository) GetUser(username string) (map[string]any, error) {
    rows, err := r.queryRows(fmt.Sprintf("SELECT id, username, password_hash, role FROM users WHERE username = %s;", sqlLit(username)))
    if err != nil || len(rows) == 0 {
        return nil, err
    }
    return rows[0], nil
}

func (r *Repository) ListRows(table string) ([]map[string]any, error) {
    if _, ok := r.entByTable[table]; !ok {
        return nil, fmt.Errorf("tabela invalida")
    }
    return r.queryRows(fmt.Sprintf("SELECT * FROM %s ORDER BY id DESC;", table))
}

func (r *Repository) GetRow(table string, id int) (map[string]any, error) {
    if _, ok := r.entByTable[table]; !ok {
        return nil, fmt.Errorf("tabela invalida")
    }
    rows, err := r.queryRows(fmt.Sprintf("SELECT * FROM %s WHERE id = %d;", table, id))
    if err != nil || len(rows) == 0 {
        return nil, err
    }
    return rows[0], nil
}

func (r *Repository) InsertRow(table string, data map[string]any, owner string) (map[string]any, error) {
    ent, ok := r.entByTable[table]
    if !ok {
        return nil, fmt.Errorf("tabela invalida")
    }
    cols := make([]string, 0, len(ent.Fields)+1)
    vals := make([]string, 0, len(ent.Fields)+1)
    for _, f := range ent.Fields {
        cols = append(cols, f.Name)
        vals = append(vals, sqlLit(data[f.Name]))
    }
    cols = append(cols, "owner")
    vals = append(vals, sqlLit(owner))
    sql := fmt.Sprintf("INSERT INTO %s (%s) VALUES (%s); SELECT * FROM %s WHERE id = last_insert_rowid();",
        table, strings.Join(cols, ", "), strings.Join(vals, ", "), table)
    rows, err := r.queryRows(sql)
    if err != nil || len(rows) == 0 {
        return nil, err
    }
    return rows[0], nil
}

func (r *Repository) UpdateField(table string, id int, field string, value any) (map[string]any, error) {
    ent, ok := r.entByTable[table]
    if !ok {
        return nil, fmt.Errorf("tabela invalida")
    }
    valid := false
    for _, f := range ent.Fields {
        if f.Name == field {
            valid = true
            break
        }
    }
    if !valid {
        return nil, fmt.Errorf("campo invalido")
    }
    sql := fmt.Sprintf("UPDATE %s SET %s = %s WHERE id = %d; SELECT * FROM %s WHERE id = %d;",
        table, field, sqlLit(value), id, table, id)
    rows, err := r.queryRows(sql)
    if err != nil || len(rows) == 0 {
        return nil, err
    }
    return rows[0], nil
}

func (r *Repository) DeleteRow(table string, id int) (bool, error) {
    if _, ok := r.entByTable[table]; !ok {
        return false, fmt.Errorf("tabela invalida")
    }
    sql := fmt.Sprintf("DELETE FROM %s WHERE id = %d; SELECT changes() AS deleted_count;", table, id)
    rows, err := r.queryRows(sql)
    if err != nil || len(rows) == 0 {
        return false, err
    }
    cnt, _ := asFloat(rows[0]["deleted_count"])
    return cnt > 0, nil
}
'''


def gen_main_go() -> str:
    return r'''package main

import (
    "encoding/json"
    "flag"
    "fmt"
    "io"
    "net"
    "net/http"
    "os"
    "path/filepath"
    "regexp"
    "strconv"
    "strings"
)

type FieldSpec struct {
    Name     string `json:"name"`
    Type     string `json:"type"`
    Required bool   `json:"required"`
}

type EntitySpec struct {
    Name        string      `json:"name"`
    Table       string      `json:"table"`
    Fields      []FieldSpec `json:"fields"`
    RolesRead   []string    `json:"roles_read"`
    RolesWrite  []string    `json:"roles_write"`
    RolesDelete []string    `json:"roles_delete"`
}

type RuleSpec struct {
    Type        string              `json:"type"`
    Entity      string              `json:"entity"`
    Field       string              `json:"field"`
    Op          string              `json:"op"`
    Value       any                 `json:"value"`
    Message     string              `json:"message"`
    WhenField   string              `json:"when_field"`
    Threshold   any                 `json:"threshold"`
    TargetField string              `json:"target_field"`
    Formula     string              `json:"formula"`
    SourceField string              `json:"source_field"`
    Factor      float64             `json:"factor"`
    ThenValue   any                 `json:"then_value"`
    ElseValue   any                 `json:"else_value"`
    Expr        string              `json:"expr"`
    Left        string              `json:"left"`
    Right       string              `json:"right"`
    Initial     string              `json:"initial"`
    Transitions map[string][]string `json:"transitions"`
}

type Blueprint struct {
    App      string       `json:"app"`
    Entities []EntitySpec `json:"entities"`
    Rules    []RuleSpec   `json:"rules"`
}

var (
    reList = regexp.MustCompile(`^/api/([a-z][a-z0-9_]*)$`)
    reOne  = regexp.MustCompile(`^/api/([a-z][a-z0-9_]*)/([0-9]+)$`)
    reTr   = regexp.MustCompile(`^/api/([a-z][a-z0-9_]*)/([0-9]+)/transition$`)
)

func writeJSON(w http.ResponseWriter, code int, data any) {
    raw, _ := json.Marshal(data)
    w.Header().Set("Content-Type", "application/json; charset=utf-8")
    w.Header().Set("Content-Length", strconv.Itoa(len(raw)))
    w.WriteHeader(code)
    _, _ = w.Write(raw)
}

func readJSON(r *http.Request) map[string]any {
    out := make(map[string]any)
    b, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
    if err != nil || len(b) == 0 {
        return out
    }
    _ = json.Unmarshal(b, &out)
    return out
}

func hasRole(roles []string, role string) bool {
    for _, r := range roles {
        if r == role {
            return true
        }
    }
    return false
}

func coerceFields(bp *Blueprint, ent *EntitySpec, body map[string]any) (map[string]any, []string) {
    autoFields := make(map[string]bool)
    for _, r := range bp.Rules {
        if r.Entity != ent.Name {
            continue
        }
        if r.Type == "compute_if" || r.Type == "derive" {
            autoFields[r.TargetField] = true
        }
        if r.Type == "state_transition" {
            autoFields[r.Field] = true
        }
    }
    out := make(map[string]any)
    var errs []string
    for _, f := range ent.Fields {
        raw, exists := body[f.Name]
        empty := !exists || raw == nil || (fmt.Sprintf("%T", raw) == "string" && strings.TrimSpace(fmt.Sprint(raw)) == "")
        if empty {
            if autoFields[f.Name] {
                switch f.Type {
                case "float":
                    out[f.Name] = 0.0
                case "int":
                    out[f.Name] = 0
                case "bool":
                    out[f.Name] = 0
                default:
                    out[f.Name] = ""
                }
                continue
            }
            if f.Required {
                errs = append(errs, "Campo obrigatorio ausente: "+f.Name)
            }
            continue
        }
        switch f.Type {
        case "int":
            fv, ok := asFloat(raw)
            if !ok {
                errs = append(errs, "Tipo invalido para "+f.Name+" (esperado int)")
            } else {
                out[f.Name] = int(fv)
            }
        case "float":
            fv, ok := asFloat(raw)
            if !ok {
                errs = append(errs, "Tipo invalido para "+f.Name+" (esperado float)")
            } else {
                out[f.Name] = fv
            }
        case "bool":
            b, ok := raw.(bool)
            if ok && b {
                out[f.Name] = 1
            } else {
                out[f.Name] = 0
            }
        default:
            out[f.Name] = strings.TrimSpace(fmt.Sprint(raw))
        }
    }
    return out, errs
}

func main() {
    host := flag.String("host", "127.0.0.1", "bind host")
    port := flag.Int("port", 8080, "bind port")
    dbArg := flag.String("db", "", "sqlite db path")
    flag.Parse()

    exePath, _ := os.Executable()
    baseDir := filepath.Dir(exePath)
    bpPath := filepath.Join(baseDir, "blueprint.json")
    if _, err := os.Stat(bpPath); err != nil {
        baseDir, _ = os.Getwd()
        bpPath = filepath.Join(baseDir, "blueprint.json")
    }

    bpRaw, err := os.ReadFile(bpPath)
    if err != nil {
        fmt.Fprintln(os.Stderr, "erro lendo blueprint.json:", err)
        os.Exit(1)
    }
    var bp Blueprint
    if err := json.Unmarshal(bpRaw, &bp); err != nil {
        fmt.Fprintln(os.Stderr, "erro parse blueprint.json:", err)
        os.Exit(1)
    }

    dbPath := *dbArg
    if dbPath == "" {
        dbPath = filepath.Join(baseDir, "app.db")
    }
    repo, err := NewRepository(dbPath, filepath.Join(baseDir, "schema.sql"), &bp)
    if err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }

    secret := os.Getenv("MEA_APP_SECRET")
    if secret == "" {
        secret = randomHex(32)
    }
    feDir := filepath.Join(baseDir, "frontend")

    authUser := func(r *http.Request) (*TokenPayload, bool) {
        hdr := r.Header.Get("Authorization")
        if !strings.HasPrefix(hdr, "Bearer ") {
            return nil, false
        }
        return VerifyToken(strings.TrimSpace(strings.TrimPrefix(hdr, "Bearer ")), secret)
    }

    sendFile := func(w http.ResponseWriter, p, ctype string) {
        b, err := os.ReadFile(p)
        if err != nil {
            writeJSON(w, http.StatusNotFound, map[string]any{"error": "Arquivo nao encontrado"})
            return
        }
        w.Header().Set("Content-Type", ctype)
        w.Header().Set("Content-Length", strconv.Itoa(len(b)))
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write(b)
    }
    isConstraintErr := func(err error) bool {
        if err == nil {
            return false
        }
        up := strings.ToUpper(err.Error())
        return strings.Contains(up, "FOREIGN KEY") || strings.Contains(up, "CONSTRAINT FAILED")
    }

    handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        path := r.URL.Path
        switch r.Method {
        case http.MethodGet:
            if path == "/" {
                sendFile(w, filepath.Join(feDir, "index.html"), "text/html; charset=utf-8")
                return
            }
            if path == "/style.css" {
                sendFile(w, filepath.Join(feDir, "style.css"), "text/css; charset=utf-8")
                return
            }
            if path == "/api_client.js" {
                sendFile(w, filepath.Join(feDir, "api_client.js"), "application/javascript; charset=utf-8")
                return
            }
            if path == "/api/health" {
                writeJSON(w, http.StatusOK, map[string]any{"status": "ok", "app": bp.App, "backend": "go"})
                return
            }
            if path == "/api/me" {
                u, ok := authUser(r)
                if !ok {
                    writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                    return
                }
                writeJSON(w, http.StatusOK, map[string]any{"user": u.Sub, "role": u.Role})
                return
            }
            if m := reList.FindStringSubmatch(path); m != nil {
                if ent, ok := repo.entByTable[m[1]]; ok {
                    u, okA := authUser(r)
                    if !okA {
                        writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                        return
                    }
                    if len(ent.RolesRead) > 0 && !hasRole(ent.RolesRead, u.Role) {
                        writeJSON(w, http.StatusForbidden, map[string]any{"error": "Sem permissao"})
                        return
                    }
                    rows, err := repo.ListRows(ent.Table)
                    if err != nil {
                        writeJSON(w, http.StatusInternalServerError, map[string]any{"error": err.Error()})
                        return
                    }
                    writeJSON(w, http.StatusOK, rows)
                    return
                }
            }
            if m := reOne.FindStringSubmatch(path); m != nil {
                if ent, ok := repo.entByTable[m[1]]; ok {
                    u, okA := authUser(r)
                    if !okA {
                        writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                        return
                    }
                    if len(ent.RolesRead) > 0 && !hasRole(ent.RolesRead, u.Role) {
                        writeJSON(w, http.StatusForbidden, map[string]any{"error": "Sem permissao"})
                        return
                    }
                    id, _ := strconv.Atoi(m[2])
                    row, err := repo.GetRow(ent.Table, id)
                    if err != nil {
                        writeJSON(w, http.StatusInternalServerError, map[string]any{"error": err.Error()})
                        return
                    }
                    if row == nil {
                        writeJSON(w, http.StatusNotFound, map[string]any{"error": "Nao encontrado"})
                        return
                    }
                    writeJSON(w, http.StatusOK, row)
                    return
                }
            }

        case http.MethodPost:
            body := readJSON(r)
            if path == "/api/login" {
                uname := strings.TrimSpace(fmt.Sprint(body["username"]))
                pwd := fmt.Sprint(body["password"])
                uRow, err := repo.GetUser(uname)
                if err != nil || uRow == nil || !VerifyPassword(pwd, fmt.Sprint(uRow["password_hash"])) {
                    writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Credenciais invalidas"})
                    return
                }
                role := fmt.Sprint(uRow["role"])
                tok := CreateToken(uname, role, secret, 3600)
                writeJSON(w, http.StatusOK, map[string]any{"token": tok, "user": uname, "role": role})
                return
            }
            if m := reList.FindStringSubmatch(path); m != nil {
                if ent, ok := repo.entByTable[m[1]]; ok {
                    u, okA := authUser(r)
                    if !okA {
                        writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                        return
                    }
                    if len(ent.RolesWrite) > 0 && !hasRole(ent.RolesWrite, u.Role) {
                        writeJSON(w, http.StatusForbidden, map[string]any{"error": "Sem permissao"})
                        return
                    }
                    coerced, cErrs := coerceFields(&bp, ent, body)
                    if len(cErrs) > 0 {
                        writeJSON(w, http.StatusBadRequest, map[string]any{"errors": cErrs})
                        return
                    }
                    okR, processed, rErrs := applyCreateRules(&bp, ent.Name, coerced)
                    if !okR {
                        writeJSON(w, http.StatusBadRequest, map[string]any{"errors": rErrs})
                        return
                    }
                    created, err := repo.InsertRow(ent.Table, processed, u.Sub)
                    if err != nil {
                        if isConstraintErr(err) {
                            writeJSON(w, http.StatusConflict, map[string]any{"error": "Violacao de chave estrangeira / integridade: " + err.Error()})
                            return
                        }
                        writeJSON(w, http.StatusInternalServerError, map[string]any{"error": err.Error()})
                        return
                    }
                    writeJSON(w, http.StatusCreated, created)
                    return
                }
            }
            if m := reTr.FindStringSubmatch(path); m != nil {
                if ent, ok := repo.entByTable[m[1]]; ok {
                    u, okA := authUser(r)
                    if !okA {
                        writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                        return
                    }
                    if len(ent.RolesWrite) > 0 && !hasRole(ent.RolesWrite, u.Role) {
                        writeJSON(w, http.StatusForbidden, map[string]any{"error": "Sem permissao"})
                        return
                    }
                    info := stateFieldRule(&bp, ent.Name)
                    if info == nil {
                        writeJSON(w, http.StatusBadRequest, map[string]any{"error": "Entidade sem maquina de estados"})
                        return
                    }
                    id, _ := strconv.Atoi(m[2])
                    row, err := repo.GetRow(ent.Table, id)
                    if err != nil || row == nil {
                        writeJSON(w, http.StatusNotFound, map[string]any{"error": "Registro nao encontrado"})
                        return
                    }
                    nxt := strings.TrimSpace(fmt.Sprint(body["next"]))
                    okT, msg := validateTransition(&bp, ent.Name, fmt.Sprint(row[info.Field]), nxt)
                    if !okT {
                        writeJSON(w, http.StatusBadRequest, map[string]any{"error": msg})
                        return
                    }
                    updated, err := repo.UpdateField(ent.Table, id, info.Field, nxt)
                    if err != nil {
                        if isConstraintErr(err) {
                            writeJSON(w, http.StatusConflict, map[string]any{"error": "Violacao de integridade: " + err.Error()})
                            return
                        }
                        writeJSON(w, http.StatusInternalServerError, map[string]any{"error": err.Error()})
                        return
                    }
                    writeJSON(w, http.StatusOK, updated)
                    return
                }
            }

        case http.MethodDelete:
            if m := reOne.FindStringSubmatch(path); m != nil {
                if ent, ok := repo.entByTable[m[1]]; ok {
                    u, okA := authUser(r)
                    if !okA {
                        writeJSON(w, http.StatusUnauthorized, map[string]any{"error": "Nao autenticado"})
                        return
                    }
                    delRoles := ent.RolesDelete
                    if len(delRoles) == 0 {
                        delRoles = []string{"admin"}
                    }
                    if !hasRole(delRoles, u.Role) {
                        writeJSON(w, http.StatusForbidden, map[string]any{"error": "Somente admin pode excluir"})
                        return
                    }
                    id, _ := strconv.Atoi(m[2])
                    deleted, err := repo.DeleteRow(ent.Table, id)
                    if err != nil {
                        if isConstraintErr(err) {
                            writeJSON(w, http.StatusConflict, map[string]any{"error": "Registro possui vinculos ativos: " + err.Error()})
                            return
                        }
                        writeJSON(w, http.StatusInternalServerError, map[string]any{"error": err.Error()})
                        return
                    }
                    if !deleted {
                        writeJSON(w, http.StatusNotFound, map[string]any{"error": "Nao encontrado"})
                        return
                    }
                    writeJSON(w, http.StatusOK, map[string]any{"deleted": true})
                    return
                }
            }
        }
        writeJSON(w, http.StatusNotFound, map[string]any{"error": "Rota inexistente"})
    })

    ln, err := net.Listen("tcp", fmt.Sprintf("%s:%d", *host, *port))
    if err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
    portReal := ln.Addr().(*net.TCPAddr).Port
    fmt.Printf("READY %d\n", portReal)
    _ = os.Stdout.Sync()
    if err := http.Serve(ln, handler); err != nil {
        fmt.Fprintln(os.Stderr, err)
    }
}
'''
