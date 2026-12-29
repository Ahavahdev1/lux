from pathlib import Path
import subprocess

pkg = Path("scripts_gerados/vault_cbs_pkg")
probe_file = pkg / "probe_dateutil.go"

# Escreve o probe de forma segura (sem quebras de linha nas strings)
code = r"""package main
import ("fmt"; "time")
func main() {
    fmt.Println("PROBE_START")
    var in1 Dateutil_LsDateInput
    var out1 Dateutil_LsDateOutput
    var res1 Dateutil_LsDateResult
    fnWkdy := "WKDY"
    in1.LsDate1 = 20260101
    Executar_Dateutil(&fnWkdy, &in1, &out1, &res1)
    fmt.Printf("WKDY_DONE: rc=%s flag=%s\n", res1.LsDateResultCode, out1.LsResultFlag)
    fmt.Println("PROBE_END")
}
"""
probe_file.write_text(code, encoding="utf-8")

print("[*] Executando probe corrigido...")
proc = subprocess.run(["go", "run", "."], cwd=str(pkg), capture_output=True, text=True, timeout=5)
print(proc.stdout + proc.stderr)
probe_file.unlink(missing_ok=True)
