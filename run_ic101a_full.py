import os, re, subprocess
from pathlib import Path
import mea_vault_cobol

# 1. Confere se mea_vault_cobol ja possui metodo multi-modulo
methods = [m for m in dir(mea_vault_cobol.CobolToGoMotorMEA) if not m.startswith("_")]
print("Metodos publicos CobolToGoMotorMEA:", methods)

# 2. Gera ic102a_sub.go a partir da saida REAL da MEA (sem runtime duplicado, com ws persistente e cobolRegister)
sdir = Path("nist_ic101a_sandbox")
raw_ic2 = (sdir / "ic102a_raw.go").read_text(encoding="utf-8")

# Extrai apenas a struct e a funcao Executar_Ic102a geradas pela MEA
m_struct = re.search(r"(type WorkingStorage struct \{.*?\})", raw_ic2, re.DOTALL)
m_func = re.search(r"(func Executar_Ic102a\(.*?\n\})", raw_ic2, re.DOTALL)
assert m_struct and m_func, "Nao foi possivel extrair Executar_Ic102a"

struct_code = m_struct.group(1).replace("type WorkingStorage struct", "type Ic102aWorkingStorage struct", 1)
func_code = m_func.group(1)
# Promove ws para nivel de pacote (semantica ANSI COBOL-85 de persistencia entre CALLs)
func_code = func_code.replace("    var ws WorkingStorage\n    ws.CallCount = 0\n", "    ws := &wsIc102a\n", 1)

sub_go = f"""package main

// Gerado deterministicamente pela MEA a partir de IC102A.cbl (companion callee)
// Semantica ANSI COBOL-85: WORKING-STORAGE persistente entre chamadas (CALL)
{struct_code}

var wsIc102a = Ic102aWorkingStorage{{CallCount: 0}}

{func_code}

func init() {{
    cobolRegister("IC102A", func(args ...interface{{}}) {{
        if len(args) >= 1 {{
            if p, ok := args[0].(*int64); ok {{
                Executar_Ic102a(p)
            }}
        }}
    }})
}}
"""
(sdir / "ic102a_sub.go").write_text(sub_go, encoding="utf-8")

# Remove os arquivos .cbl/raw que nao sao .go da compilacao Go (ic102a_raw.go tem main duplicado!)
raw_file = sdir / "ic102a_raw.go"
if raw_file.exists():
    raw_file.rename(sdir / "ic102a_raw.go.bak")

# 3. Compila e executa IC101A + IC102A juntos!
b = subprocess.run(["go", "build", "-o", "nist_ic101a.exe", "."], cwd=sdir, capture_output=True, text=True)
if b.returncode != 0:
    print("[FAIL] go build:", b.stderr)
    raise SystemExit(1)
print("[OK] go build . (IC101A + IC102A) PASSOU!")

rep = sdir / "dd_xxxxx055.txt"
if rep.exists(): rep.unlink()
env = os.environ.copy()
env["COBOL_DD_XXXXX055"] = str(rep.resolve())
r = subprocess.run([str((sdir / "nist_ic101a.exe").resolve())], cwd=sdir, env=env, capture_output=True, text=True)
print("STDOUT:", r.stdout.strip())
if r.stderr.strip(): print("STDERR:", r.stderr.strip())

print("\n--- RELATORIO NIST (IC101A) ---")
for ln in rep.read_text(encoding="utf-8", errors="ignore").splitlines():
    if re.search(r"END OF TEST|TESTS WERE|TEST\(S\)|FAIL", ln):
        print(" ", ln.strip())
