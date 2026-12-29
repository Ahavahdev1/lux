# -*- coding: utf-8 -*-
import inspect, json, re
from pathlib import Path
import miner_ast_autonomo as maa
from mea_polyglot_learner_v10 import compilar_executar

print("=" * 95)
print("1. INVENTARIO DE ASSINATURAS TIPADAS NOS 1.170 BLOCOS MINERADOS")
print("=" * 95)
blocks = json.loads(Path("meu_cofre_mea/.mea_cache/polyglot_learner_v10/mined_blocks.json").read_text(encoding="utf-8"))

sigs = {"go": [], "rust": [], "java": [], "ts": []}
for bid, b in blocks.items():
    lg = b["lang"]
    txt = (b.get("helpers", "") + "\n" + b.get("main_body", ""))
    if lg == "java":
        for ret, fn, args in re.findall(r"\bpublic\s+static\s+([A-Za-z0-9_<>\[\]]+)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)", txt):
            sigs["java"].append((bid, fn, args.strip(), ret))
    elif lg == "go":
        for fn, args, ret in re.findall(r"\bfunc\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*([^{\n]*)\{", b.get("helpers", "")):
            sigs["go"].append((bid, fn, args.strip(), ret.strip() or "void"))
    elif lg == "rust":
        for fn, args, ret in re.findall(r"\bfn\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:->\s*([^{\n]+))?\s*\{", b.get("helpers", "")):
            sigs["rust"].append((bid, fn, args.strip(), (ret or "()").strip()))
    elif lg == "ts":
        for fn, args, ret in re.findall(r"\bfunction\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?::\s*([^{\n]+))?\s*\{", txt):
            sigs["ts"].append((bid, fn, args.strip(), (ret or "any").strip()))

for lg, lst in sigs.items():
    com_ret = [x for x in lst if x[3] not in ("void", "()", "any")]
    print(f"  {lg:<5}: {len(lst):3d} funcoes extraidas ({len(com_ret):3d} com retorno tipado)")
    for ex in com_ret[:5]:
        print(f"         {ex[0]} :: {ex[1]}({ex[2]}) -> {ex[3]}")

# Checa pares compativeis em Java (ex: retorno da A == tipo do 1o arg da B!)
java_ret = [(bid, fn, ret) for bid, fn, args, ret in sigs["java"] if ret != "void"]
java_arg1 = []
for bid, fn, args, ret in sigs["java"]:
    parts = [a.strip() for a in args.split(",") if a.strip()]
    if len(parts) == 1:
        t1 = parts[0].rsplit(" ", 1)[0].strip()
        java_arg1.append((bid, fn, t1, ret))
pares_java = [(a, b) for a in java_ret for b in java_arg1 if a[0] != b[0] and a[2] == b[2]]
print(f"\n  Pares Java naturalmente conectaveis A()->T e B(T)->U: {len(pares_java)} pares!")
for a, b in pares_java[:6]:
    print(f"    {a[1]}() -> [{a[2]}] -> {b[1]}({b[2]}) -> {b[3]}")

print("\n" + "=" * 95)
print("2. INSPECAO DO miner_ast_autonomo.py")
print("=" * 95)
for fn in ("_abstrair_par_ast", "_extrair_menor_diferenca"):
    if hasattr(maa, fn):
        src = inspect.getsource(getattr(maa, fn))
        print(f"  def {fn}: {len(src.splitlines())} linhas | doc/head: {src.splitlines()[1] if len(src.splitlines())>1 else ''}")

print("\n" + "=" * 95)
print("3. SONDAGEM DE ERROS INEDITOS (SEM OPERADOR PRONTO) NOS COMPILADORES REAIS")
print("=" * 95)
erros_ineditos = [
    ("rust_str_to_string", "rust", 'fn f(s: String) { println!("{}", s); }\nfn main() { f("ola"); }'),
    ("rust_borrow_move",   "rust", 'fn usa(v: Vec<i32>) { println!("{}", v.len()); }\nfn main() { let v = vec![1,2]; usa(v); println!("{}", v.len()); }'),
    ("rust_unused_var",    "rust", 'fn main() { let segredo = 42; println!("ok"); }'),
    ("ts_typo_prop",       "ts",   'interface U { nome: string }\nconst u: U = { nome: "Ana" };\nconsole.log(u.nom);'),
    ("go_unused_var",      "go",   'package main\nimport "fmt"\nfunc main() { x := 10; fmt.Println("ok") }'),
    ("java_type_mismatch", "java", 'public class Main { public static void main(String[] args) { int x = "123"; System.out.println(x); } }'),
]
for nome, lg, cod in erros_ineditos:
    ok, out = compilar_executar(cod, lg)
    print(f"  [{nome:<18}] ok={ok}")
    for ln in out.splitlines()[:8]:
        print(f"      {ln}")
