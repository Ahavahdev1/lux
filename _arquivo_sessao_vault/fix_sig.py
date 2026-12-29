from pathlib import Path
p = Path("mea_vault_cobol.py")
txt = p.read_text(encoding="utf-8")
txt = txt.replace(
    'def carregar_vault_cbs_cofre(ia, vault_dir: Path = Path("bankPoC/cobol-banking-system")) -> tuple[int, int, float]:',
    'def carregar_vault_cbs_cofre(ia, vault_dir: Path = Path("bankPoC/cobol-banking-system"), max_arquivos: int = 1000) -> tuple[int, int, float]:',
)
p.write_text(txt, encoding="utf-8")
