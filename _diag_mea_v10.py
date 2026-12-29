# -*- coding: utf-8 -*-
import ast
import inspect
import re
import tempfile
import time
from pathlib import Path

from mea import QuantumFractalMemory1M
from sandbox_qrag_borda import HybridEdgeAI
from sandbox_python_doc import carregar_pydoc
from sandbox_frontend_doc import carregar_frontend_doc
from mea_web_learner import carregar_webdoc
from mea_vault_cobol import carregar_vault_cbs_cofre


def detectar_lang_v9(prompt: str) -> str:
    low = prompt.lower()
    if re.search(r"\b(go|golang)\b", low): return "go"
    if re.search(r"\b(cobol|gnucobol)\b", low): return "cobol"
    if re.search(r"\b(ts|typescript)\b", low): return "ts"
    if re.search(r"\b(js|javascript|node)\b", low): return "js"
    if re.search(r"\b(html|css)\b", low): return "html"
    if re.search(r"\b(ruby)\b", low): return "ruby"
    return "python"


def dump_ast(path: Path):
    if not path.exists():
        print(f"  {path}: [AUSENTE]")
        return
    tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    print(f"  {path}:")
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            ms = [n.name for n in node.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("__")]
            print(f"    class {node.name}: {ms}")
        elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            print(f"    def {node.name}({', '.join(a.arg for a in node.args.args)})")


# ---------------------------------------------------------------------------
# 1. INTROSPECCAO REAL
# ---------------------------------------------------------------------------
print("=" * 95)
print("1. INTROSPECCAO READ-ONLY (MODULOS E MOTOR REAL)")
print("=" * 95)
for p in (Path("quantum_brain.py"), Path("mea/memory.py")):
    dump_ast(p)

probe_ia = HybridEdgeAI()
q_cls = type(probe_ia.qrag)
print(f"\n  HybridEdgeAI.qrag classe : {q_cls.__module__}.{q_cls.__name__}")
q_methods = [m for m in dir(probe_ia.qrag) if not m.startswith("_")]
print(f"  ia.qrag metodos publicos : {q_methods}")
print(f"  ia.qrag.recall assinatura: {inspect.signature(probe_ia.qrag.recall)}")
print(f"  ia.qrag.remember_batch   : {inspect.signature(probe_ia.qrag.remember_batch) if hasattr(probe_ia.qrag, 'remember_batch') else 'AUSENTE'}")
q1m_methods = [m for m in dir(QuantumFractalMemory1M) if not m.startswith("_")]
print(f"  QFM1M metodos publicos   : {q1m_methods}")


# ---------------------------------------------------------------------------
# 2. A/B DE ROTEAMENTO: REGEX v9 vs ROTEADOR RESSONANTE BALANCEADO
# ---------------------------------------------------------------------------
print("\n" + "=" * 95)
print("2. A/B DE ROTEAMENTO: REGEX (v9) vs RESSONANTE BALANCEADO (ZERO IF/ELSE)")
print("=" * 95)

PROTOTIPOS = {
    "python": "python py def import pytest pip venv pandas numpy json.loads dict list comprehension dataclass asyncio flask fastapi django __init__ print len range open arquivo",
    "js":     "javascript js node nodejs npm const let function arrow promise async await fetch array.map array.filter console.log dom document.querySelector es2024 require",
    "ts":     "typescript ts tsc interface type generic readonly union enum keyof pick omit string number boolean tsconfig.json nestjs angular react tsx tipagem estatica",
    "go":     "go golang package main func fmt.println goroutine channel chan select defer struct slice make error nil go.mod go.sum gin fiber concorrencia",
    "rust":   "rust rs cargo crate fn let mut ownership borrow lifetime match option result vec string tokio impl trait struct enum unwrap memoria segura",
    "java":   "java jdk jvm javac public class static void main system.out.println hashmap arraylist stream optional spring boot maven gradle extends implements exception",
    "php":    "php composer laravel symfony echo array mysqli pdo $_GET $_POST $_SERVER namespace class function artisan blade wordpress servidor web",
    "sql":    "sql sqlite sqlite3 postgres mysql select from where inner join left join group by having order by insert update delete create table primary key foreign key index",
    "cobol":  "cobol copybook cpy identification division data division working-storage section procedure division pic 9 perform move display comp-3 cics vsam ims jcl mainframe",
}

t0 = time.perf_counter()
router_ia = HybridEdgeAI()
router_ia.qrag.remember_batch([(f"proto/{lang}", desc, f"proto_{lang}") for lang, desc in PROTOTIPOS.items()], auto_save=False)
print(f"Roteador balanceado carregado ({len(PROTOTIPOS)} prototipos) em {(time.perf_counter()-t0)*1000:.1f} ms")


def detectar_lang_ressonante(prompt: str):
    hits = router_ia.qrag.recall(prompt, top_k=35)
    cands = [(h["key"].split("/", 1)[1], float(h.get("quantum_resonance", 0.0))) for h in hits if h.get("key", "").startswith("proto/")]
    if not cands:
        return "?", 0.0, "?", 0.0
    l1, s1 = cands[0]
    l2, s2 = cands[1] if len(cands) > 1 else ("-", 0.0)
    return l1, s1, l2, s2


CASOS = [
    ("direta",    {"python"},        "exemplo python ler arquivo json"),
    ("direta",    {"js"},            "exemplo javascript filtrar array"),
    ("direta",    {"ts"},            "exemplo typescript interface usuario"),
    ("direta",    {"go"},            "exemplo golang somar dois numeros"),
    ("direta",    {"rust"},          "exemplo rust ler arquivo"),
    ("direta",    {"java"},          "exemplo java hashmap iterar"),
    ("direta",    {"php"},           "exemplo php conectar banco pdo"),
    ("direta",    {"sql"},           "exemplo sql group by contagem"),
    ("direta",    {"cobol"},         "exemplo cobol calcular juros conta"),
    ("implicita", {"python"},        "usar pandas e list comprehension para filtrar dados"),
    ("implicita", {"js"},            "usar console.log e async await com fetch"),
    ("implicita", {"ts"},            "definir interface com generic e readonly para usuario"),
    ("implicita", {"go"},            "usar goroutine com channel e defer no main"),
    ("implicita", {"rust"},          "entender ownership borrow checker e lifetime no cargo"),
    ("implicita", {"java"},          "iterar arraylist e hashmap com stream no spring boot"),
    ("implicita", {"php"},           "tratar formulario $_POST e consulta mysqli no laravel"),
    ("implicita", {"sql"},           "consulta select inner join group by com create table"),
    ("implicita", {"cobol"},         "ler copybook working-storage pic 9 na procedure division"),
    ("mista",     {"cobol", "go"},   "converter cobol para go"),
    ("mista",     {"sql", "python"}, "executar select join dentro do python"),
    ("mista",     {"ts", "js"},      "migrar javascript node para typescript"),
]

st = {"r": {"direta": 0, "implicita": 0, "mista": 0, "ms": 0.0}, "q": {"direta": 0, "implicita": 0, "mista": 0, "top2": 0, "ms": 0.0}}
tot = {"direta": 0, "implicita": 0, "mista": 0}
print(f"\n{'CAT':<9} | {'REGEX':<7} | {'Q-TOP1 (sc)':<15} | {'Q-TOP2 (sc)':<15} | {'MARG':>5} | {'MS':>5} | QUERY")
print("-" * 95)
for cat, esp, q in CASOS:
    tot[cat] += 1
    tr0 = time.perf_counter()
    rl = detectar_lang_v9(q)
    st["r"]["ms"] += (time.perf_counter() - tr0) * 1000
    st["r"][cat] += int(rl in esp)

    tq0 = time.perf_counter()
    q1, s1, q2, s2 = detectar_lang_ressonante(q)
    qm = (time.perf_counter() - tq0) * 1000
    st["q"]["ms"] += qm
    st["q"][cat] += int(q1 in esp)
    if cat == "mista" and esp.issubset({q1, q2}):
        st["q"]["top2"] += 1

    print(f"{cat:<9} | {rl:<4}{'OK' if rl in esp else 'XX'} | {q1:<7}{'OK' if q1 in esp else 'XX'} ({s1:4.1f}) | {q2:<9}({s2:4.1f}) | {s1-s2:5.1f} | {qm:5.2f} | {q}")

print("-" * 95)
for cat in ("direta", "implicita", "mista"):
    print(f"  {cat:<10}: Regex {st['r'][cat]}/{tot[cat]} | Ressonante Top-1 {st['q'][cat]}/{tot[cat]}")
print(f"  Mista Top-2 (pegou as 2 linguagens): {st['q']['top2']}/{tot['mista']}")
n_all = sum(tot.values())
print(f"  TOTAL     : Regex {sum(st['r'][c] for c in tot)}/{n_all} ({st['r']['ms']/n_all:.3f} ms/q) | Ressonante {sum(st['q'][c] for c in tot)}/{n_all} ({st['q']['ms']/n_all:.3f} ms/q)")


# ---------------------------------------------------------------------------
# 3. COFRES ISOLADOS + BENCHMARK SNAPSHOT (PYTHONDOC)
# ---------------------------------------------------------------------------
print("\n" + "=" * 95)
print("3. COFRES ISOLADOS E CUSTO DE BOOT / SNAPSHOT")
print("=" * 95)

cofres = {}
for nome, loader, path in [
    ("frontend", carregar_frontend_doc, Path("meu_cofre_mea/frontendDoc")),
    ("webdoc",   carregar_webdoc,       Path("meu_cofre_mea/webDoc")),
    ("cobol",    carregar_vault_cbs_cofre, Path("bankPoC/cobol-banking-system")),
]:
    if path.exists():
        c_ia = HybridEdgeAI()
        n_a, n_b, ms = loader(c_ia, path, max_arquivos=1000)
        cofres[nome] = c_ia
        print(f"  Cofre isolado {nome:<9}: {n_a:3d} arqs | {n_b:4d} blocos | {ms:6.1f} ms")

for nome, q in [
    ("frontend", "exemplo javascript filtrar array"),
    ("frontend", "exemplo typescript interface usuario"),
    ("webdoc",   "fibonacci em go"),
    ("cobol",    "calcular juros conta"),
]:
    if nome not in cofres:
        continue
    t0 = time.perf_counter()
    hits = cofres[nome].qrag.recall(q, top_k=3)
    ms = (time.perf_counter() - t0) * 1000
    top = hits[0] if hits else {}
    print(f"    -> [{nome:<8}] {ms:5.2f} ms | sc={top.get('quantum_resonance', 0.0):5.1f} | {top.get('key', '-')[:58]}")

# Benchmark real de load + snapshot do pythonDoc (se houver save_snapshot/load_snapshot)
py_path = Path("meu_cofre_mea/pythonDoc")
if py_path.exists():
    py_ia = HybridEdgeAI()
    n_a, n_b, ms_idx = carregar_pydoc(py_ia, py_path, max_arquivos=1000)
    print(f"\n  PythonDoc indexacao fria: {n_a} arqs | {n_b} blocos | {ms_idx:.1f} ms ({(n_b/(ms_idx/1000)):.0f} blocos/s)")
    if hasattr(py_ia.qrag, "save_snapshot") and hasattr(py_ia.qrag, "load_snapshot"):
        with tempfile.TemporaryDirectory() as tmpd:
            t_s = time.perf_counter()
            py_ia.qrag.save_snapshot(tmpd)
            ms_save = (time.perf_counter() - t_s) * 1000
            py_reload = QuantumFractalMemory1M(memory_file=None, n_qubits=64) if isinstance(py_ia.qrag, QuantumFractalMemory1M) else type(py_ia.qrag)()
            t_l = time.perf_counter()
            py_reload.load_snapshot(tmpd)
            ms_load = (time.perf_counter() - t_l) * 1000
            print(f"  Snapshot PythonDoc      : save={ms_save:.1f} ms | load={ms_load:.1f} ms (ganho boot: {ms_idx/max(ms_load,0.1):.1f}x!)")
    else:
        print("  Snapshot em ia.qrag     : NAO DISPONIVEL diretamente nessa classe")

    t0 = time.perf_counter()
    py_hits = py_ia.qrag.recall("exemplo python ler arquivo json", top_k=5)
    ms_py = (time.perf_counter() - t0) * 1000
    print(f"  PythonDoc recall top-3 ({ms_py:.2f} ms):")
    for h in py_hits[:3]:
        print(f"    sc={h.get('quantum_resonance', 0.0):5.1f} | {h.get('key', '-')[:68]}")

print("\n[FIM DO DIAGNOSTICO READ-ONLY]")
