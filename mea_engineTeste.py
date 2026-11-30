import ast
import subprocess
import tempfile
import os
from typing import List, Dict, Any

class MEABugSurgeon(ast.NodeTransformer):
    """
    Motor avançado de mutação estrutural da AST:
    - Modifica operadores relacionais (<, >, ==, etc.)
    - Modifica ajustes de off-by-one em constantes numéricas (ex: i+1, len-1)
    """
    def __init__(self, target_line: int, op_replacement: Dict[Any, Any] = None, const_delta: int = 0):
        self.target_line = target_line
        self.op_replacement = op_replacement or {}
        self.const_delta = const_delta

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        if hasattr(node, 'lineno') and node.lineno == self.target_line:
            new_ops = []
            for op in node.ops:
                op_type = type(op)
                if op_type in self.op_replacement:
                    new_ops.append(self.op_replacement[op_type]())
                else:
                    new_ops.append(op)
            node.ops = new_ops
        return self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        # Permite corrigir pequenos off-by-ones em constantes numéricas na linha alvo
        if hasattr(node, 'lineno') and node.lineno == self.target_line and isinstance(node.value, int):
            node.value += self.const_delta
        return self.generic_visit(node)


class MEASandboxRunner:
    @staticmethod
    def evaluate_patch(mutated_code: str, test_code: str) -> bool:
        with tempfile.TemporaryDirectory() as tmpdir:
            test_path = os.path.join(tmpdir, "test_solution.py")
            full_content = mutated_code + "\n\n" + test_code
            with open(test_path, "w", encoding="utf-8") as f:
                f.write(full_content)
            try:
                result = subprocess.run(
                    ["pytest", test_path],
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                return result.returncode == 0
            except subprocess.TimeoutExpired:
                return False


def zero_llm_mea_loop(buggy_code: str, unit_test_code: str, target_line: int) -> str:
    """
    Loop autônomo Zero-LLM expandido: Explora permutação de operadores e deltas numéricos.
    """
    # Matriz de mutações combinatórias simulando o QUBO/Beam Search local
    operator_mutations = [
        {ast.Gt: ast.Eq},
        {ast.Gt: ast.NotEq},
        {ast.Gt: ast.Lt},
        {ast.Gt: ast.LtE},
        {ast.Gt: ast.GtE},
    ]
    
    delta_mutations = [0, 1, -1] # Para corrigir off-by-ones em índices ou limites

    print(f"[*] Iniciando Busca Combinatória Zero-LLM (Espaço vetorial expandido)...")

    attempt = 0
    for op_rule in operator_mutations:
        for delta in delta_mutations:
            attempt += 1
            tree = ast.parse(buggy_code)
            surgeon = MEABugSurgeon(target_line=target_line, op_replacement=op_rule, const_delta=delta)
            new_tree = surgeon.visit(tree)
            ast.fix_missing_locations(new_tree)
            
            mutated_code_str = ast.unparse(new_tree)
            
            # Validação atômica no sandbox
            if MEASandboxRunner.evaluate_patch(mutated_code_str, unit_test_code):
                print(f"[+] Sucesso na tentativa #{attempt} (Mutação AST + Delta {delta})!")
                return mutated_code_str

    raise RuntimeError("[-] Espaço simbólico esgotado. Nenhuma mutação determinística resolveu o teste.")


if __name__ == "__main__":
    # Código com erro estrutural clássico de operador em busca linear
    buggy_code = """
def find_first(arr, val):
    for i in range(len(arr)):
        if arr[i] == val + 1:  # Erro intencional: comparando com val + 1 em vez de val
            return i
    return -1
"""

    # Teste unitário oráculo correspondente
    unit_test_code = """
def test_find():
    assert find_first([10, 20, 30, 40], 30) == 2
"""

    print("[*] 1. Código Original com Erro:")
    print(buggy_code)

    try:
        # Executa o ciclo fechado 100% na CPU, sem intervenção de LLM
        fixed_code = zero_llm_mea_loop(buggy_code, unit_test_code, target_line=4)
        
        print("\n[SUCESSO ABSOLUTO - 100% ZERO-LLM]")
        print("Código Corrigido pelo Núcleo Simbólico:")
        print(fixed_code)
        
    except RuntimeError as e:
        print(f"\n{e}")
        print("[!] Acionando fallback para modelo local de 1.5B...")