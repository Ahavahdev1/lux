import re
import subprocess
from pathlib import Path

p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")

old_goto = '''                elif up.startswith("GO TO "):
                    tgt_p = to_go_ident(ln[6:].strip().split()[0], export=False)'''
new_goto = '''                elif re.match(r"^GO\\s+TO\\s+", up):
                    tgt_p = to_go_ident(re.sub(r"^GO\\s+TO\\s+", "", ln.strip(), flags=re.I).split()[0], export=False)'''

assert old_goto in txt, "old_goto nao encontrado"
txt = txt.replace(old_goto, new_goto, 1)
p.write_text(txt, encoding="utf-8")
print("[+] GO\\s+TO corrigido em mea_vault_cobol.py!")

# Re-inspecionar o que IX101A usa em RAW-DATA e o que IC101A espera de IC102A
print("\n--- IX101A RAW-DATA ---")
ix_cbl = Path("nist-ccvs85-modernization-benchmark/02_INDEXED_VSAM/cobol/IX101A.cbl").read_text(encoding="latin-1", errors="ignore")
for i, ln in enumerate(ix_cbl.splitlines(), 1):
    if "RAW-DATA" in ln or "GO       TO" in ln:
        print(f"  {i}: {ln.rstrip()}")

print("\n--- IC101A CALL IC102A ---")
ic_cbl = Path("nist-ccvs85-modernization-benchmark/03_INTER_PROGRAM/cobol/IC101A.cbl").read_text(encoding="latin-1", errors="ignore")
for i, ln in enumerate(ic_cbl.splitlines(), 1):
    if "IC102A" in ln or "CALL " in ln:
        print(f"  {i}: {ln.rstrip()}")
