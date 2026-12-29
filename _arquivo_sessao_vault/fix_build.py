from pathlib import Path
p = Path("mea_batch_suite.py")
txt = p.read_text(encoding="utf-8")

# Remove a criacao do main_stub.go que causa redeclaração
txt = txt.replace('(pkg_dir / "main_stub.go").write_text(', 'pass; #')
txt = txt.replace('b_res = subprocess.run(["go", "build", "-o", str(pkg_dir / "_core_check.exe"), "."],', 
                  'b_res = subprocess.run(["go", "build", "."],')

p.write_text(txt, encoding="utf-8")
print("[+] mea_batch_suite.py: main_stub removido para build limpo!")
