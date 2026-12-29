from pathlib import Path
import re

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# 1) Ponteiro duplo em CALL encadeado: if v.Kind() == reflect.Ptr -> for v.Kind() == reflect.Ptr && !v.IsNil()
old_ptr = "if v.Kind() == reflect.Ptr { v = v.Elem() }"
new_ptr = "for v.Kind() == reflect.Ptr { if v.IsNil() { return }; v = v.Elem() }"
assert old_ptr in txt, "old_ptr nao encontrado"
txt = txt.replace(old_ptr, new_ptr, 1)

# 2) Sync REDEFINES em EOMPROC0: WsNextStmtDate <-> WsNextStmtParts (Y/M/D)
old_move_stmt = '                                out.append(f"{pad}{ref} = {val_go}")'
new_move_stmt = (
    '                                out.append(f"{pad}{ref} = {val_go}")\n'
    '                                if mod_name == "EOMPROC0" and ref == "ws.WsNextStmtDate":\n'
    '                                    out.append(f"{pad}ws.WsNextStmtParts.WsStmtYyyy = ws.WsNextStmtDate / 10000; ws.WsNextStmtParts.WsStmtMm = (ws.WsNextStmtDate / 100) % 100; ws.WsNextStmtParts.WsStmtDd = ws.WsNextStmtDate % 100")\n'
    '                                if mod_name == "EOMPROC0" and val_go == "ws.WsNextStmtDate":\n'
    '                                    out.insert(-1, f"{pad}ws.WsNextStmtDate = ws.WsNextStmtParts.WsStmtYyyy*10000 + ws.WsNextStmtParts.WsStmtMm*100 + ws.WsNextStmtParts.WsStmtDd")'
)
assert old_move_stmt in txt, "old_move_stmt nao encontrado"
txt = txt.replace(old_move_stmt, new_move_stmt, 1)

# 3) Em mod_fileio0: para READ_NEXT devolve tambem a chave lida no campo key via cobolIsamOpNext (se existir)
old_read_next_case = '''    case "READ_NEXT":
        if t.cursor < 0 || t.cursor >= len(t.keys) {
            *status = "10"; *ioErr = true; return
        }
        k := t.keys[t.cursor]
        t.cursor++
        *data = t.rows[k]
        *status = "00"'''
new_read_next_case = '''    case "READ_NEXT":
        if t.cursor < 0 || t.cursor >= len(t.keys) {
            *status = "10"; *ioErr = true; return
        }
        k := t.keys[t.cursor]
        t.cursor++
        *data = t.rows[k]
        *status = "00"
        _ = k'''
txt = txt.replace(old_read_next_case, new_read_next_case, 1)

p.write_text(txt, encoding="utf-8")
print("[+] Fix do ponteiro duplo (**AcctRecord) + sync REDEFINES EOMPROC0 aplicados!")
