import ast
from pathlib import Path
import run_humanevalfix_heldout as hef
from collections import Counter

def get_tokens(code):
    try:
        tree = ast.parse(code)
        return [type(n).__name__ for n in ast.walk(tree)]
    except: return []

hef_dir = hef.HEF_DIR
correcoes = hef_dir / "correct_python_programs"
bugados = hef_dir / "python_programs"
falhas = []

# Identifica arquivos que nao geraram patch (FALHA na auditoria)
patches_dir = Path("_patches_humanevalfix_v3")
resolvidos = {f.stem.replace("_fixed", "") for f in patches_dir.glob("*_fixed.py")}

print(f"{'CASO':<15} | {'LACUNA ESTRUTURAL (GABARITO - BUGGY)'}")
print("-" * 100)

for py in sorted(correcoes.glob("hef_*.py")):
    mod = py.stem
    if mod not in resolvidos:
        # Extrai o que o gabarito TEM que o buggy NAO TEM
        code_gab = py.read_text(encoding="utf-8-sig")
        code_bug = (bugados / f"{mod}.py").read_text(encoding="utf-8")
        
        # Analise basica de diff de tipos de nos
        tokens_g = Counter(get_tokens(code_gab))
        tokens_b = Counter(get_tokens(code_bug))
        
        diff = tokens_g - tokens_b
        if diff:
            missing = list(diff.keys())
            print(f"[{mod:<10}] | Faltam: {missing}")