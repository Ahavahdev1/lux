from pathlib import Path
p = Path("mea_batch_suite.py")
txt = p.read_text(encoding="utf-8")
txt = txt.replace(
    '(pkg_dir / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")',
    '(pkg_dir / "go.mod").write_text("module vaultcbs\\n\\ngo 1.21\\n", encoding="utf-8")\n    (pkg_dir / "runtime_cobol.go").write_text(RUNTIME_GO, encoding="utf-8")',
    1,
)
p.write_text(txt, encoding="utf-8")
