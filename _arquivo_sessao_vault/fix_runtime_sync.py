from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

# Injeta cobolDateAddDays com logica real de BDAY (adiciona dias uteis pulando sabado e domingo)
# e tambem respeitando a assinatura usada no mod_dateutil.go
fn_def = '''func cobolDateAddDays(curDate int64, daysToAdd int64) int64 {
    t, err := time.Parse("20060102", fmt.Sprintf("%08d", curDate))
    if err != nil { return curDate }
    rem := daysToAdd
    for rem > 0 {
        t = t.AddDate(0, 0, 1)
        if t.Weekday() != time.Sunday && t.Weekday() != time.Saturday {
            rem--
        }
    }
    v, _ := strconv.ParseInt(t.Format("20060102"), 10, 64)
    return v
}
'''

if "func cobolDateAddDays" not in txt:
    marker = 'func cobolCurrentDate() string { return time.Now().Format("2006010215040500") }'
    txt = txt.replace(marker, marker + "\n" + fn_def, 1)
    p.write_text(txt, encoding="utf-8")
    print("[+] cobolDateAddDays inserido com sucesso dentro de RUNTIME_GO!")
else:
    print("[*] cobolDateAddDays ja presente no texto.")

# Garante que scripts_gerados/vault_cbs_pkg/runtime_cobol.go receba a versao atualizada
from mea_vault_cobol import RUNTIME_GO
pkg_dir = Path("scripts_gerados/vault_cbs_pkg")
pkg_dir.mkdir(parents=True, exist_ok=True)
(pkg_dir / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")
print("[+] runtime_cobol.go regravado com cobolDateAddDays ativo!")
