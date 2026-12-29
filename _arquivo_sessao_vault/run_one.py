from pathlib import Path
import subprocess

pkg = Path("scripts_gerados/vault_cbs_pkg")
# Remove qq main antigo
for f in pkg.glob("*.go"):
    if f.name.startswith("runner_") or f.name == "probe_dateutil.go":
        f.unlink(missing_ok=True)

# Cria o runner especifico para DATEUTIL
runner = pkg / "runner_test_dateutil.go"
runner.write_text("""package main
import "fmt"
func main() {
    cobolIsamReset()
    var fn string = "BDAY"
    var in1 Dateutil_LsDateInput
    var out1 Dateutil_LsDateOutput
    var res1 Dateutil_LsDateResult
    in1.LsDate1 = 20260101
    in1.LsDaysToAdd = 1
    Executar_Dateutil(&fn, &in1, &out1, &res1)
    fmt.Printf("BDAY_DONE: rc=%s date=%d\\n", res1.LsDateResultCode, out1.LsResultDate)
}
""", encoding="utf-8")

print("[*] Executando TEST-DATEUTIL isolado...")
r = subprocess.run(["go", "run", "."], cwd=str(pkg), capture_output=True, text=True, timeout=10)
print(r.stdout + r.stderr)
