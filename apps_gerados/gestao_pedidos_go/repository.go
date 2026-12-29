package main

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
