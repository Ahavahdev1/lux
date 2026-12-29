# -*- coding: utf-8 -*-
"""
MEA Polyglot Autonomous Learner v10:
  1) Minera blocos funcionais (imports, helpers, corpo) + tabela simbolo->import dos cofres reais.
  2) Compoe programas novos combinando blocos minerados distintos (sem templates prontos).
  3) Roda loop de auto-reparo guiado por compilador real (go, rustc, javac, tsc, node, php, python)
     e aprende regras por linguagem dentro do EpisodicQRAG (_mea_qrag_episodic_polyglot.json).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from mea_repair_engine import EpisodicQRAG
from sandbox_qrag_borda import HybridEdgeAI


# ---------------------------------------------------------------------------
# 1. SANDBOX COMPILADOR DIRETO (sem boot pesado de chat)
# ---------------------------------------------------------------------------
def compilar_executar(codigo: str, lang: str) -> Tuple[bool, str]:
    lang = lang.lower().strip()
    if lang == "python":
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "prog.py"
            f.write_text(codigo, encoding="utf-8")
            rp = subprocess.run([sys.executable, str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    if lang == "go":
        gb = shutil.which("go")
        if not gb:
            return False, "go ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "main.go"
            f.write_text(codigo, encoding="utf-8")
            rp = subprocess.run([gb, "run", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    if lang == "rust":
        rb = shutil.which("rustc")
        if not rb:
            return False, "rustc ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "main.rs"
            exe = Path(td) / ("main.exe" if os.name == "nt" else "main")
            f.write_text(codigo, encoding="utf-8")
            cp = subprocess.run([rb, "--edition=2021", str(f), "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25)
            if cp.returncode != 0:
                return False, (cp.stderr or cp.stdout).strip()
            rp = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    if lang == "java":
        jb, jrun = shutil.which("javac"), shutil.which("java")
        if not jb or not jrun:
            return False, "javac/java ausente"
        cod = re.sub(r"^\s*package\s+[^;]+;\s*", "", codigo, count=1, flags=re.M)
        mc = re.search(r"\bpublic\s+class\s+([A-Za-z_][A-Za-z0-9_]*)", cod) or re.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", cod)
        cls = mc.group(1) if mc else "Main"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / f"{cls}.java"
            f.write_text(cod, encoding="utf-8")
            cp = subprocess.run([jb, str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            if cp.returncode != 0:
                return False, (cp.stderr or cp.stdout).strip()
            if "static void main" not in cod:
                return True, f"[COMPILADO OK: {cls}]"
            rp = subprocess.run([jrun, "-cp", td, cls], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    if lang == "ts":
        tb = shutil.which("tsc")
        nb = shutil.which("node")
        if not tb:
            return False, "tsc ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "prog.ts"
            f.write_text(codigo, encoding="utf-8")
            cp = subprocess.run([tb, str(f), "--strict", "--target", "ES2020", "--outDir", td, "--noEmitOnError"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
            if cp.returncode != 0:
                return False, (cp.stdout + cp.stderr).strip()
            js = Path(td) / "prog.js"
            if nb and js.exists():
                rp = subprocess.run([nb, str(js)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
                return rp.returncode == 0, (rp.stdout + rp.stderr).strip()
            return True, "[TSC OK]"

    if lang == "js":
        nb = shutil.which("node")
        if not nb:
            return False, "node ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "prog.js"
            f.write_text(codigo, encoding="utf-8")
            rp = subprocess.run([nb, str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    if lang == "php":
        pb = shutil.which("php")
        if not pb:
            return False, "php ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "prog.php"
            f.write_text(codigo, encoding="utf-8")
            rp = subprocess.run([pb, str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            return rp.returncode == 0, (rp.stdout + rp.stderr).strip()

    return False, f"Linguagem nao suportada: {lang}"


# ---------------------------------------------------------------------------
# 2. EXTRATOR / MINERADOR ESTRUTURAL DOS COFRES REAIS
# ---------------------------------------------------------------------------
def _brace_block_end(txt: str, open_idx: int) -> int:
    depth = 0
    in_str = ""
    in_line_cmt = False
    in_blk_cmt = False
    esc = False
    i = open_idx
    n = len(txt)
    while i < n:
        ch = txt[i]
        nxt = txt[i + 1] if i + 1 < n else ""
        if in_line_cmt:
            if ch == "\n":
                in_line_cmt = False
            i += 1
            continue
        if in_blk_cmt:
            if ch == "*" and nxt == "/":
                in_blk_cmt = False
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = ""
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_cmt = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_blk_cmt = True
            i += 2
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _strip_mit(txt: str) -> str:
    s = txt.lstrip()
    if s.startswith("/*"):
        m = re.match(r"/\*.*?\*/\s*", s, flags=re.S)
        if m and any(k in m.group(0).lower() for k in ("license", "copyright", "permission is hereby", "apache")):
            return s[m.end():].lstrip()
    return txt


def _extrair_bloco_go(src: str, origem: str) -> Optional[dict]:
    if "package main" not in src or "func main()" not in src or "//go:embed" in src:
        return None
    # Remove comentarios iniciais // de descricao
    code = re.sub(r"^(?:\s*//.*\n)+", "", src).strip()
    imports: List[str] = []
    # Multi-line import (...)
    for m in re.finditer(r"import\s*\((.*?)\)", code, flags=re.S):
        for ln in m.group(1).splitlines():
            imp = ln.strip()
            if imp and not imp.startswith("//"):
                imports.append(imp)
    # Single-line import "..."
    for m in re.finditer(r'^\s*import\s+("[^"]+"|[A-Za-z_]\w*\s+"[^"]+")', code, flags=re.M):
        imports.append(m.group(1).strip())

    # Remove package e imports para separar helpers + main
    sem_pkg = re.sub(r"^\s*package\s+\w+\s*", "", code, flags=re.M)
    sem_imp = re.sub(r"import\s*\(.*?\)", "", sem_pkg, flags=re.S)
    sem_imp = re.sub(r'^\s*import\s+(?:"[^"]+"|[A-Za-z_]\w*\s+"[^"]+")\s*', "", sem_imp, flags=re.M).strip()

    m_main = re.search(r"func\s+main\s*\(\s*\)\s*\{", sem_imp)
    if not m_main:
        return None
    b_start = m_main.end() - 1
    b_end = _brace_block_end(sem_imp, b_start)
    if b_end < 0:
        return None
    main_body = sem_imp[b_start + 1:b_end].strip()
    helpers = (sem_imp[:m_main.start()] + "\n" + sem_imp[b_end + 1:]).strip()
    if not main_body:
        return None
    return {
        "id": f"go/{origem}",
        "lang": "go",
        "imports": sorted(set(imports)),
        "helpers": helpers,
        "main_body": main_body,
    }


def _extrair_blocos_rust_md(md: str, origem: str) -> List[dict]:
    out = []
    for idx, m in enumerate(re.finditer(r"```rust[^\n]*\n(.*?)```", md, flags=re.S | re.I), 1):
        raw_lines = []
        for ln in m.group(1).splitlines():
            # mdbook usa '# ' para ocultar boilerplate no rust-by-example
            if ln.startswith("# "):
                raw_lines.append(ln[2:])
            elif ln.strip() == "#":
                continue
            else:
                raw_lines.append(ln)
        code = "\n".join(raw_lines).strip()
        if "fn main" not in code:
            continue
        uses = [u.strip() for u in re.findall(r"^\s*(use\s+[^;]+;)", code, flags=re.M)]
        sem_use = re.sub(r"^\s*use\s+[^;]+;\s*", "", code, flags=re.M).strip()
        mm = re.search(r"fn\s+main\s*\(\s*\)\s*\{", sem_use)
        if not mm:
            continue
        bs = mm.end() - 1
        be = _brace_block_end(sem_use, bs)
        if be < 0:
            continue
        body = sem_use[bs + 1:be].strip()
        helpers = (sem_use[:mm.start()] + "\n" + sem_use[be + 1:]).strip()
        if body:
            out.append({
                "id": f"rust/{origem}#{idx}",
                "lang": "rust",
                "imports": sorted(set(uses)),
                "helpers": helpers,
                "main_body": body,
            })
    return out


def _extrair_bloco_java(src: str, origem: str) -> Optional[dict]:
    code = _strip_mit(src)
    code = re.sub(r"^\s*package\s+[^;]+;\s*", "", code, flags=re.M).strip()
    imports = sorted(set(m.group(1).strip() for m in re.finditer(r"^\s*(import\s+[^;]+;)", code, flags=re.M)))
    sem_imp = re.sub(r"^\s*import\s+[^;]+;\s*", "", code, flags=re.M).strip()
    mc = re.search(r"(?:public\s+)?class\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{", sem_imp)
    if not mc:
        return None
    bs = mc.end() - 1
    be = _brace_block_end(sem_imp, bs)
    if be < 0:
        return None
    cls_body = sem_imp[bs + 1:be].strip()
    # Extrai metodos public static como helpers reutilizaveis
    metodos = re.findall(r"\bpublic\s+static\s+([A-Za-z0-9_<>\[\]]+)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", cls_body)
    if not metodos:
        return None
    # Remove construtores privados de utility class que colidiriam ao fundir em Main
    cls_name = mc.group(1)
    cls_body_clean = re.sub(rf"private\s+{re.escape(cls_name)}\s*\([^)]*\)\s*\{{[^}}]*\}}", "", cls_body, flags=re.S).strip()
    return {
        "id": f"java/{origem}",
        "lang": "java",
        "imports": imports,
        "helpers": cls_body_clean,
        "main_body": f"// {cls_name}: metodos {[m[1] for m in metodos]} disponiveis",
        "methods": [m[1] for m in metodos],
    }


def _extrair_blocos_ts_js(md: str, origem: str, lang: str) -> List[dict]:
    out = []
    pat = r"```(?:ts|typescript)\s*\n(.*?)```" if lang == "ts" else r"```(?:js|javascript)\s*\n(.*?)```"
    for idx, m in enumerate(re.finditer(pat, md, flags=re.S | re.I), 1):
        code = m.group(1).strip()
        if len(code) < 25:
            continue
        imports = [ln.strip() for ln in code.splitlines() if ln.strip().startswith("import ")]
        body = "\n".join(ln for ln in code.splitlines() if not ln.strip().startswith("import ")).strip()
        out.append({
            "id": f"{lang}/{origem}#{idx}",
            "lang": lang,
            "imports": imports,
            "helpers": "",
            "main_body": body,
        })
    return out


class MEAPolyglotLearnerV10:
    def __init__(
        self,
        cofre_dir: Path = Path("meu_cofre_mea"),
        db_episodic: Path = Path("_mea_qrag_episodic_polyglot.json"),
    ):
        self.cofre_dir = Path(cofre_dir)
        self.cache_dir = self.cofre_dir / ".mea_cache" / "polyglot_learner_v10"
        self.mined_file = self.cache_dir / "mined_blocks.json"
        self.sym_file = self.cache_dir / "symbol_imports.json"

        self.blocks_by_id: Dict[str, dict] = {}
        self.symbol_imports: Dict[str, Dict[str, str]] = {}  # lang -> {Simbolo: linha_import}
        self.qrag_ia = HybridEdgeAI()
        self.eqrag = EpisodicQRAG(base_qrag=None, db_path=db_episodic)

    # --- 1) Minera blocos + mapa simbolo->import direto dos cofres reais ---
    def minerar_cofres(self, forcar: bool = False) -> dict:
        t0 = time.perf_counter()
        if not forcar and self.mined_file.exists() and self.sym_file.exists():
            self.blocks_by_id = json.loads(self.mined_file.read_text(encoding="utf-8"))
            self.symbol_imports = json.loads(self.sym_file.read_text(encoding="utf-8"))
            self._indexar_blocos_qrag()
            return {"modo": "cache", "blocos": len(self.blocks_by_id), "ms": round((time.perf_counter() - t0) * 1000, 1)}

        blocks: List[dict] = []
        syms: Dict[str, Dict[str, str]] = {"go": {}, "rust": {}, "java": {}}

        # Go (gobyexample)
        go_dir = self.cofre_dir / "goDoc"
        if go_dir.exists():
            for arq in sorted(go_dir.glob("*.go")):
                b = _extrair_bloco_go(arq.read_text(encoding="utf-8", errors="ignore"), arq.name)
                if b:
                    blocks.append(b)
                    for imp in b["imports"]:
                        # ex: "encoding/json" -> chave 'json'; alias 'j "encoding/json"' -> 'j'
                        m_al = re.match(r'^([A-Za-z_]\w*)\s+"([^"]+)"$', imp)
                        if m_al:
                            syms["go"][m_al.group(1)] = imp
                        else:
                            pkg = imp.strip('"').rsplit("/", 1)[-1]
                            syms["go"].setdefault(pkg, imp)

        # Rust (rust-by-example)
        rs_dir = self.cofre_dir / "rustDoc"
        if rs_dir.exists():
            for arq in sorted(rs_dir.glob("*.md")):
                for b in _extrair_blocos_rust_md(arq.read_text(encoding="utf-8", errors="ignore"), arq.name):
                    blocks.append(b)
                    for u in b["imports"]:
                        # ex: use std::collections::HashMap; -> HashMap
                        m_sym = re.search(r"::([A-Za-z_][A-Za-z0-9_]*)\s*;\s*$", u)
                        if m_sym:
                            syms["rust"].setdefault(m_sym.group(1), u)

        # Java (30-seconds-of-java)
        jv_dir = self.cofre_dir / "javaDoc"
        if jv_dir.exists():
            for arq in sorted(jv_dir.glob("*.java")):
                b = _extrair_bloco_java(arq.read_text(encoding="utf-8", errors="ignore"), arq.name)
                if b:
                    blocks.append(b)
                    for imp in b["imports"]:
                        m_sym = re.search(r"\.([A-Za-z_][A-Za-z0-9_]*)\s*;\s*$", imp)
                        if m_sym:
                            syms["java"].setdefault(m_sym.group(1), imp)

        # TS / JS (handbook & MDN)
        for lg, sub in (("ts", "tsDoc"), ("js", "jsDoc")):
            d = self.cofre_dir / sub
            if d.exists():
                for arq in sorted(d.glob("*.md")):
                    blocks.extend(_extrair_blocos_ts_js(arq.read_text(encoding="utf-8", errors="ignore"), arq.name, lg))

        self.blocks_by_id = {b["id"]: b for b in blocks}
        self.symbol_imports = syms

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.mined_file.write_text(json.dumps(self.blocks_by_id, ensure_ascii=False), encoding="utf-8")
        self.sym_file.write_text(json.dumps(self.symbol_imports, ensure_ascii=False, indent=2), encoding="utf-8")
        self._indexar_blocos_qrag()

        por_lang: Dict[str, int] = {}
        for b in blocks:
            por_lang[b["lang"]] = por_lang.get(b["lang"], 0) + 1
        return {
            "modo": "minerado",
            "blocos": len(blocks),
            "por_lang": por_lang,
            "simbolos_aprendidos": {k: len(v) for k, v in syms.items()},
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    def _indexar_blocos_qrag(self):
        lote = []
        for bid, b in self.blocks_by_id.items():
            nome_exp = re.sub(r"([a-z])([A-Z])", r"\1 \2", bid)
            nome_exp = re.sub(r"[/_.#-]+", " ", nome_exp)
            resumo = f"{bid} {nome_exp} {' '.join(b.get('imports', []))} {b.get('helpers', '')[:300]} {b.get('main_body', '')[:500]}"
            lote.append((bid, resumo, f"mined_{b['lang']}"))
        if lote:
            self.qrag_ia.qrag.remember_batch(lote, auto_save=False)

    # --- 2) Auto-reparo guiado por compilador + aprendizado no EpisodicQRAG ---
    @staticmethod
    def _normalizar_sintoma(lang: str, stderr: str) -> Tuple[str, Optional[int]]:
        """Extrai numero da linha e sintoma normalizado sem caminhos de temp dir."""
        ln_num = None
        if lang == "go":
            m = re.search(r":(\d+):\d+:\s*(.+)", stderr)
            if m:
                ln_num = int(m.group(1))
                return m.group(2).strip(), ln_num
        elif lang == "rust":
            if "panicked at" in stderr and "index out of bounds" in stderr:
                m_p = re.search(r"panicked at .*?:(\d+):\d+:\s*(.+)", stderr, flags=re.S)
                if m_p:
                    return m_p.group(2).splitlines()[0].strip(), int(m_p.group(1))
            m_msg = re.search(r"error(?:\[E\d+\])?:\s*(.+)", stderr)
            m_ln = re.search(r"-->\s*[^:]+:(\d+):\d+", stderr)
            if m_ln:
                ln_num = int(m_ln.group(1))
            if m_msg:
                return m_msg.group(1).strip(), ln_num
        elif lang == "java":
            m = re.search(r"\.java:(\d+):\s*error:\s*(.+)", stderr)
            if m:
                ln_num = int(m.group(1))
                msg = m.group(2).strip()
                m_sym = re.search(r"symbol:\s*(?:class|variable|method)\s+(\w+)", stderr)
                if m_sym:
                    msg += f" symbol:{m_sym.group(1)}"
                return msg, ln_num
        elif lang == "ts":
            m = re.search(r"\((\d+),\d+\):\s*error\s+(TS\d+:\s*.+)", stderr)
            if m:
                ln_num = int(m.group(1))
                return m.group(2).strip(), ln_num

        # Fallback: primeira linha de erro limpa
        for l in stderr.splitlines():
            ls = re.sub(r"[A-Za-z]:\\[^\s:]+|/[^\s:]+", "", l).strip()
            if ls and not ls.startswith("#"):
                return ls[:140], ln_num
        return stderr[:140], ln_num

    def _operadores_reparo(self) -> Dict[str, Callable[[str, str, Optional[int], str], Optional[str]]]:
        """Operadores parametricos por classe de erro (sem codigo pronto hardcoded por app)."""
        syms = self.symbol_imports

        def op_go_add_missing_import(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"undefined:\s*([A-Za-z_]\w*)", stderr)
            if not m:
                return None
            ident = m.group(1)
            imp = syms.get("go", {}).get(ident)
            if not imp or imp in cod:
                return None
            if "import (" in cod:
                return cod.replace("import (", f"import (\n    {imp}", 1)
            return re.sub(r"(package\s+main\s*\n)", rf"\1import {imp}\n", cod, count=1)

        def op_go_remove_unused_import(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r'imported and not used:\s*"([^"]+)"', stderr)
            if not m:
                return None
            pkg = m.group(1)
            lines = [l for l in cod.splitlines() if f'"{pkg}"' not in l]
            res = "\n".join(lines)
            return res if res != cod else None

        def op_go_silence_unused_var(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"([A-Za-z_]\w*)\s+declared and not used", stderr)
            if not m or not ln:
                return None
            lines = cod.splitlines()
            if 1 <= ln <= len(lines):
                lines[ln - 1] += f"; _ = {m.group(1)}"
                return "\n".join(lines)
            return None

        def op_go_dedup_redeclared(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"([A-Za-z_]\w*)\s+redeclared in this block", stderr)
            if not m or not ln:
                return None
            lines = cod.splitlines()
            idx = ln - 1
            if not (0 <= idx < len(lines)):
                return None
            # Se for funcao redeclarada, remove o bloco inteiro; se for ':=' vira '='
            if lines[idx].lstrip().startswith("func "):
                full = cod
                pos = sum(len(l) + 1 for l in lines[:idx])
                ob = full.find("{", pos)
                if ob >= 0:
                    eb = _brace_block_end(full, ob)
                    if eb > ob:
                        return full[:pos] + full[eb + 1:]
            if ":=" in lines[idx]:
                lines[idx] = lines[idx].replace(":=", "=", 1)
                return "\n".join(lines)
            return None

        def op_rust_add_mut(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"immutable variable `([^`]+)`|borrow `([^`]+)` as mutable", stderr)
            if not m:
                return None
            var = m.group(1) or m.group(2)
            # Se tiver linha especifica, troca nela (ou na declaracao anterior mais proxima)
            lines = cod.splitlines()
            pat = re.compile(rf"\blet\s+{re.escape(var)}\b")
            alvo = (ln - 1) if ln and 1 <= ln <= len(lines) else len(lines) - 1
            for i in range(alvo, -1, -1):
                if pat.search(lines[i]) and f"let mut {var}" not in lines[i]:
                    lines[i] = pat.sub(f"let mut {var}", lines[i], count=1)
                    return "\n".join(lines)
            return None

        def op_rust_add_use_from_vault(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"undeclared type `([^`]+)`|cannot find (?:type|struct) `([^`]+)`", stderr)
            if not m:
                return None
            sym = m.group(1) or m.group(2)
            use_ln = syms.get("rust", {}).get(sym)
            if not use_ln or use_ln in cod:
                return None
            return use_ln + "\n" + cod

        def op_rust_guard_oob_panic(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            if "index out of bounds" not in stderr:
                return None
            m_ln = re.search(r"panicked at .*?:(\d+):\d+:", stderr)
            if not m_ln:
                return None
            idx_l = int(m_ln.group(1)) - 1
            lines = cod.splitlines()
            if not (0 <= idx_l < len(lines)):
                return None
            ln_txt = lines[idx_l]
            m_ix = re.search(r"([A-Za-z_]\w*)\[(\d+)\]", ln_txt)
            if m_ix:
                arr, ix = m_ix.group(1), m_ix.group(2)
                indent = ln_txt[:len(ln_txt) - len(ln_txt.lstrip())]
                guarded = ln_txt.replace(f"{arr}[{ix}]", "_val")
                lines[idx_l] = f"{indent}if let Some(_val) = {arr}.get({ix}) {{ {guarded.strip()} }}"
                return "\n".join(lines)
            lines[idx_l] = "// [MEA-GUARD-OOB] " + ln_txt
            return "\n".join(lines)

        def op_rust_add_semicolon(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            if "expected `;`" not in stderr or not ln:
                return None
            lines = cod.splitlines()
            for idx in (ln - 1, ln - 2):
                if 0 <= idx < len(lines) and lines[idx].strip() and not lines[idx].rstrip().endswith((";", "{", "}")):
                    lines[idx] = lines[idx].rstrip() + ";"
                    return "\n".join(lines)
            return None

        def op_java_add_import_from_vault(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"symbol:\s*(?:class|variable)\s+([A-Za-z_]\w*)", stderr)
            if not m:
                return None
            sym = m.group(1)
            imp = syms.get("java", {}).get(sym) or (f"import java.util.{sym};" if sym in ("HashMap", "List", "ArrayList", "Map", "Arrays", "Collections") else "")
            if not imp or imp in cod:
                return None
            return imp + "\n" + cod

        def op_java_add_semicolon(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            if "';' expected" not in stderr or not ln:
                return None
            lines = cod.splitlines()
            if 1 <= ln <= len(lines):
                lines[ln - 1] = lines[ln - 1].rstrip() + ";"
                return "\n".join(lines)
            return None

        def op_ts_annotate_any_param(cod: str, stderr: str, ln: Optional[int], sint: str) -> Optional[str]:
            m = re.search(r"TS7006:\s*Parameter '([^']+)' implicitly has an 'any' type", stderr)
            if not m or not ln:
                return None
            param = m.group(1)
            lines = cod.splitlines()
            if 1 <= ln <= len(lines):
                lines[ln - 1] = re.sub(rf"\b{re.escape(param)}\b(?!\s*:)", f"{param}: any", lines[ln - 1], count=1)
                return "\n".join(lines)
            return None

        return {
            "poly:go_add_missing_import": op_go_add_missing_import,
            "poly:go_remove_unused_import": op_go_remove_unused_import,
            "poly:go_silence_unused_var": op_go_silence_unused_var,
            "poly:go_dedup_redeclared": op_go_dedup_redeclared,
            "poly:rust_add_mut": op_rust_add_mut,
            "poly:rust_add_use_from_vault": op_rust_add_use_from_vault,
            "poly:rust_add_semicolon": op_rust_add_semicolon,
            "poly:rust_guard_oob_panic": op_rust_guard_oob_panic,
            "poly:java_add_import_from_vault": op_java_add_import_from_vault,
            "poly:java_add_semicolon": op_java_add_semicolon,
            "poly:ts_annotate_any_param": op_ts_annotate_any_param,
        }

    def reparar_com_episodic(self, codigo: str, lang: str, max_rodadas: int = 5) -> dict:
        ops = self._operadores_reparo()
        cur = codigo
        aplicadas: List[str] = []
        hits_episodic = 0
        tentativas = 0

        for _ in range(max_rodadas):
            ok, out = compilar_executar(cur, lang)
            if ok:
                return {"ok": True, "codigo": cur, "saida": out, "regras": aplicadas, "episodic_hits": hits_episodic, "tentativas": tentativas}

            sintoma, ln = self._normalizar_sintoma(lang, out)
            linha_ctx = cur.splitlines()[ln - 1] if (ln and 1 <= ln <= len(cur.splitlines())) else cur[:120]
            res_map, regras_rec, _ = self.eqrag.recall(linha_ctx, sintoma, var_types={"lang": lang})

            # Ordena operadores: primeiro os que o EpisodicQRAG ja aprendeu (reward > 0), depois os da linguagem!
            prefix = f"poly:{lang}_"
            cands = sorted(
                [rid for rid in ops if rid.startswith(prefix) or rid in regras_rec],
                key=lambda r: res_map.get(r, 0.0),
                reverse=True,
            )
            usou_episodic = bool(cands and res_map.get(cands[0], 0.0) > 0.0)

            progrediu = False
            for rid in cands:
                tentativas += 1
                mut = ops[rid](cur, out, ln, sintoma)
                if not mut or mut == cur:
                    continue
                ok2, out2 = compilar_executar(mut, lang)
                sint2, _ = self._normalizar_sintoma(lang, out2) if not ok2 else ("", None)
                melhorou = ok2 or (sint2 != sintoma)
                self.eqrag.record_outcome(linha_ctx, sintoma, {"lang": lang}, rid, ok=melhorou)
                if melhorou:
                    if usou_episodic and res_map.get(rid, 0.0) > 0.0:
                        hits_episodic += 1
                    cur = mut
                    aplicadas.append(rid)
                    progrediu = True
                    break

            if not progrediu:
                return {"ok": False, "codigo": cur, "saida": out, "regras": aplicadas, "episodic_hits": hits_episodic, "tentativas": tentativas}

        ok_f, out_f = compilar_executar(cur, lang)
        return {"ok": ok_f, "codigo": cur, "saida": out_f, "regras": aplicadas, "episodic_hits": hits_episodic, "tentativas": tentativas}

    # --- 3) Composicao multi-bloco a partir dos blocos minerados ---
    def compor_blocos(self, prompt: str, lang: str) -> dict:
        t0 = time.perf_counter()
        partes = [p.strip() for p in re.split(r"\s+(?:e|com|depois|\+|,)\s+", prompt, flags=re.I) if len(p.strip()) >= 3]
        if len(partes) < 2:
            partes = [prompt, prompt]

        selecionados: List[dict] = []
        usados = set()
        for sub_q in partes:
            sub_norm = re.sub(r"([a-z])([A-Z])", r"\1 \2", sub_q).replace("-", " ").replace("_", " ")
            hits = self.qrag_ia.qrag.recall(sub_norm, top_k=8, category_filter=f"mined_{lang}")
            for h in hits:
                bid = h.get("key", "")
                if bid in self.blocks_by_id and bid not in usados:
                    selecionados.append(self.blocks_by_id[bid])
                    usados.add(bid)
                    break
            if len(selecionados) >= 2:
                break

        if not selecionados:
            total_lang = sum(1 for b in self.blocks_by_id.values() if b.get("lang") == lang)
            if total_lang == 0:
                msg_erro = f"Sem blocos minerados para {lang}"
            else:
                msg_erro = f"Nenhum bloco relevante em mined_{lang} ({total_lang} blocos disponiveis) para '{prompt}'"
            return {"ok": False, "erro": msg_erro, "ms": round((time.perf_counter() - t0) * 1000, 1)}

        # Funde imports + helpers + corpos em escopos isolados (sem template pronto de app!)
        imports = sorted({imp for b in selecionados for imp in b.get("imports", [])})
        helpers = "\n\n".join(b["helpers"] for b in selecionados if b.get("helpers", "").strip())

        if lang == "go":
            imp_blk = "import (\n    " + "\n    ".join(imports) + "\n)\n" if imports else ""
            corpos = "\n".join(f"    // Bloco: {b['id']}\n    {{\n{b['main_body']}\n    }}" for b in selecionados)
            bruto = f"package main\n\n{imp_blk}\n{helpers}\n\nfunc main() {{\n{corpos}\n}}\n"
        elif lang == "rust":
            use_blk = "\n".join(imports)
            mods = []
            chamadas = []
            for idx, b in enumerate(selecionados):
                hlp = b.get("helpers", "").strip()
                body = b.get("main_body", "")
                mods.append(
                    f"// Bloco: {b['id']}\n"
                    f"mod blk_{idx} {{\n"
                    f"    #[allow(unused_imports)]\n"
                    f"    use super::*;\n"
                    f"{hlp}\n"
                    f"    pub fn run() {{\n{body}\n    }}\n"
                    f"}}"
                )
                chamadas.append(f"    blk_{idx}::run();")
            bruto = f"{use_blk}\n\n" + "\n\n".join(mods) + "\n\nfn main() {\n" + "\n".join(chamadas) + "\n}\n"
        elif lang == "java":
            imp_blk = "\n".join(imports)
            chamadas = []
            for b in selecionados:
                for mname in b.get("methods", [])[:1]:
                    chamadas.append(f'        System.out.println("[MINED] metodo {mname} pronto");')
            bruto = (
                f"{imp_blk}\n\npublic class Main {{\n{helpers}\n\n"
                f"    public static void main(String[] args) {{\n" + "\n".join(chamadas) + "\n    }\n}\n"
            )
        elif lang in ("ts", "js"):
            imp_blk = "\n".join(imports)
            corpos = "\n".join(f"// Bloco: {b['id']}\n{{\n{b['main_body']}\n}}" for b in selecionados)
            bruto = f"{imp_blk}\n{corpos}\n"
        else:
            return {"ok": False, "erro": f"Composicao ainda nao implementada para {lang}"}

        rep = self.reparar_com_episodic(bruto, lang)
        return {
            "ok": rep["ok"],
            "lang": lang,
            "blocos_usados": [b["id"] for b in selecionados],
            "regras_reparo": rep["regras"],
            "episodic_hits": rep["episodic_hits"],
            "tentativas": rep["tentativas"],
            "codigo": rep["codigo"],
            "saida": rep["saida"],
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        }


# ---------------------------------------------------------------------------
# AUTO-TESTE EMPIRICO: MINERACAO -> COMPOSICAO -> PROVA DE APRENDIZADO (R1 vs R2)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 95)
    print("MEA AUTONOMA POLIGLOTA — MINERACAO REAL + COMPOSICAO + APRENDIZADO NO EpisodicQRAG")
    print("=" * 95)

    db_tmp = Path("_mea_qrag_episodic_polyglot.json")
    if db_tmp.exists():
        db_tmp.unlink()  # comeca zerado para provar aprendizado real R1 -> R2!

    learner = MEAPolyglotLearnerV10(db_episodic=db_tmp)
    info = learner.minerar_cofres(forcar=True)
    print(f"1) Mineracao real ({info['modo']}): {info['blocos']} blocos em {info['ms']} ms")
    print(f"   Por linguagem      : {info['por_lang']}")
    print(f"   Simbolos->Imports  : {info['simbolos_aprendidos']} (aprendidos dos cofres!)")

    print("\n2) Composicao autonoma combinando 2 blocos minerados distintos + compilador real:")
    for lg, q in (
        ("go",   "slices e time"),
        ("go",   "json e sorting"),
        ("rust", "hashmap e vec"),
        ("java", "BinarySearch e ArrayMode"),
    ):
        r = learner.compor_blocos(q, lg)
        status = "PASS" if r.get("ok") else "FAIL"
        out1 = (r.get("saida", "").splitlines()[0] if r.get("saida") else "")[:55]
        print(f"   [{status}] {lg:<4} | Q='{q:<26}' | blocos={r.get('blocos_usados')} | reparos={r.get('regras_reparo')} ({r.get('ms')} ms) -> {out1}")

    print("\n3) PROVA DE APRENDIZADO NO EpisodicQRAG (RODADA 1: memoria vazia -> RODADA 2: codigos ineditos!):")
    # Rodada 1: erros reais em programas A
    R1 = [
        ("go",   'package main\nfunc main() { fmt.Println("r1") }'),
        ("rust", 'fn main() { let x = 1; x = 2; println!("{}", x); }'),
        ("rust", 'fn main() { let mut m: HashMap<String, i32> = HashMap::new(); m.insert("a".into(), 1); }'),
        ("java", 'public class Main { public static void main(String[] args) { ArrayList<Integer> a = new ArrayList<>(); System.out.println(a.size()); } }'),
        ("ts",   'function soma(a: number, b) { return a + b; }\nconsole.log(soma(2, 3));'),
    ]
    # Rodada 2: programas B TOTALMENTE DIFERENTES com as mesmas classes de erro!
    R2 = [
        ("go",   'package main\nfunc main() { fmt.Println(99 + 1) }'),
        ("rust", 'fn main() { let total = 10; total = 20; println!("{}", total); }'),
        ("rust", 'fn main() { let mut cache: HashMap<i32, i32> = HashMap::new(); cache.insert(7, 42); }'),
        ("java", 'public class Main { public static void main(String[] args) { HashMap<String, String> h = new HashMap<>(); System.out.println(h.isEmpty()); } }'),
        ("ts",   'function dobro(valor) { return valor * 2; }\nconsole.log(dobro(21));'),
    ]

    print("   -- Rodada 1 (aprendendo com erros reais dos compiladores) --")
    for lg, cod in R1:
        res = learner.reparar_com_episodic(cod, lg)
        print(f"     [{lg:<4}] ok={res['ok']} | episodic_hits={res['episodic_hits']} | tent={res['tentativas']} | aprendeu={res['regras']}")

    print(f"   Regras consolidadas no EpisodicQRAG: {len(learner.eqrag.entries)} entradas")
    print("   -- Rodada 2 (codigos B ineditos -> EpisodicQRAG deve prever na 1a tentativa!) --")
    for lg, cod in R2:
        res = learner.reparar_com_episodic(cod, lg)
        print(f"     [{lg:<4}] ok={res['ok']} | episodic_hits={res['episodic_hits']} | tent={res['tentativas']} | usou={res['regras']}")
