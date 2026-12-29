package main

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
