# -*- coding: utf-8 -*-
import ast
import json
import re
import hashlib
import contextlib
import io
from pathlib import Path

# 1. Simulação da memória de engramas
memoria_engramas = {
    "filtro_robusto": {
        "codigo": "def padrao_filtro_robusto(dados):\n    return [x for x in dados if x < 1000]",
        "origem": "teste_manual",
        "prompt_original": "filtro",
        "salvo_em": "2026-12-25"
    },
    "hash_seguro": {
        "codigo": "import hashlib\ndef salvar_hash(txt):\n    return hashlib.sha256(txt.encode()).hexdigest()",
        "origem": "qrag_engine",
        "prompt_original": "hash",
        "salvo_em": "2026-12-25"
    }
}

def nome_identificador_unico(base, chave, usados):
    slug = re.sub(r"[^a-zA-Z0-9_]+", "_", base.lower()).strip("_")[:40]
    if slug not in usados:
        usados.add(slug)
        return slug
    sufixo = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:6]
    return f"{slug}_{sufixo}"

def testar():
    print("[+] Iniciando teste empírico de exportação...")
    funcoes_src = []
    nomes_usados = set()
    
    for p_chave, dados in memoria_engramas.items():
        tree = ast.parse(dados["codigo"])
        
        # Simula a inserção de docstring
        doc_txt = f"Prompt: {dados['prompt_original']}\nOrigem: {dados['origem']}"
        
        # Manipula AST
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                node.body.insert(0, ast.Expr(value=ast.Constant(value=doc_txt)))
                funcoes_src.append(ast.unparse(node))
                print(f"  [OK] Processado: {node.name}")

    # Monta arquivo final
    codigo_final = "\n\n".join(funcoes_src)
    destino = Path("mea_certified_lib_test.py")
    destino.write_text(codigo_final, encoding="utf-8")
    
    # Valida
    try:
        ast.parse(codigo_final)
        print(f"[+] Biblioteca gerada com sucesso: {destino}")
        print("\n--- CONTEÚDO GERADO ---")
        print(codigo_final)
        print("-----------------------")
    except Exception as e:
        print(f"[-] Erro na geração: {e}")

if __name__ == "__main__":
    testar()