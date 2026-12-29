# -*- coding: utf-8 -*-
"""
MEA Autonomous Composer & Self-Synthesizing Repair Learner v10:
  1) Dataflow Pipeline Composer (grafo de tipos sobre funcoes mineradas: A -> B -> C).
  2) Self-Synthesizing Repair Learner: sintetiza NOVAS regras declarativas em JSON
     a partir de rustc --error-format=json / tsc 'Did you mean', sem op_* pre-escrito!
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mea_polyglot_learner_v10 import MEAPolyglotLearnerV10, compilar_executar
from mea_repair_engine import EpisodicQRAG


# ---------------------------------------------------------------------------
# 1. COMPOSITOR POR FLUXO DE DADOS (GRAFO DE TIPOS A -> B -> C)
# ---------------------------------------------------------------------------
def _seed_java_literal(ptype: str, idx: int = 0) -> Optional[str]:
    t = re.sub(r"\s+", "", ptype)
    if t == "int[][]":
        return "new int[][]{{3, 8, 1}, {9, 4, 2}, {6, 5, 7}}"
    if t == "int[]":
        return "new int[]{9, 2, 5, 2, 8, 1}"
    if t == "double[]":
        return "new double[]{1.5, 4.0, 2.5, 4.0}"
    if t == "String[]":
        return 'new String[]{"beta", "alfa", "gama"}'
    if t == "int":
        return "4" if idx > 0 else "7"
    if t == "long":
        return "7L"
    if t == "double":
        return "3.5"
    if t == "boolean":
        return "true"
    if t == "String":
        return '"radar"'
    return None


def _split_params_java(args_str: str) -> List[Tuple[str, str]]:
    """Divide parametros respeitando generics como Map<String, Integer>."""
    if not args_str.strip():
        return []
    parts = []
    cur = []
    depth = 0
    for ch in args_str:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    if cur:
        parts.append("".join(cur).strip())

    out = []
    for p in parts:
        toks = p.rsplit(None, 1)
        if len(toks) == 2:
            out.append((re.sub(r"\s+", "", toks[0]), toks[1]))
    return out


class DataflowComposerJava:
    def __init__(self, blocks_by_id: Dict[str, dict]):
        self.blocks_by_id = blocks_by_id
        self.funcs: List[dict] = []
        self._extrair_catalogo()

    def _extrair_catalogo(self):
        pat = re.compile(r"\bpublic\s+static\s+([A-Za-z0-9_<>\[\]]+)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)")
        seen_names = set()
        for bid, b in self.blocks_by_id.items():
            if b.get("lang") != "java":
                continue
            helpers = b.get("helpers", "")
            for m in pat.finditer(helpers):
                ret = re.sub(r"\s+", "", m.group(1))
                fname = m.group(2)
                params = _split_params_java(m.group(3))
                # Evita overloads duplicados de mesmo nome para nao colidir dentro de Main
                if not params or fname in seen_names:
                    continue
                seen_names.add(fname)
                nome_exp = re.sub(r"([a-z])([A-Z])", r"\1 \2", f"{bid} {fname}").lower()
                self.funcs.append({
                    "block_id": bid,
                    "name": fname,
                    "params": params,      # [(tipo, nome), ...]
                    "ret": ret,
                    "tokens": set(re.findall(r"[a-z]{3,}", nome_exp)),
                })

    def _score_func(self, fn: dict, q_toks: set) -> float:
        return float(len(fn["tokens"] & q_toks))

    def buscar_pipeline(self, query: str, min_steps: int = 2, max_steps: int = 3) -> Optional[List[dict]]:
        """Busca no grafo de tipos uma cadeia A -> B (-> C) que cubra os termos da query."""
        q_norm = re.sub(r"([a-z])([A-Z])", r"\1 \2", query.lower())
        q_toks = set(re.findall(r"[a-z0-9]{3,}", q_norm))
        # Sinonimos basicos de busca tecnica
        exp_map = {"ordenar": "sort", "media": "mean", "soma": "sum", "busca": "search", "binaria": "binary", "moda": "mode"}
        for pt, en in exp_map.items():
            if pt in q_toks:
                q_toks.add(en)

        by_first_param: Dict[str, List[dict]] = {}
        for fn in self.funcs:
            p0_t = fn["params"][0][0]
            # Garante que conseguimos semear parametros extras (se houver)
            if all(_seed_java_literal(pt, i) is not None for i, (pt, _) in enumerate(fn["params"])):
                by_first_param.setdefault(p0_t, []).append(fn)

        best_score = -1.0
        best_path: Optional[List[dict]] = None

        # BFS limitado em profundidade (2 ou 3 etapas)
        for f0 in self.funcs:
            if f0["ret"] == "void":
                continue
            if not all(_seed_java_literal(pt, i) is not None for i, (pt, _) in enumerate(f0["params"])):
                continue
            queue = deque([[f0]])
            while queue:
                path = queue.popleft()
                if len(path) >= min_steps:
                    cov_toks = set().union(*(f["tokens"] for f in path))
                    sc = len(cov_toks & q_toks) * 10.0 + len(path)
                    # Bonus se primeira e ultima etapa contribuem termos distintos da query
                    if any(t in path[0]["tokens"] for t in q_toks) and any(t in path[-1]["tokens"] for t in q_toks):
                        sc += 15.0
                    if sc > best_score:
                        best_score = sc
                        best_path = path
                if len(path) >= max_steps:
                    continue
                last_ret = path[-1]["ret"]
                if last_ret == "void":
                    continue
                usados = {f["block_id"] for f in path}
                for nxt in by_first_param.get(last_ret, []):
                    if nxt["block_id"] in usados:
                        continue
                    # Exige que os outros parametros (se >1) tambem tenham seed
                    queue.append(path + [nxt])

        return best_path

    def compor_e_executar(self, query: str) -> dict:
        t0 = time.perf_counter()
        path = self.buscar_pipeline(query)
        if not path:
            return {"ok": False, "erro": "Nenhuma cadeia de tipos compativel encontrada."}

        imports = {"import java.util.Arrays;"}
        helpers = []
        seen_blk = set()
        for fn in path:
            b = self.blocks_by_id[fn["block_id"]]
            for imp in b.get("imports", []):
                imports.add(imp)
            if fn["block_id"] not in seen_blk:
                seen_blk.add(fn["block_id"])
                helpers.append(b["helpers"])

        body_lines = []
        prev_var = None
        prev_type = None
        for idx, fn in enumerate(path):
            args_call = []
            for p_i, (pt, _) in enumerate(fn["params"]):
                if idx > 0 and p_i == 0 and pt == prev_type:
                    args_call.append(prev_var)
                else:
                    args_call.append(_seed_java_literal(pt, p_i) or "0")
            call_expr = f"{fn['name']}({', '.join(args_call)})"
            if fn["ret"] == "void":
                body_lines.append(f"        {call_expr};")
                # Se modificou in-place o array anterior, mantem prev_var!
                out_expr = f"Arrays.toString({prev_var})" if (prev_type and prev_type.endswith("[]")) else str(prev_var)
                body_lines.append(f'        System.out.println("step{idx} ({fn["name"]}): " + {out_expr});')
            else:
                vname = f"step{idx}"
                body_lines.append(f"        {fn['ret']} {vname} = {call_expr};")
                out_expr = f"Arrays.toString({vname})" if fn["ret"].endswith("[]") else f"String.valueOf({vname})"
                body_lines.append(f'        System.out.println("{vname} ({fn["name"]} -> {fn["ret"]}): " + {out_expr});')
                prev_var = vname
                prev_type = fn["ret"]

        imp_txt = "\n".join(sorted(imports))
        helpers_txt = "\n\n".join(helpers)
        codigo = (
            f"{imp_txt}\n\npublic class Main {{\n{helpers_txt}\n\n"
            f"    public static void main(String[] args) {{\n" + "\n".join(body_lines) + "\n    }\n}\n"
        )
        ok, out = compilar_executar(codigo, "java")
        return {
            "ok": ok,
            "cadeia": [f"{f['name']}({', '.join(pt for pt,_ in f['params'])})->{f['ret']}" for f in path],
            "blocos": [f["block_id"] for f in path],
            "codigo": codigo,
            "saida": out,
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        }


# ---------------------------------------------------------------------------
# 2. AUTO-SINTESE DE REGRAS DECLARATIVAS DE REPARO (ZERO op_* PRE-ESCRITO!)
# ---------------------------------------------------------------------------
class SelfSynthesizingRepairV10:
    def __init__(
        self,
        db_episodic: Path = Path("_mea_qrag_episodic_synth.json"),
        rules_file: Path = Path("meu_cofre_mea/.mea_cache/polyglot_learner_v10/learned_repair_rules.json"),
    ):
        self.eqrag = EpisodicQRAG(base_qrag=None, db_path=db_episodic)
        self.rules_file = Path(rules_file)
        self.rules: Dict[str, dict] = {}
        self._load_rules()

    def _load_rules(self):
        if self.rules_file.exists():
            try:
                self.rules = json.loads(self.rules_file.read_text(encoding="utf-8"))
            except Exception:
                self.rules = {}

    def _save_rules(self):
        self.rules_file.parent.mkdir(parents=True, exist_ok=True)
        self.rules_file.write_text(json.dumps(self.rules, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _exec_rustc_json(codigo: str) -> Tuple[bool, List[dict], str]:
        rb = shutil.which("rustc")
        if not rb:
            return False, [], "rustc ausente"
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "main.rs"
            exe = Path(td) / ("main.exe" if os.name == "nt" else "main")
            f.write_text(codigo, encoding="utf-8")
            cp = subprocess.run(
                [rb, "--edition=2021", "--error-format=json", str(f), "-o", str(exe)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25
            )
            diags = []
            for ln in cp.stderr.splitlines():
                ln = ln.strip()
                if ln.startswith("{"):
                    try:
                        d = json.loads(ln)
                        if d.get("level") == "error":
                            diags.append(d)
                    except Exception:
                        pass
            if cp.returncode != 0:
                return False, diags, cp.stderr
            rp = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            return rp.returncode == 0, diags, (rp.stdout + rp.stderr).strip()

    def _aplicar_regra_aprendida(self, regra: dict, codigo: str, ln: int, col_s: int, col_e: int, extra: dict) -> Optional[str]:
        lines = codigo.splitlines()
        if not (1 <= ln <= len(lines)):
            return None
        kind = regra.get("kind")
        
        # 1) Inser??o prim?ria no ponto do erro (ex: .to_string() no fim de literal)
        if kind == "insert_col" and regra.get("insert_at") == "primary_end":
            txt_l = lines[ln - 1]
            c_idx = max(0, min(len(txt_l), col_e - 1))
            lines[ln - 1] = txt_l[:c_idx] + regra["text"] + txt_l[c_idx:]
            return "\n".join(lines)
            
        # 2) Inser??o no argumento da chamada anterior que causou o move (ex: .clone() em usar(v))
        if kind == "insert_col" and regra.get("insert_at") == "call_arg_end":
            txt_l = lines[ln - 1]
            var_name = extra.get("moved_var")
            if not var_name:
                m_mv = re.search(r"borrow of moved value:\s*`([^`]+)`", extra.get("sintoma", ""))
                if m_mv:
                    var_name = m_mv.group(1)
            if var_name:
                # Encontra a invoca??o que moveu a vari?vel na linha (antes do segundo uso)
                pat = re.compile(rf"\b({re.escape(var_name)})\b(?!\s*[:=])")
                m_call = pat.search(txt_l)
                if m_call:
                    pos = m_call.end()
                    lines[ln - 1] = txt_l[:pos] + regra["text"] + txt_l[pos:]
                    return "\n".join(lines)
            return None

        # 3) Substitui??o de identificador ("Did you mean")
        if kind == "did_you_mean_swap":
            bad, good = extra.get("bad"), extra.get("good")
            if bad and good:
                lines[ln - 1] = re.sub(rf"\b{re.escape(bad)}\b", good, lines[ln - 1], count=1)
                return "\n".join(lines)

        # 4) Substitui??o direta de span
        if kind == "replace_literal_span":
            txt_l = lines[ln - 1]
            cs = max(0, col_s - 1)
            ce = max(cs, col_e - 1)
            lines[ln - 1] = txt_l[:cs] + regra["text"] + txt_l[ce:]
            return "\n".join(lines)

        return None

    def _extrair_diagnostico(self, codigo: str, lang: str) -> Tuple[bool, Optional[dict], str]:
        if lang == "rust":
            ok, diags, out = self._exec_rustc_json(codigo)
            if ok:
                return True, None, out
            if not diags:
                return False, None, out
            d0 = diags[0]
            msg = d0.get("message", "")
            code_id = (d0.get("code") or {}).get("code", "ERR")
            psp = next((sp for sp in d0.get("spans", []) if sp.get("is_primary")), (d0.get("spans") or [{}])[0])
            ln = int(psp.get("line_start", 1))
            cs = int(psp.get("column_start", 1))
            ce = int(psp.get("column_end", cs))
            
            sugg = None
            for ch in d0.get("children", []):
                for sp in ch.get("spans", []):
                    if sp.get("suggested_replacement") is not None:
                        s_ln = int(sp.get("line_start", ln))
                        s_cs = int(sp.get("column_start", cs))
                        s_ce = int(sp.get("column_end", s_cs))
                        sugg = {
                            "ln": s_ln,
                            "cs": s_cs,
                            "ce": s_ce,
                            "repl": sp["suggested_replacement"],
                            "help": ch.get("message", ""),
                            "is_primary": (s_ln == ln and s_cs == cs),
                        }
                        break
                if sugg:
                    break

            lbls = [sp.get("label", "") for sp in d0.get("spans", []) if sp.get("label")]
            sintoma = f"{code_id} {msg} {' '.join(lbls)}".strip()
            extra = {"sintoma": sintoma}
            m_var = re.search(r"borrow of moved value:\s*`([^`]+)`", msg)
            if m_var:
                extra["moved_var"] = m_var.group(1)

            return False, {"sintoma": sintoma, "code": code_id, "ln": ln, "cs": cs, "ce": ce, "sugg": sugg, "extra": extra}, out

        if lang == "ts":
            ok, out = compilar_executar(codigo, "ts")
            if ok:
                return True, None, out
            m = re.search(r"\((\d+),(\d+)\):\s*error\s+(TS\d+):\s*(.+)", out)
            if not m:
                return False, None, out
            ln, col, code_id, msg = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4).strip()
            extra = {}
            sugg = None
            m_dym = re.search(r"Property '([^']+)' does not exist.*Did you mean '([^']+)'", msg)
            if m_dym:
                extra = {"bad": m_dym.group(1), "good": m_dym.group(2)}
                sugg = {"ln": ln, "cs": col, "ce": col, "repl": m_dym.group(2), "help": "did_you_mean_swap"}
            sintoma = re.sub(r"'[^']+'", "'X'", f"{code_id} {msg}")
            extra["sintoma"] = sintoma
            return False, {"sintoma": sintoma, "code": code_id, "ln": ln, "cs": col, "ce": col, "sugg": sugg, "extra": extra}, out

        return False, None, "lang nao suportada"

    def reparar(self, codigo: str, lang: str, permitir_sintese_nova: bool = True, max_rodadas: int = 3) -> dict:
        cur = codigo
        usadas = []
        sintetizadas = []
        hits_episodic = 0

        for _ in range(max_rodadas):
            ok, diag, out = self._extrair_diagnostico(cur, lang)
            if ok:
                return {"ok": True, "codigo": cur, "saida": out, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}
            if not diag:
                return {"ok": False, "codigo": cur, "saida": out, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}

            lines = cur.splitlines()
            ln = diag["ln"]
            linha_ctx = lines[ln - 1] if 1 <= ln <= len(lines) else cur[:120]
            sintoma = diag["sintoma"]

            # 1) Consulta EpisodicQRAG com trava estrita de c?digo de erro e linguagem!
            res_map, regras_rec, _ = self.eqrag.recall(linha_ctx, sintoma, var_types={"lang": lang, "expected": diag["extra"].get("expected", ""), "found": diag["extra"].get("found", "")})
            cands = sorted(
                [
                    r for r in regras_rec
                    if r in self.rules
                    and self.rules[r].get("code") == diag["code"]
                    and self.rules[r].get("lang") == lang
                ],
                key=lambda r: res_map.get(r, 0.0),
                reverse=True,
            )

            progrediu = False
            for rid in cands:
                regra = self.rules[rid]
                mut = self._aplicar_regra_aprendida(regra, cur, ln, diag["cs"], diag["ce"], diag["extra"])
                if not mut or mut == cur:
                    continue
                ok2, diag2, _ = self._extrair_diagnostico(mut, lang)
                melhorou = ok2 or (diag2 is not None and diag2["sintoma"] != sintoma)
                self.eqrag.record_outcome(linha_ctx, sintoma, {"lang": lang}, rid, ok=melhorou)
                if melhorou:
                    hits_episodic += 1
                    usadas.append(rid)
                    cur = mut
                    progrediu = True
                    break

            if progrediu:
                continue

            # 2) Se nenhuma regra aprendida serviu e s?ntese est? permitida, sintetiza a partir do compilador!
            sugg = diag.get("sugg")
            if not permitir_sintese_nova or not sugg:
                return {"ok": False, "codigo": cur, "saida": out, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}

            if sugg.get("help") == "did_you_mean_swap":
                regra_nova = {"kind": "did_you_mean_swap", "lang": lang, "code": diag["code"]}
                rid = f"synth:{lang}:{diag['code']}:did_you_mean_swap"
                mut = self._aplicar_regra_aprendida(regra_nova, cur, sugg["ln"], sugg["cs"], sugg["ce"], diag["extra"])
            elif sugg["cs"] == sugg["ce"]:
                fnd = diag["extra"].get("found", "")
                exp = diag["extra"].get("expected", "")
                type_tag = f"{fnd}_to_{exp}" if (fnd and exp) else re.sub(r"[^a-zA-Z0-9]+", "_", sugg["repl"]).strip("_")
                rid = f"synth:{lang}:{diag['code']}:{type_tag}"
                clean_tag = re.sub(r"[^a-zA-Z0-9]+", "_", sugg["repl"]).strip("_")
                rid = f"synth:{lang}:{diag['code']}:{clean_tag}"
                # E0308 adiciona metodo de conversao no fim da expressao primaria; E0382 adiciona clone na chamada anterior
                if diag["code"] == "E0308" or sugg.get("is_primary") or sugg["cs"] >= diag["ce"]:
                    insert_mode = "primary_end"
                else:
                    insert_mode = "call_arg_end"
                regra_nova = {
                    "kind": "insert_col",
                    "lang": lang,
                    "code": diag["code"],
                    "text": sugg["repl"],
                    "insert_at": insert_mode,
                }
                # Aplica??o inicial pontual pelas coordenadas fornecidas pelo compilador
                txt_l = lines[sugg["ln"] - 1]
                c_i = max(0, min(len(txt_l), sugg["cs"] - 1))
                lines_c = list(lines)
                lines_c[sugg["ln"] - 1] = txt_l[:c_i] + sugg["repl"] + txt_l[c_i:]
                mut = "\n".join(lines_c)
            else:
                regra_nova = {"kind": "replace_literal_span", "lang": lang, "code": diag["code"], "text": sugg["repl"]}
                rid = f"synth:{lang}:{diag['code']}:repl"
                txt_l = lines[sugg["ln"] - 1]
                lines_c = list(lines)
                lines_c[sugg["ln"] - 1] = txt_l[:sugg["cs"] - 1] + sugg["repl"] + txt_l[sugg["ce"] - 1:]
                mut = "\n".join(lines_c)

            if not mut or mut == cur:
                return {"ok": False, "codigo": cur, "saida": out, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}

            ok2, diag2, _ = self._extrair_diagnostico(mut, lang)
            if ok2 or (diag2 is not None and diag2["sintoma"] != sintoma):
                self.rules[rid] = regra_nova
                self._save_rules()
                self.eqrag.record_outcome(linha_ctx, sintoma, {"lang": lang}, rid, ok=True)
                sintetizadas.append(rid)
                cur = mut
                continue

            return {"ok": False, "codigo": cur, "saida": out, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}

        ok_f, _, out_f = self._extrair_diagnostico(cur, lang)
        return {"ok": ok_f, "codigo": cur, "saida": out_f, "usadas": usadas, "sintetizadas": sintetizadas, "episodic_hits": hits_episodic}


# ---------------------------------------------------------------------------
# TESTE EMPIRICO DAS DUAS FRONTEIRAS
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 95)
    print("FRONTEIRA 1: COMPOSITOR POR FLUXO DE DADOS A -> B -> C (ZERO TEMPLATES PRONTOS)")
    print("=" * 95)
    learner = MEAPolyglotLearnerV10()
    learner.minerar_cofres(forcar=False)
    dc = DataflowComposerJava(learner.blocks_by_id)
    print(f"Catalogo Java: {len(dc.funcs)} funcoes tipadas mineradas dos blocos")

    for q in (
        "busca binaria 2d e ordenar e media",
        "ordenar array e calcular moda",
        "busca binaria 2d e soma",
    ):
        r = dc.compor_e_executar(q)
        print(f"\n  Q='{q}' -> ok={r['ok']} ({r.get('ms', 0)} ms)")
        print(f"  Cadeia : {' -> '.join(r.get('cadeia', []))}")
        print(f"  Blocos : {r.get('blocos', [])}")
        if r.get("saida"):
            for ln in r["saida"].splitlines()[:5]:
                print(f"  Saida  : {ln}")

    print("\n" + "=" * 95)
    print("FRONTEIRA 2: AUTO-SINTESE DE NOVAS REGRAS (ZERO op_* PRE-ESCRITO!)")
    print("=" * 95)
    db_s = Path("_mea_qrag_episodic_synth.json")
    rf_s = Path("meu_cofre_mea/.mea_cache/polyglot_learner_v10/learned_repair_rules.json")
    for p_file in (db_s, rf_s):
        if p_file.exists():
            p_file.unlink()

    synth = SelfSynthesizingRepairV10(db_episodic=db_s, rules_file=rf_s)

    print("  -- Rodada 1 (erros INEDITOS sem op_* pre-escrito -> sintetiza regra do zero!) --")
    R1 = [
        ("rust_E0308", "rust", 'fn saudar(s: String) { println!("hi {}", s); }\nfn main() { saudar("ola"); }'),
        ("rust_E0382", "rust", 'fn usar(v: Vec<i32>) { println!("n={}", v.len()); }\nfn main() { let v = vec![1, 2]; usar(v); println!("len={}", v.len()); }'),
        ("ts_TS2551",  "ts",   'interface U { nome: string }\nconst u: U = { nome: "Ana" };\nconsole.log(u.nom);'),
    ]
    for tag, lg, cod in R1:
        res = synth.reparar(cod, lg, permitir_sintese_nova=True)
        print(f"    [{tag:<10}] ok={res['ok']} | sintetizou={res['sintetizadas']} | saida={res['saida']}")

    print(f"\n  Regras declarativas sintetizadas pela propria MEA ({len(synth.rules)}):")
    for rid, rinfo in synth.rules.items():
        print(f"    - {rid} -> {rinfo}")

    print("\n  -- Rodada 2 (PROGRAMAS NOVOS + extrator DESLIGADO -> SO pode curar pela regra que ELA sintetizou!) --")
    R2 = [
        ("rust_E0308_novo", "rust", 'fn log_msg(txt: String) { println!("LOG: {}", txt); }\nfn main() { log_msg("mundo_novo"); }'),
        ("rust_E0382_novo", "rust", 'fn consumir(itens: Vec<i32>) { println!("sum={}", itens.len()); }\nfn main() { let lista = vec![10, 20, 30]; consumir(lista); println!("rest={}", lista.len()); }'),
        ("ts_TS2551_novo",  "ts",   'interface Produto { preco: number }\nconst p: Produto = { preco: 99 };\nconsole.log(p.prec);'),
    ]
    for tag, lg, cod in R2:
        res = synth.reparar(cod, lg, permitir_sintese_nova=False)
        print(f"    [{tag:<15}] ok={res['ok']} | episodic_hits={res['episodic_hits']} | usou={res['usadas']} | saida={res['saida']}")
