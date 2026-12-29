# -*- coding: utf-8 -*-
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from Chat_MEA_v8 import _ajuda, _executar_otimizacao_qubo, _ler_bloco_multilinha
from Chat_MEA_v9 import AssistenteMEASoberanoV9
from mea import QuantumFractalMemory1M
from mea_polyglot_v10 import LANG_SPECS, PolyglotVaultV10
from mea_app_builder_v10 import construir_app_zero_llm, parse_prompt_to_ir
from mea_polyglot_learner_v10 import MEAPolyglotLearnerV10
from _diag_transmutacao_universal import TransmutadorUniversalMEA
from mea_autonomous_composer_v10 import DataflowComposerJava
from mea_repair_engine import EpisodicQRAG, analisar_codigo_ast
from mea_web_learner import (
    buscar_ddg_instant,
    buscar_duckduckgo_html,
    buscar_stackoverflow,
    buscar_wikipedia,
    embrulhar_se_parcial,
    salvar_conhecimento_web,
)
from sandbox_qrag_borda import HybridEdgeAI


_REGEX_FENCE_GENERIC = re.compile(
    r"```([a-zA-Z0-9_+#-]*)\s*\n(.*?)```",
    flags=re.IGNORECASE | re.DOTALL,
)

_EXT_MAP = {lang: spec["ext"] for lang, spec in LANG_SPECS.items()}
_EXT_MAP.update({"html": ".html", "css": ".css"})

_QUER_CODIGO_KWS = (
    "exemplo", "codigo", "código", "script", "como usar", "como fazer",
    "crie", "gere", "programa", "pipeline", "monte", "funcao", "função",
    "code", "example", "snippet", "escreva", "implemente",
)

_LANG_BINS = {
    "python": ["python"],
    "js": ["node"],
    "ts": ["tsc", "node"],
    "go": ["go"],
    "rust": ["rustc"],
    "java": ["javac", "java"],
    "php": ["php"],
    "sql": ["sqlite3"],
    "cobol": ["cobc"],
}


def detectar_runtimes_locais() -> Dict[str, Dict[str, Optional[str]]]:
    status: Dict[str, Dict[str, Optional[str]]] = {}
    for lang, bins in _LANG_BINS.items():
        mapa = {}
        for b in bins:
            mapa[b] = sys.executable if b == "python" else shutil.which(b)
        status[lang] = mapa
    return status


def _embrulhar_poliglota(codigo: str, lang: str) -> str:
    c = (codigo or "").strip()
    if not c:
        return ""
    if lang == "go":
        return embrulhar_se_parcial(c, "go")
    if lang == "rust" and "fn main" not in c:
        return f"{c}\n\nfn main() {{\n    println!(\"[OK] Rust compilado\");\n}}\n"
    if lang == "java" and "class " not in c:
        return (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            f"        {c}\n"
            "    }\n"
            "}\n"
        )
    if lang == "php" and not c.lstrip().startswith("<?php"):
        return f"<?php\n{c}\n"
    return c


def _extrair_candidatos_codigo(texto: str, lang: str) -> List[str]:
    cands: List[str] = []
    if not texto:
        return cands
    # 1) Bloco marcado pelo webDoc: [CODE LANG | url]\n...
    tag_re = re.compile(rf"\[CODE\s+{re.escape(lang.upper())}[^\]]*\]\s*\n(.*)", flags=re.I | re.S)
    m_tag = tag_re.search(texto)
    if m_tag:
        cands.append(m_tag.group(1).strip())
    # 2) Fences markdown ```lang ... ```
    aliases = {
        "python": {"python", "py"},
        "js": {"js", "javascript", "node"},
        "ts": {"ts", "typescript"},
        "go": {"go", "golang"},
        "rust": {"rust", "rs"},
        "java": {"java"},
        "php": {"php"},
        "sql": {"sql", "sqlite", "sqlite3"},
        "cobol": {"cobol", "cob", "cbl"},
    }.get(lang, {lang})
    for m in _REGEX_FENCE_GENERIC.finditer(texto):
        fl = m.group(1).strip().lower()
        body = m.group(2).strip()
        if body and (fl in aliases or fl == ""):
            cands.append(body)
    # 3) Se for codigo puro sem markdown (evita tratar prose README como codigo)
    if not cands and lang in ("rust", "java", "php", "sql", "go"):
        sinais = {
            "rust": ("fn ", "let ", "println!"),
            "java": ("class ", "System.out", "public static void main"),
            "php": ("<?php", "echo ", "$"),
            "sql": ("SELECT ", "CREATE TABLE", "INSERT INTO"),
            "go": ("package main", "func ", "fmt.Print"),
        }.get(lang, ())
        if any(s.lower() in texto.lower() for s in sinais):
            cands.append(texto.strip())
    return cands


class AssistenteMEASoberanoV10(AssistenteMEASoberanoV9):
    def __init__(
        self,
        ia: HybridEdgeAI,
        eqrag: EpisodicQRAG,
        pv: PolyglotVaultV10,
        webdoc_dir: Path = Path("meu_cofre_mea/webDoc"),
    ):
        super().__init__(ia, eqrag, webdoc_dir=webdoc_dir)
        self.pv = pv
        self.runtimes = detectar_runtimes_locais()
        self.learner = None

    # --- Sandbox poliglota: estende v9 com Rust, Java, PHP e SQL ---
    def _executar_em_sandbox_dinamico(self, codigo: str, lang: str) -> Tuple[bool, str]:
        lang = (lang or "python").lower().strip()
        if lang == "rust":
            rustc = self.runtimes["rust"].get("rustc")
            if not rustc:
                return False, "[RUNTIME AUSENTE]: rustc nao encontrado."
            with tempfile.TemporaryDirectory() as tmpd:
                src = Path(tmpd) / "mea_prog.rs"
                exe = Path(tmpd) / ("mea_prog.exe" if os.name == "nt" else "mea_prog")
                src.write_text(codigo, encoding="utf-8")
                try:
                    cp = subprocess.run([rustc, str(src), "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
                    if cp.returncode != 0:
                        return False, (cp.stderr or cp.stdout).strip()
                    rp = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
                    return rp.returncode == 0, (rp.stdout + rp.stderr).strip()
                except subprocess.TimeoutExpired:
                    return False, "[TIMEOUT]: execucao Rust excedeu limite."

        if lang == "java":
            javac = self.runtimes["java"].get("javac")
            java = self.runtimes["java"].get("java")
            if not javac or not java:
                return False, "[RUNTIME AUSENTE]: javac/java nao encontrado."
            m_cls = re.search(r"\bpublic\s+class\s+([A-Za-z_][A-Za-z0-9_]*)", codigo)
            if not m_cls:
                m_cls = re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", codigo)
            cls_name = m_cls.group(1) if m_cls else "Main"
            codigo_run = re.sub(r"^\s*package\s+[^;]+;\s*", "", codigo, count=1, flags=re.M)
            with tempfile.TemporaryDirectory() as tmpd:
                src = Path(tmpd) / f"{cls_name}.java"
                src.write_text(codigo_run, encoding="utf-8")
                try:
                    cp = subprocess.run([javac, str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
                    if cp.returncode != 0:
                        return False, (cp.stderr or cp.stdout).strip()
                    if "static void main" not in codigo_run:
                        return True, f"[COMPILADO OK via javac ? classe utilitaria `{cls_name}` sem main()]"
                    rp = subprocess.run([java, "-cp", tmpd, cls_name], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
                    return rp.returncode == 0, (rp.stdout + rp.stderr).strip()
                except subprocess.TimeoutExpired:
                    return False, "[TIMEOUT]: execucao Java excedeu limite."

        if lang == "php":
            php = self.runtimes["php"].get("php")
            if not php:
                return False, "[RUNTIME AUSENTE]: php nao encontrado."
            with tempfile.TemporaryDirectory() as tmpd:
                src = Path(tmpd) / "mea_prog.php"
                src.write_text(codigo, encoding="utf-8")
                try:
                    rp = subprocess.run([php, str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
                    return rp.returncode == 0, (rp.stdout + rp.stderr).strip()
                except subprocess.TimeoutExpired:
                    return False, "[TIMEOUT]: execucao PHP excedeu limite."

        if lang == "sql":
            sqlite3 = self.runtimes["sql"].get("sqlite3")
            if not sqlite3:
                return False, "[RUNTIME AUSENTE]: sqlite3 nao encontrado."
            script = ".headers on\n.mode column\n" + codigo.strip() + ("\n" if not codigo.strip().endswith(";") else "\n")
            try:
                rp = subprocess.run([sqlite3, ":memory:"], input=script, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
                out = (rp.stdout + rp.stderr).strip()
                return rp.returncode == 0, out
            except subprocess.TimeoutExpired:
                return False, "[TIMEOUT]: execucao SQL excedeu limite."

        if lang == "go":
            go_bin = self.runtimes["go"].get("go")
            if not go_bin:
                return False, "[RUNTIME AUSENTE]: go nao encontrado."
            with tempfile.TemporaryDirectory() as tmpd:
                src = Path(tmpd) / "mea_prog.go"
                src.write_text(codigo, encoding="utf-8")
                try:
                    rp = subprocess.run([go_bin, "run", str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
                    return rp.returncode == 0, (rp.stdout + rp.stderr).strip()
                except subprocess.TimeoutExpired:
                    return False, "[TIMEOUT]: execucao Go excedeu 30s."

        if lang == "cobol" and not self.runtimes["cobol"].get("cobc"):
            return False, "[INFO]: cobc nao instalado localmente — use `/migrar_banco` para transpilar COBOL -> Go."

        return super()._executar_em_sandbox_dinamico(codigo, lang)

    # --- Indexa snippet certificado na categoria isolada da sessao + reforco Hebbiano ---
    def _indexar_certificado_v10(self, prompt: str, codigo: str, lang: str, origem: str):
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", prompt.lower()).strip("_")[:48] or "snippet"
        key = f"webdoc/{lang}_{slug}#cert"
        cat = f"webdoc_{lang}"
        bloco = f"[CODE {lang.upper()} | {origem}]\n{codigo}"
        self.ia.qrag.remember_batch([(key, bloco[:1800], cat)], auto_save=False)
        self.pv._registrar_vocab(lang, codigo)
        self.pv.registrar_episodio_verificado(prompt, codigo, lang)

    # --- Aprendizado web poliglota dirigido pelo Roteador Ressonante v10 ---
    def aprender_na_web_v10(self, prompt: str, lang_alvo: str, forcar_codigo: bool = True) -> dict:
        t0 = time.perf_counter()
        print(f"  [WEB-LEARNER v10] Pesquisando ({lang_alvo.upper()})...")
        docs = []
        if forcar_codigo:
            docs.extend(buscar_stackoverflow(prompt, lang_hint=lang_alvo))
        if not docs:
            docs.extend(buscar_wikipedia(prompt))
        if not docs:
            docs.extend(buscar_ddg_instant(prompt))
        if not docs or (forcar_codigo and not any(d.get("codigos") for d in docs)):
            docs.extend(buscar_duckduckgo_html(prompt, max_pages=2))

        if not docs:
            return {
                "tipo": "ood",
                "texto": f"[WEB-LEARNER v10]: Sem resultados na web para {lang_alvo.upper()}.",
                "score": 0.0,
                "ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        arq_salvo = salvar_conhecimento_web(self.ia, self.webdoc_dir, prompt, docs, lang=lang_alvo if forcar_codigo else "conceito")

        if forcar_codigo:
            for d in docs:
                for raw_code in d.get("codigos", []):
                    cand = _embrulhar_poliglota(raw_code, lang_alvo)
                    ok, out = self._executar_em_sandbox_dinamico(cand, lang_alvo)
                    if not ok and lang_alvo == "python":
                        curado = self._aprender_com_erro(out, cand)
                        if curado:
                            ok, out = self._executar_em_sandbox_dinamico(curado, lang_alvo)
                            if ok:
                                cand = curado
                    if ok:
                        self.ia.reforcar(2.0)
                        self._indexar_certificado_v10(prompt, cand, lang_alvo, d["url"])
                        self._consolidar_engrama(prompt, cand, f"WebLearner v10 ({d['url']})", linguagem=lang_alvo)
                        return {
                            "tipo": "codigo",
                            "codigo": cand,
                            "linguagem": lang_alvo,
                            "origem": f"WebLearner v10 + Sandbox ({d['url']})",
                            "score": 95.0,
                            "ms": round((time.perf_counter() - t0) * 1000, 2),
                            "web_indexed": str(arq_salvo),
                        }

        resumo = (docs[0].get("texto") or "").strip()
        if not resumo and docs[0].get("codigos"):
            resumo = "Snippet encontrado (nao validado no sandbox):\n" + docs[0]["codigos"][0]
        return {
            "tipo": "conceito",
            "texto": f"[INDEXADO -> {arq_salvo.name if arq_salvo else 'RAM'} | {lang_alvo.upper()}]\nFonte: {docs[0]['url']}\n\n{resumo}",
            "score": 88.0,
            "ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    # --- Roteamento v10: zero if/else de linguagem + isolamento por categoria ---
    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()
        quer_codigo = any(k in low for k in _QUER_CODIGO_KWS)

        rota = self.pv.rotear_linguagem(prompt, top_k=2)
        if not rota:
            probe_hits = self.ia.qrag.recall(prompt, top_k=1)
            cat_auto = probe_hits[0].get("category", "geral") if probe_hits else "geral"
            lang_alvo = "cobol" if cat_auto in ("vault_cbs", "cobol_doc", "webdoc_cobol") else "python"
            rota_tag = f"auto({cat_auto})"
        else:
            lang_alvo = rota[0][0]
            rota_tag = " + ".join(f"{lg}({sc:.0f})" for lg, sc in rota if sc >= 30.0) or f"{lang_alvo}({rota[0][1]:.0f})"

        # Python segue o motor AST completo da v8/v9 (cofre local antes da auto-web da v9)
        if lang_alvo == "python" and not (len(rota) >= 2 and rota[1][1] >= 40.0):
            prev_auto_web = self.auto_web
            self.auto_web = False
            try:
                res = super().processar_pedido(prompt)
            finally:
                self.auto_web = prev_auto_web
            res.setdefault("rota", rota_tag)
            if res.get("tipo") == "ood":
                b = self.pv.buscar(prompt, lang="python", top_k=3, usar_web=self.auto_web)
                if b["hits"]:
                    top = b["hits"][0]
                    return {
                        "tipo": "conceito",
                        "texto": f"[COFRE PYTHON ISOLADO | rota: {rota_tag}]\nFonte: {top['key']} ({top['quantum_resonance']:.1f})\n\n{top['content'][:1400]}",
                        "score": top["quantum_resonance"],
                        "ms": round((time.perf_counter() - t0) * 1000, 2),
                        "rota": rota_tag,
                    }
                if self.auto_web:
                    res_w = self.aprender_na_web(prompt)
                    res_w.setdefault("rota", rota_tag)
                    return res_w
            return res

        # 1) Engrama O(1) filtrado pela linguagem eleita pelo Roteador Ressonante
        if quer_codigo:
            p_chave = self._normalizar_prompt(prompt)
            engrama, sim = self._buscar_engrama_similar(p_chave)
            if engrama is not None and engrama.get("linguagem") == lang_alvo:
                return {
                    "tipo": "codigo",
                    "codigo": engrama["codigo"],
                    "linguagem": lang_alvo,
                    "origem": f"Memoria Episodica O(1) ({engrama['origem']})",
                    "score": round(sim * 100.0, 1),
                    "ms": round((time.perf_counter() - t0) * 1000, 2),
                    "o1": True,
                    "rota": rota_tag,
                }

        # 2) Busca isolada no cofre v10 (category_filter + boosts + sinonimos no_vault)
        busca = self.pv.buscar(prompt, lang=lang_alvo, top_k=8, usar_web=self.auto_web)
        if quer_codigo:
            tentativas = 0
            for h in busca["hits"]:
                if tentativas >= 3:
                    break
                for raw_code in _extrair_candidatos_codigo(h.get("content", ""), lang_alvo):
                    if tentativas >= 3:
                        break
                    cand = _embrulhar_poliglota(raw_code, lang_alvo)
                    if lang_alvo in ("go", "rust", "java", "js", "ts", "php") and cand.count("{") != cand.count("}"):
                        continue
                    tentativas += 1
                    ok, _ = self._executar_em_sandbox_dinamico(cand, lang_alvo)
                    if ok:
                        self.pv.registrar_episodio_verificado(prompt, cand, lang_alvo)
                        self._consolidar_engrama(prompt, cand, h["key"], linguagem=lang_alvo)
                        return {
                            "tipo": "codigo",
                            "codigo": cand,
                            "linguagem": lang_alvo,
                            "origem": f"{h['key']} [rota: {rota_tag}]",
                            "score": h.get("quantum_resonance", 90.0),
                            "ms": round((time.perf_counter() - t0) * 1000, 2),
                            "rota": rota_tag,
                            "sinonimos_novos": busca["sinonimos_novos"],
                        }

            # 3) Se nao achou snippet executavel local e auto_web esta ON, pesquisa na web
            if self.auto_web and lang_alvo != "cobol":
                res_w = self.aprender_na_web_v10(prompt, lang_alvo, forcar_codigo=True)
                res_w.setdefault("rota", rota_tag)
                return res_w

        # 4) Se houver evidencia isolada (ex: copybook COBOL / doc TS/JS), devolve com transparencia
        if busca["hits"]:
            top = busca["hits"][0]
            syn_info = f"\nSinonimos aprendidos agora: {busca['sinonimos_novos']}" if busca["sinonimos_novos"] else ""
            return {
                "tipo": "conceito",
                "texto": (
                    f"[COFRE {lang_alvo.upper()} ISOLADO | rota: {rota_tag}]{syn_info}\n"
                    f"Fonte: {top['key']} (score {top['quantum_resonance']:.1f})\n\n"
                    f"{top['content'][:1600]}"
                ),
                "score": top["quantum_resonance"],
                "ms": round((time.perf_counter() - t0) * 1000, 2),
                "rota": rota_tag,
            }

        # 5) Sem evidencia local: web opcional ou resposta honesta (Zero-Alucinacao)
        if self.auto_web and lang_alvo != "cobol":
            res_w = self.aprender_na_web_v10(prompt, lang_alvo, forcar_codigo=quer_codigo)
            res_w.setdefault("rota", rota_tag)
            return res_w

        return {
            "tipo": "ood",
            "texto": f"Sem doc/snippet validado no cofre {lang_alvo.upper()} (rota: {rota_tag}).",
            "score": 0.0,
            "ms": round((time.perf_counter() - t0) * 1000, 2),
            "rota": rota_tag,
        }


def _rodar_selftest(chat: AssistenteMEASoberanoV10):
    print("=" * 95)
    print("SELFTEST PONTA A PONTA — CHAT MEA SOBERANO v10")
    print("=" * 95)
    print("\n1) Runtimes locais detectados:")
    for lg, bins in chat.runtimes.items():
        ok = all(v is not None for v in bins.values())
        print(f"   [{'OK  ' if ok else 'MISS'}] {lg:<7} -> {bins}")

    print("\n2) Smoke-test REAL do sandbox nos runtimes [OK]:")
    snips = [
        ("python", "print(2 + 2)"),
        ("js",     "console.log('js_ok', 2 + 2);"),
        ("ts",     "const x: number = 4;\nconsole.log('ts_ok', x);"),
        ("go",     'package main\nimport "fmt"\nfunc main() { fmt.Println("go_ok", 4) }'),
        ("rust",   'fn main() { println!("rust_ok {}", 2 + 2); }'),
        ("java",   'public class Main { public static void main(String[] args) { System.out.println("java_ok " + (2 + 2)); } }'),
        ("php",    '<?php echo "php_ok " . (2 + 2) . "\\n";'),
        ("sql",    "CREATE TABLE t(id INT, v TEXT); INSERT INTO t VALUES (1, 'sql_ok'); SELECT * FROM t;"),
    ]
    passou = 0
    for lg, code in snips:
        t0 = time.perf_counter()
        ok, out = chat._executar_em_sandbox_dinamico(code, lg)
        ms = (time.perf_counter() - t0) * 1000
        passou += int(ok)
        out1 = " | ".join(l.strip() for l in out.splitlines() if l.strip())[:55]
        print(f"   [{'PASS' if ok else 'FAIL'}] {lg:<7} ({ms:6.1f} ms) -> {out1}")
    print(f"   Placar sandbox: {passou}/{len(snips)}")

    print("\n3) Fluxo completo processar_pedido (offline, auto_web=False):")
    prev = chat.auto_web
    chat.auto_web = False
    for q in (
        "calcular juros conta",
        "exemplo javascript filtrar array",
        "exemplo typescript interface usuario",
        "fibonacci em go",
        "exemplo java hashmap iterar",
        "converter cobol para go",
    ):
        r = chat.processar_pedido(q)
        print(f"   Q='{q:<38}' | tipo={r['tipo']:<8} | rota={r.get('rota','-'):<22} | sc={r.get('score',0):5.1f} | {r['ms']:5.1f} ms")
    chat.auto_web = prev
    print("=" * 95)


def main():
    print("=" * 95)
    print("CHAT MEA SOBERANO v10 — ROTEADOR RESSONANTE + SNAPSHOT + SANDBOX 8 LINGUAGENS (ZERO-LLM)")
    print("=" * 95)
    t_boot = time.perf_counter()

    ia = HybridEdgeAI()
    pv = PolyglotVaultV10(ia=ia)
    info = pv.carregar_cofres(forcar_reindex=("--reindex" in sys.argv))
    print(f"PolyglotVault v10 ({info['modo']}): {info['blocos']} blocos em {info['ms']} ms")

    # Identidade apos load_snapshot (para nao ser sobrescrita)
    ia.ensinar("voce e mea, guardia quantica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligencia de borda fractal deterministica orientada a ast")

    base_qrag = None
    for cdir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        if (cdir / "meta_regras.json").exists():
            base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            base_qrag.load_snapshot(str(cdir))
            base_qrag.warmup()
            print(f"Q-RAG Reparo base: `{cdir}` carregado.")
            break

    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV10(ia, eqrag, pv)
    n_syn = sum(len(m) for m in pv.sinonimos.values())
    n_rt_ok = sum(1 for bins in chat.runtimes.values() if all(v is not None for v in bins.values()))
    print(f"Engramas: {len(chat.memoria_engramas)} | Sinonimos PT->EN: {n_syn} | Runtimes OK: {n_rt_ok}/{len(chat.runtimes)} | Auto-Web: ON")
    print(f"MEA v10 pronta em {(time.perf_counter() - t_boot) * 1000:.0f} ms!")

    if "--selftest" in sys.argv:
        _rodar_selftest(chat)
        return
    if "--migrar-banco" in sys.argv:
        chat.executar_migracao_vault_cbs()
        return

    print("Comandos v10: /rota <texto> | /buscar <texto> | /sinonimos | /runtimes | /reindex | /web on|off | /ajuda")
    print("-" * 95)

    contador = 1
    while True:
        try:
            pedido = input("\nVoce: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando sessao MEA v10.")
            break
        if not pedido:
            continue
        low = pedido.lower()
        if low in ("sair", "exit", "quit"):
            break
        if low in ("/ajuda", "/help", "ajuda"):
            print(_ajuda())
            print("  /rota <texto>       -> Mostra as linguagens eleitas pelo Roteador Ressonante (top-2)")
            print("  /buscar <texto>     -> Busca isolada no cofre (category_filter + sinonimos no_vault)")
            print("  /sinonimos          -> Lista sinonimos PT->EN auto-aprendidos em cache")
            print("  /runtimes           -> Mostra compiladores/runtimes locais [OK] vs [MISS]")
            print("  /reindex            -> Reindexa cofres e atualiza o snapshot")
            print("  /compor <lang> <q>  -> Minera blocos do cofre, compoe programa e aprende reparos no EpisodicQRAG")
            print("  /transmutar <py|go|js|rust> <arquivo.py> -> Transmuta codigo Python para outra linguagem e valida no sandbox")
            print("  /criar_app <spec>   -> Gera app completa (DB+Auth+API+Front TS+5 gates): /criar_app [go|node|php|java|rust|python] app ...")
            print("  /pesquisar <tema>   -> Pesquisa na web, valida no sandbox e indexa")
            print("  /web on|off         -> Liga/desliga auto-pesquisa web")
            continue
        if low == "/web on":
            chat.auto_web = True
            print("[+] Auto-Pesquisa Web ATIVADA.")
            continue
        if low == "/web off":
            chat.auto_web = False
            print("[-] Auto-Pesquisa Web DESATIVADA (modo 100% offline).")
            continue
        if low == "/runtimes":
            for lg, bins in chat.runtimes.items():
                ok = all(v is not None for v in bins.values())
                print(f"  [{'OK  ' if ok else 'MISS'}] {lg:<7} -> {bins}")
            continue
        if low == "/sinonimos":
            for lg, mapa in sorted(pv.sinonimos.items()):
                if mapa:
                    print(f"  [{lg}] {mapa}")
            continue
        if low.startswith("/criar_app "):
            spec_raw = pedido[11:].strip()
            try:
                if spec_raw.endswith(".json") and Path(spec_raw).exists():
                    import json as _json
                    ir = _json.loads(Path(spec_raw).read_text(encoding="utf-8"))
                else:
                    partes = spec_raw.split(None, 1)
                    bk = partes[0].lower() if partes and partes[0].lower() in ("python", "go", "node", "js", "php", "java", "rust") else None
                    prompt_app = partes[1] if bk and len(partes) > 1 else spec_raw
                    if bk == "js":
                        bk = "node"
                    ir = parse_prompt_to_ir(prompt_app, backend_override=bk)
                res_app = construir_app_zero_llm(ir)
                print(f"\n[APP BUILDER] {res_app['app']} -> {'CERTIFICADO' if res_app['ok'] else 'FALHOU'} ({res_app['ms']} ms)")
                for gn, go_ok, gd in res_app["gates"]:
                    print(f"  [{'PASS' if go_ok else 'FAIL'}] {gn:<42} {gd if not go_ok else ''}")
                if res_app["ok"]:
                    print(f"  Pasta: {res_app['destino']} ({len(res_app['e2e_logs'])} checks E2E OK)")
            except Exception as ex:
                print(f"[ERRO /criar_app]: {ex}")
            continue
        if low == "/compor" or low.startswith("/compor "):
            resto = pedido[8:].strip().split(None, 1)
            if len(resto) < 2:
                print("Uso: /compor <go|rust|java|ts|js> <subtema1 e subtema2>")
                continue
            lg_c, q_c = resto[0].lower(), resto[1]
            if chat.learner is None:
                chat.learner = MEAPolyglotLearnerV10()
                chat.learner.minerar_cofres(forcar=False)
            if lg_c == "java":
                df = DataflowComposerJava(chat.learner.blocks_by_id)
                rc = df.compor_e_executar(q_c)
                if rc.get("ok"):
                    print(f"\n[FLUXO DE DADOS JAVA (A -> B -> C)] ok=True ({rc.get('ms')} ms)")
                    print(f"Cadeia: {' -> '.join(rc.get('cadeia', []))}")
                    print(f"Blocos: {rc.get('blocos', [])}")
                    print(rc['codigo'][:1200])
                    print("[SAIDA]:\n" + rc.get("saida", ""))
                    continue
            rc = chat.learner.compor_blocos(q_c, lg_c)
            print(f"\n[COMPOSITOR AUTONOMO {lg_c.upper()}] ok={rc.get('ok')} ({rc.get('ms')} ms) | blocos={rc.get('blocos_usados')} | reparos={rc.get('regras_reparo')} | episodic_hits={rc.get('episodic_hits')}")
            if not rc.get("ok") and rc.get("erro"):
                print("[ERRO]:", rc["erro"])
            if rc.get("codigo"):
                print(rc["codigo"][:1200])
            if rc.get("saida"):
                print("[SAIDA]:", rc["saida"][:500])
            continue
        if low.startswith("/transmutar "):
            args = pedido[12:].strip().split(None, 1)
            if len(args) < 2:
                print("Uso: /transmutar <go|js|rust> <arquivo.py ou codigo python>")
                continue
            alvo_lg, origem_arg = args[0].lower(), args[1]
            if alvo_lg not in ("go", "js", "rust"):
                print("Linguagens alvo suportadas para transmutacao direta: go, js, rust")
                continue
            
            caminho_arq = Path(origem_arg)
            try:
                eh_arquivo = caminho_arq.is_file()
            except OSError:
                eh_arquivo = False
            codigo_py = caminho_arq.read_text(encoding="utf-8-sig") if eh_arquivo else origem_arg
            
            try:
                if alvo_lg == "go":
                    c_trans = TransmutadorUniversalMEA.python_para_go(codigo_py)
                elif alvo_lg == "js":
                    c_trans = TransmutadorUniversalMEA.python_para_js(codigo_py)
                elif alvo_lg == "rust":
                    c_trans = TransmutadorUniversalMEA.python_para_rust(codigo_py)
                else:
                    c_trans = ""
                
                if not c_trans:
                    print("[-] Transmutacao falhou: nenhuma funcao Python valida encontrada no codigo.")
                    continue
                
                print(f"\n[TRANSMUTACAO PY -> {alvo_lg.upper()}]:")
                print(c_trans)
                
                ok_tr, out_tr = chat._executar_em_sandbox_dinamico(c_trans, alvo_lg)
                print(f"[EXECUCAO SANDBOX {alvo_lg.upper()}]: {'PASSOU (CERTIFICADO)' if ok_tr else 'FALHOU'}")
                if out_tr:
                    print("Saida:", out_tr)
                
                if ok_tr:
                    arq_saida = chat.pasta_saida / f"transmutado_{alvo_lg}_{int(time.time())}.{ {'go':'go','js':'js','rust':'rs'}[alvo_lg] }"
                    arq_saida.write_text(c_trans, encoding="utf-8")
                    chat._consolidar_engrama(f"transmutar python para {alvo_lg}", c_trans, f"TransmutadorUniversal ({caminho_arq.name if caminho_arq.exists() else 'snippet'})", linguagem=alvo_lg)
                    print(f"[+] Salvo em: {arq_saida} e consolidado na memoria O(1)!")
            except Exception as ex:
                print(f"[ERRO /transmutar]: {ex}")
            continue
        if low == "/reindex":
            inf = pv.carregar_cofres(forcar_reindex=True)
            print(f"[+] Reindexado: {inf['blocos']} blocos em {inf['ms']} ms | Categorias: {inf['categorias']}")
            continue
        if low.startswith("/rota "):
            print("  Rota:", pv.rotear_linguagem(pedido[6:].strip(), top_k=3))
            continue
        if low.startswith("/buscar "):
            b = pv.buscar(pedido[8:].strip(), top_k=3, usar_web=chat.auto_web)
            print(f"  Rota: {b['rota']} | Q_exp: {b['query_expandida']} | {b['ms']} ms")
            if b["sinonimos_novos"]:
                print(f"  Novos sinonimos: {b['sinonimos_novos']}")
            for h in b["hits"]:
                print(f"    - {h['key']} ({h['quantum_resonance']:.1f}) [{h.get('category','')}]")
            continue
        if low == "/cerebro":
            chat.executar_comando_cerebro()
            print(f"  Docs Web (webDoc/): {len(list(chat.webdoc_dir.glob('*.txt')))} | Sinonimos PT->EN: {sum(len(m) for m in pv.sinonimos.values())}")
            continue
        if low == "/memorias":
            print(f"Engramas: {len(chat.memoria_engramas)} | WebDocs: {len(list(chat.webdoc_dir.glob('*.txt')))} | Sinonimos: {sum(len(m) for m in pv.sinonimos.values())}")
            continue
        if low == "/migrar_banco":
            chat.executar_migracao_vault_cbs()
            continue
        if low.startswith("/pesquisar "):
            q_w = pedido[11:].strip()
            lg_w = pv.rotear_linguagem(q_w, top_k=1)
            res = chat.aprender_na_web_v10(q_w, lg_w[0][0] if lg_w else "python", forcar_codigo=True)
        elif low.startswith("/aprender "):
            chat.executar_comando_aprender(pedido[9:].strip())
            continue
        elif low.startswith("/reparar"):
            partes = pedido[8:].strip().split()
            res = chat.processar_reparo("", args_extra=partes) if len(partes) >= 2 else chat.processar_reparo(_ler_bloco_multilinha())
        elif low.startswith("/ler"):
            arg = pedido[4:].strip()
            print(analisar_codigo_ast(Path(arg).read_text(encoding="utf-8-sig"), titulo=arg) if (arg and Path(arg).exists()) else analisar_codigo_ast(_ler_bloco_multilinha(), titulo="snippet"))
            continue
        elif low.startswith("/otimizar"):
            _executar_otimizacao_qubo(pedido[9:])
            continue
        elif low.startswith("/arc"):
            chat.executar_comando_arc(pedido[4:].strip())
            continue
        elif low.startswith("/exportar_lib"):
            chat.executar_comando_exportar_lib(pedido[13:].strip())
            continue
        else:
            res = chat.processar_pedido(pedido)

        if res["tipo"] == "reparo":
            r = res["res"]
            print(f"\nMEA v10 [AUTO-REPARO {r['tipo']}] ({r['ms']} ms):")
            print(res["codigo"])
        elif res["tipo"] == "codigo":
            lang_res = res.get("linguagem", "python")
            ext = _EXT_MAP.get(lang_res, ".txt")
            tag_o1 = " [ENGRAMA O(1)]" if res.get("o1") else ""
            print(f"\nMEA v10 ({res['ms']} ms | Q-RAG: {res['score']:.1f}% | {lang_res.upper()}){tag_o1} [{res.get('origem','')}]:")
            print(res["codigo"])
            nome_arq = chat.pasta_saida / f"script_mea_v10_{contador:02d}{ext}"
            nome_arq.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"\nSalvo em: {nome_arq}\n[EXECUCAO SANDBOX {lang_res.upper()}]:")
            ok_r, out_r = chat._executar_em_sandbox_dinamico(res["codigo"], lang_res)
            print(out_r if out_r else f"[{'PASSOU' if ok_r else 'FALHOU'}]")
        else:
            print(f"\nMEA v10 ({res['ms']} ms | Score: {res['score']:.1f}%):\n{res['texto']}")
        print("-" * 95)


if __name__ == "__main__":
    main()
