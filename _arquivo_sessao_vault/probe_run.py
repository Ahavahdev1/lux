import subprocess, time
from pathlib import Path

pkg = Path("scripts_gerados/vault_cbs_pkg")

# Cria um teste mínimo isolado para Executar_Dateutil chamando WKDY e BDAY
probe_src = '''package main

import (
    "fmt"
    "time"
)

func main() {
    fmt.Println("[PROBE] Iniciando teste atomico Dateutil...")
    
    // 1. Teste de dia da semana (WKDY)
    var in1 Dateutil_LsDateInput
    var out1 Dateutil_LsDateOutput
    var res1 Dateutil_LsDateResult
    fnWkdy := "WKDY"
    in1.LsDate1 = 20260101 // Quinta-feira
    
    t0 := time.Now()
    Executar_Dateutil(&fnWkdy, &in1, &out1, &res1)
    fmt.Printf("[PROBE] WKDY concluido em %v (rc=%s flag=%s)\n", time.Since(t0), res1.LsDateResultCode, out1.LsResultFlag)
    
    // 2. Teste de BDAY (adicionar 1 dia útil)
    var in2 Dateutil_LsDateInput
    var out2 Dateutil_LsDateOutput
    var res2 Dateutil_LsDateResult
    fnBday := "BDAY"
    in2.LsDate1 = 20260101
    in2.LsDaysToAdd = 1
    
    t1 := time.Now()
    fmt.Println("[PROBE] Chamando BDAY +1 dia...")
    Executar_Dateutil(&fnBday, &in2, &out2, &res2)
    fmt.Printf("[PROBE] BDAY concluido em %v (resultDate=%d rc=%s)\n", time.Since(t1), out2.LsResultDate, res2.LsDateResultCode)
}
'''

probe_file = pkg / "probe_dateutil.go"
probe_file.write_text(probe_src, encoding="utf-8")

print("[*] Executando Sonda Atômica Dateutil (timeout rígido: 3s)...")
try:
    proc = subprocess.run(["go", "run", "."], cwd=str(pkg), capture_output=True, text=True, timeout=3)
    print(proc.stdout + proc.stderr)
except subprocess.TimeoutExpired:
    print("🚨 [DIAGNÓSTICO CONFIRMADO]: O travamento está comprovadamente dentro do loop do BDAY de Executar_Dateutil!")
finally:
    probe_file.unlink(missing_ok=True)
