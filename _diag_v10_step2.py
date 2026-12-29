# -*- coding: utf-8 -*-
import re
from pathlib import Path
from sandbox_qrag_borda import HybridEdgeAI
from mea_web_learner import traduzir_query_tecnica, carregar_webdoc
from sandbox_frontend_doc import carregar_frontend_doc
from mea_vault_cobol import carregar_vault_cbs_cofre

ia = HybridEdgeAI()
for label, loader, path in [
    ("frontend", carregar_frontend_doc, Path("meu_cofre_mea/frontendDoc")),
    ("webdoc",   carregar_webdoc,       Path("meu_cofre_mea/webDoc")),
    ("cobol",    carregar_vault_cbs_cofre, Path("bankPoC/cobol-banking-system")),
]:
    if path.exists():
        loader(ia, path, max_arquivos=1000)

# Checa campos e categorias reais via recall
sample = ia.qrag.recall("javascript typescript go cobol", top_k=20)
if sample:
    print("Campos do hit:", sorted(sample[0].keys()))
    print("Categorias vistas:", sorted({str(h.get("category", "?")) for h in sample}))

for cat_arg in ("frontend_doc", ["frontend_doc"], {"frontend_doc"}):
    try:
        r = ia.qrag.recall("filtrar array", top_k=2, category_filter=cat_arg)
        print(f"category_filter={cat_arg!r} -> OK ({len(r)} hits, top={r[0]['key'][:40] if r else '-'})")
    except Exception as e:
        print(f"category_filter={cat_arg!r} -> ERRO: {e}")

# VaultCBS com query crua vs traduzir_query_tecnica
print("")
for q in ("calcular juros conta", "saldo cliente transferencia", "validar cartao"):
    q_en, _ = traduzir_query_tecnica(q)
    r_raw = ia.qrag.recall(q, top_k=2)
    r_en  = ia.qrag.recall(q_en, top_k=2)
    print(f"COBOL raw='{q}' -> {r_raw[0]['key'][:40] if r_raw else '-'} ({r_raw[0]['quantum_resonance'] if r_raw else 0:.1f})")
    print(f"COBOL en ='{q_en}' -> {r_en[0]['key'][:40] if r_en else '-'} ({r_en[0]['quantum_resonance'] if r_en else 0:.1f})")

# Roteador ressonante limpo (sem verbos genericos + exato)
PROTOS = {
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
r_ia = HybridEdgeAI()
r_ia.qrag.remember_batch([(f"proto/{l}", d, f"proto_{l}") for l, d in PROTOS.items()], auto_save=False)

STOP_CMD = {"exemplo", "converter", "migrar", "executar", "usar", "definir", "entender", "iterar", "tratar", "consulta", "ler", "para", "com", "dentro", "dois", "numeros", "no", "na", "do", "da", "e", "em"}
def limpar(q):
    toks = [t for t in re.findall(r"[A-Za-z0-9_.$+#-]+", q.lower()) if t not in STOP_CMD]
    return " ".join(toks) or q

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
print("")
ok1, ok2_m, tot_m = 0, 0, 0
for cat, esp, q in CASOS:
    ql = limpar(q)
    hits = [h for h in r_ia.qrag.recall(ql, top_k=35) if h.get("key","").startswith("proto/")]
    l1 = hits[0]["key"].split("/",1)[1] if hits else "?"
    l2 = hits[1]["key"].split("/",1)[1] if len(hits) > 1 else "-"
    hit1 = l1 in esp
    ok1 += int(hit1)
    if cat == "mista":
        tot_m += 1
        ok2_m += int(esp.issubset({l1, l2}))
    if not hit1 or cat == "mista":
        print(f"  [{cat:<6}] ql='{ql}' -> top1={l1} ({hits[0]['quantum_resonance'] if hits else 0:.1f}) | top2={l2} ({hits[1]['quantum_resonance'] if len(hits)>1 else 0:.1f})")
print(f"\nRoteador Ressonante limpo: {ok1}/{len(CASOS)} | Mistas Top-2: {ok2_m}/{tot_m}")
