# -*- coding: utf-8 -*-
import ast, builtins, fnmatch, json, os, re
from pathlib import Path
from typing import Callable, Dict, List, Set, Tuple

DEFAULT_CONFIG: Dict = {
    "ignore_dirs": ["venv", ".venv", ".git", "__pycache__", "node_modules", ".mea_cache", ".wwebjs_auth", ".wwebjs_cache", ".next", ".nuxt", "dist", "build", "relatorio_testes", "backups", "_bkp", "_baseline_patches", "_v15_patches", "_fontes_oficiais", "_datasets_cache", "_miner_repos_cache", "_public_ims_dli_poc", "nist-ccvs85-modernization-benchmark", "nist_*_sandbox", "bkp_*", "_bench_*", "_patches_*", "_mea_*", "_experimento_*", "data_*", "apps_gerados", "lux_export", "bankPoC", "mea-nist-ccvs85-go"],
    "ignore_patterns": ["*.bak*", "*.tmp", "*.pyc", "*.db*", "*.npz", "*.pkl", "in_memory.json", "*vault*.json", "*.min.js", "test_*.py", "teste_*.py", "benchmark_*.py", "test_mea_vault_app_e2e.py"],
    "include_exts": [".md", ".txt", ".pdf", ".docx", ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".html", ".css", ".json", ".yaml", ".yml", ".sql", ".csv"],
    "enable_ast_slicing": True,
    "enable_architecture_map": True,
    "enable_symbol_auditor": True,
    "enable_blast_radius": True,
    "enable_const_ast": True,
    "vault_language": "pt-BR",
    "custom_secret_keywords": ["password", "secret", "api_key", "token", "senha", "chave", "credencial", "clave", "contrasena", "motdepasse"],
}

STD_SAFE: Set[str] = set(dir(builtins)) | {
    "append", "extend", "split", "join", "replace", "strip", "lower", "upper", "get", "items",
    "keys", "values", "read_text", "write_text", "mkdir", "exists", "resolve", "rglob", "format",
    "encode", "decode", "json", "loads", "dumps", "fetch", "addEventListener", "getElementById",
    "FastAPI", "HTTPException", "BaseModel", "HTMLResponse", "StaticFiles", "Path", "Optional",
    "Dict", "List", "Set", "Tuple", "Any", "Callable", "Union", "querySelector", "createElement",
    "appendChild", "preventDefault", "stringify", "parse", "find", "map", "filter", "forEach",
}

def load_vault_config(vault_dir: Path) -> Dict:
    cfg = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULT_CONFIG.items()}
    cfg_path = vault_dir / ".mea_cache" / "vault_config.json"
    if cfg_path.exists():
        try:
            saved = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            for k in cfg:
                if k in saved:
                    cfg[k] = saved[k]
        except Exception:
            pass
    return cfg

def save_vault_config(vault_dir: Path, cfg: Dict):
    cache_dir = vault_dir / ".mea_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    merged = load_vault_config(vault_dir)
    for k in DEFAULT_CONFIG:
        if k in cfg:
            merged[k] = cfg[k]
    if isinstance(merged.get("ignore_patterns"), list):
        merged["ignore_patterns"] = [re.sub(r"\s*(?:\+\s*Indexar|-\s*Desindexar)$", "", str(p).strip(), flags=re.I).strip() for p in merged["ignore_patterns"] if str(p).strip()]
    (cache_dir / "vault_config.json").write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    return merged

def listar_arquivos_filtrados(base: Path, cfg: Dict) -> Tuple[List[Path], int, Dict[str, int]]:
    ignore_dirs = {str(d).strip().replace(chr(92), "/").strip("/") for d in cfg.get("ignore_dirs", []) if str(d).strip()}
    ignore_pats = [re.sub(r"\s*(?:\+\s*Indexar|-\s*Desindexar)$", "", str(p).strip(), flags=re.I).strip().replace(chr(92), "/") for p in cfg.get("ignore_patterns", []) if str(p).strip()]
    include_exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in cfg.get("include_exts", [])}
    bruto, aceitos, stats = 0, [], {"dirs": 0, "patterns": 0, "ext": 0}
    for root, dirs, files in os.walk(base):
        kept = []
        for d in dirs:
            rel_d = (Path(root) / d).relative_to(base).as_posix()
            if d in ignore_dirs or rel_d in ignore_dirs or d.startswith("_tmp") or any(fnmatch.fnmatch(d, pat) or fnmatch.fnmatch(rel_d, pat) for pat in ignore_dirs): stats["dirs"] += 1
            else: kept.append(d)
        dirs[:] = kept
        for f in files:
            bruto += 1
            p = Path(root) / f
            rel = p.relative_to(base).as_posix()
            if any(fnmatch.fnmatch(f, pat) or fnmatch.fnmatch(rel, pat) for pat in ignore_pats): stats["patterns"] += 1; continue
            if p.suffix.lower() not in include_exts: stats["ext"] += 1; continue
            aceitos.append(p)
    return sorted(aceitos), bruto, stats

def analisar_projeto(
    base: Path,
    arquivos: List[Path],
    cfg: Dict,
    fatiar_doc_fn: Callable[[Path, str], List[Tuple[str, str, str]]],
):
    simbolos_reais: Set[str] = set()
    arquivos_reais: Set[str] = set()
    rotas_api: List[Tuple[str, str, str]] = []
    entrypoints: List[str] = []
    classes_proj: List[str] = []
    imports_grafo: Dict[str, Set[str]] = {}
    chamadas_func: Dict[str, Set[str]] = {}
    chunks: List[Tuple[str, str, str]] = []
    use_ast = bool(cfg.get("enable_ast_slicing", True))

    for p in arquivos:
        rel = p.relative_to(base).as_posix()
        arquivos_reais.add(rel)
        arquivos_reais.add(p.name)
        simbolos_reais.add(p.stem)
        ext = p.suffix.lower()

        if ext == ".py" and use_ast:
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            if 'if __name__ == "__main__"' in txt or "if __name__ == '__main__'" in txt:
                entrypoints.append(rel)
            try:
                tree = ast.parse(txt)
            except SyntaxError:
                chunks.extend(fatiar_doc_fn(p, rel))
                continue

            linhas = txt.splitlines()
            imps = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        imps.add(a.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imps.add(node.module)
            imports_grafo[rel] = imps

            tem_blocos = False
            for node in tree.body:
                if cfg.get("enable_const_ast", True) and isinstance(node, (ast.Assign, ast.AnnAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    for target in targets:
                        if isinstance(target, ast.Name) and (target.id.isupper() or (target.id.startswith("_") and target.id.isupper())):
                            c_nome = target.id
                            simbolos_reais.add(c_nome)
                            c_ini = node.lineno - 1
                            c_fim = getattr(node, "end_lineno", c_ini + 30)
                            c_txt = "\n".join(linhas[c_ini:c_fim])
                            c_hdr = f"Arquivo: {rel} | Simbolo: {c_nome} (Constante de Modulo)"
                            chunks.append((f"{rel} :: {c_nome}", f"{c_hdr}\n{c_txt[:2800]}", "codigo"))
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    tem_blocos = True
                    nome = node.name
                    simbolos_reais.add(nome)
                    if isinstance(node, ast.ClassDef):
                        classes_proj.append(f"{nome} ({rel})")
                    start = node.lineno - 1
                    end = getattr(node, "end_lineno", start + 15)
                    trecho = "\n".join(linhas[start:end])
                    doc = ast.get_docstring(node) or ""

                    rotas_node = []
                    for dec in getattr(node, "decorator_list", []):
                        dec_src = ast.get_source_segment(txt, dec) or ""
                        m_rota = re.search(r"\b\w+\.(get|post|put|delete)\s*\(\s*[\"']([^\"']+)[\"']", dec_src)
                        if m_rota:
                            rota_str = f"{m_rota.group(1).upper()} {m_rota.group(2)}"
                            rotas_node.append(rota_str)
                            rotas_api.append((rel, rota_str, nome))
                            simbolos_reais.add(m_rota.group(2))

                    calls = set()
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Call):
                            if isinstance(sub.func, ast.Name):
                                calls.add(sub.func.id)
                            elif isinstance(sub.func, ast.Attribute):
                                calls.add(sub.func.attr)
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            simbolos_reais.add(sub.name)
                    chamadas_func[f"{rel} :: {nome}"] = calls

                    nome_leg = nome.replace("_", " ")
                    rotas_txt = f" | Rotas: {', '.join(rotas_node)}" if rotas_node else ""
                    header = f"Arquivo: {rel} | Simbolo: {nome} ({nome_leg}){rotas_txt} | Doc: {doc[:120]}"
                    if isinstance(node, ast.ClassDef):
                        chunks.append((f"{rel} :: {nome}", f"{header}\n{trecho[:1800]}", "codigo"))
                        for sub_assign in node.body:
                            if isinstance(sub_assign, ast.Assign):
                                for target in sub_assign.targets:
                                    if isinstance(target, ast.Name) and (target.id.isupper() or (target.id.startswith("_") and target.id.isupper())):
                                        ca_nome = target.id
                                        simbolos_reais.add(ca_nome)
                                        ca_ini = sub_assign.lineno - 1
                                        ca_fim = getattr(sub_assign, "end_lineno", ca_ini + 30)
                                        ca_txt = "\n".join(linhas[ca_ini:ca_fim])
                                        chunks.append((f"{rel} :: {nome}.{ca_nome}", f"Arquivo: {rel} | Simbolo: {nome}.{ca_nome}\n{ca_txt[:2800]}", "codigo"))
                        for sub in node.body:
                            if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                s_ini = sub.lineno - 1
                                s_fim = getattr(sub, "end_lineno", s_ini + 15)
                                s_trecho = "\n".join(linhas[s_ini:s_fim])
                                s_doc = ast.get_docstring(sub) or ""
                                s_nome = f"{nome}.{sub.name}"
                                s_leg = f"{nome} {sub.name}".replace("_", " ")
                                s_hdr = f"Arquivo: {rel} | Simbolo: {s_nome} ({s_leg}) | Doc: {s_doc[:120]}"
                                if len(s_trecho) <= 3000:
                                    chunks.append((f"{rel} :: {s_nome}", f"{s_hdr}\n{s_trecho}", "codigo"))
                                else:
                                    for idx_p, off in enumerate(range(0, len(s_trecho), 1400), 1):
                                        suf = "" if idx_p == 1 else f" (p{idx_p})"
                                        chunks.append((f"{rel} :: {s_nome}{suf}", f"{s_hdr}\n{s_trecho[off:off+3000]}", "codigo"))
                    elif len(trecho) <= 3000:
                        chunks.append((f"{rel} :: {nome}", f"{header}\n{trecho}", "codigo"))
                    else:
                        for idx_p, off in enumerate(range(0, len(trecho), 1400), 1):
                            suf = "" if idx_p == 1 else f" (p{idx_p})"
                            chunks.append((f"{rel} :: {nome}{suf}", f"{header}\n{trecho[off:off+3000]}", "codigo"))

            if not tem_blocos and len(txt.strip()) >= 15:
                chunks.append((f"{rel} :: Script", f"Arquivo Python: {rel}\n{txt[:1500]}", "codigo"))

        elif ext in {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".html", ".css"}:
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            if ext in {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs"}:
                if p.name.lower() in {"server.ts", "server.js", "index.ts", "index.js", "main.ts", "main.js", "app.ts", "app.js"}:
                    entrypoints.append(rel)
                imps_js = set()
                for m_imp in re.findall(r"""(?:import\s+[\s\S]*?\s+from\s+|import\s+|require\s*\(\s*)["']([^"']+)["']""", txt):
                    imps_js.add(m_imp)
                if imps_js:
                    imports_grafo[rel] = imps_js
                for cls_n in re.findall(r"\bclass\s+([A-Za-z_]\w*)", txt):
                    simbolos_reais.add(cls_n)
                    classes_proj.append(f"{cls_n} ({rel})")
                for m_rt in re.findall(r"""\b(?:app|router|fastify|server)\.(get|post|put|delete|patch)\s*\(\s*["']([^"']+)["']""", txt):
                    rota_str = f"{m_rt[0].upper()} {m_rt[1]}"
                    rotas_api.append((rel, rota_str, Path(rel).stem))
                    simbolos_reais.add(m_rt[1])
                for fn_arrow in re.findall(r"\b(?:export\s+)?(?:const|let)\s+([A-Za-z_]\w*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_]\w*)\s*=>", txt):
                    simbolos_reais.add(fn_arrow)
            for fn in re.findall(r"\bfunction\s+([A-Za-z_]\w*)\s*\(", txt):
                simbolos_reais.add(fn)
            linhas = txt.splitlines()
            for i in range(0, len(linhas), 40):
                bloco = "\n".join(linhas[i:i+40]).strip()
                if len(bloco) >= 20:
                    fn_match = re.search(r"\bfunction\s+([A-Za-z_]\w*)", bloco) or re.search(r"\b(?:const|let)\s+([A-Za-z_]\w*)\s*=", bloco)
                    s_label = fn_match.group(1) if fn_match else f"L{i+1}"
                    chunks.append((f"{rel} :: {s_label}", f"Arquivo Web ({ext}): {rel} :: {s_label}\n{bloco[:1600]}", "frontend"))
        else:
            chunks.extend(fatiar_doc_fn(p, rel))

    mapa_md = ""
    if cfg.get("enable_architecture_map", True) and (rotas_api or imports_grafo or entrypoints):
        sec_visao = "\n".join([
            "# Mapa Mestre de Arquitetura: Como o Programa e Sistema Funcionam",
            f"Visão geral do funcionamento completo do programa inteiro. Arquivos indexados: {len(arquivos)} | Símbolos AST: {len(simbolos_reais)}.",
            f"Pontos de entrada (__main__): {', '.join(entrypoints[:12]) or 'Nenhum'}.",
            f"Classes principais do sistema: {', '.join(classes_proj[:15]) or 'Scripts procedurais'}.",
        ])
        linhas_rotas = ["# Rotas de API REST e Endpoints do Programa", "Lista de todas as rotas HTTP e endpoints da API do sistema (autenticacao, login, registro, usuario, alternancia de cofre, configuracao, notas, grafo, perguntas):"]
        for r_arq, r_url, r_fn in rotas_api:
            linhas_rotas.append(f"- {r_url} -> {r_arq} :: {r_fn}()")
        sec_rotas = "\n".join(linhas_rotas)

        linhas_deps = ["# Dependencias Entre Modulos e Imports do Programa"]
        for arq, imps in sorted(imports_grafo.items()):
            if imps:
                linhas_deps.append(f"- {arq} importa: {', '.join(sorted(imps)[:10])}")
        sec_deps = "\n".join(linhas_deps)

        mapa_md = f"{sec_visao}\n\n{sec_rotas}\n\n{sec_deps}"
        chunks.append(("__ARQUITETURA_MEA__.md :: Visão Geral", sec_visao, "arquitetura"))
        if rotas_api:
            chunks.append(("__ARQUITETURA_MEA__.md :: Rotas de API", sec_rotas, "arquitetura"))
        chunks.append(("__ARQUITETURA_MEA__.md :: Dependencias", sec_deps, "arquitetura"))

    return {
        "chunks": chunks,
        "simbolos_reais": simbolos_reais,
        "arquivos_reais": arquivos_reais,
        "rotas_api": rotas_api,
        "imports_grafo": imports_grafo,
        "chamadas_func": chamadas_func,
        "mapa_md": mapa_md,
    }

def auditar_codigo_resposta(texto_gerado: str, simbolos_reais: Set[str], arquivos_reais: Set[str]) -> Dict[str, str]:
    if not simbolos_reais:
        return {"status": "SUCESSO_AUDITADO_TOTAL", "motivo": "Sem catalogo AST ativo."}

    nomes_tech_js = {"node.js", "next.js", "nuxt.js", "vue.js", "react.js", "express.js", "three.js", "chart.js", "d3.js", "p5.js", "alpine.js", "htmx.js"}
    arqs_citados = re.findall(r"\b[\w\-/\\]+\.(?:py|js|ts|html|css|md)\b", texto_gerado)
    for a in arqs_citados:
        a_norm = a.replace("\\", "/")
        if a_norm.lower() in nomes_tech_js:
            continue
        if a_norm not in arquivos_reais and Path(a_norm).name not in arquivos_reais and a_norm != "__ARQUITETURA_MEA__.md":
            return {"status": "VETO_ARQUIVO_INEXISTENTE", "motivo": f"Arquivo citado nao existe no projeto: {a}"}

    rotas_citadas = re.findall(r"(?<![A-Za-z0-9_])(/(?:api|auth|v\d+)/[\w/\-]+)", texto_gerado)
    rotas_citadas += [rt for rt in re.findall(r"`(/[a-z][a-z0-9_/\-]*)`", texto_gerado) if "." not in rt]
    for rt in rotas_citadas:
        if rt not in simbolos_reais:
            return {"status": "VETO_ROTA_INEXISTENTE", "motivo": f"Rota de API citada nao existe: {rt}"}

    chamadas_citadas = re.findall(r"\b([A-Za-z_]\w*)\(", texto_gerado)
    for fn in chamadas_citadas:
        if len(fn) <= 1:
            continue
        if fn not in simbolos_reais and fn not in STD_SAFE:
            return {"status": "VETO_SIMBOLO_INEXISTENTE", "motivo": f"Funcao/classe citada nao existe na AST do projeto: {fn}()"}

    return {"status": "SUCESSO_SIMBOLOS_VERIFICADOS", "motivo": "Todos os arquivos, rotas e funcoes citados existem na AST real."}

def calcular_impacto_arquivo(base: Path, rel_path: str, arquivos: List[Path]) -> List[str]:
    stem = Path(rel_path).stem
    if not stem or len(stem) < 3:
        return []
    impactados = []
    for p in arquivos:
        r = p.relative_to(base).as_posix()
        if r == rel_path or p.suffix.lower() not in {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".html"}:
            continue
        try:
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            if stem in txt:
                impactados.append(r)
        except Exception:
            pass
    return impactados[:12]