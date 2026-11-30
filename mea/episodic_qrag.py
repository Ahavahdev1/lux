# -*- coding: utf-8 -*-
"""
MEA Episodic Q-RAG — Memoria Episodica em Malha Fechada (Zero-LLM)
Compativel com _mea_qrag_episodic_v3.json, Chat_MEA_v6 e Benchmark v3/v15.
"""
import ast
import json
import re
import time
from pathlib import Path


def _extrair_tokens_fallback(codigo: str, sintoma: str) -> list[str]:
    toks = []
    if sintoma:
        toks.append("err_" + re.sub(r"[^a-zA-Z0-9_]+", "_", sintoma.split(":")[0].lower()).strip("_"))
    try:
        tree = ast.parse(codigo)
        for n in ast.walk(tree):
            if isinstance(n, ast.For):
                toks.append("ast_for")
            elif isinstance(n, ast.While):
                toks.append("ast_while")
            elif isinstance(n, ast.Compare):
                toks.append("ast_cmp")
            elif isinstance(n, ast.BinOp):
                toks.append(f"ast_bin_{type(n.op).__name__.lower()}")
            elif isinstance(n, ast.ListComp):
                toks.append("ast_listcomp")
            elif isinstance(n, ast.Slice):
                toks.append("ast_slice")
            elif isinstance(n, ast.AugAssign):
                toks.append(f"ast_aug_{type(n.op).__name__.lower()}")
            elif isinstance(n, ast.Subscript):
                toks.append("ast_subscript")
    except SyntaxError:
        pass
    vistos = []
    for t in toks:
        if t and t not in vistos:
            vistos.append(t)
    return vistos[:22]


class EpisodicQRAG:
    def __init__(self, base_qrag=None, db_path: Path | str = Path("_mea_qrag_episodic_v3.json")):
        self.base_qrag = base_qrag
        self.db_path = Path(db_path)
        self.entries: list[dict] = []
        self.total_learned_session = 0
        self.episodic_hits = 0
        self._load()

    def _load(self):
        if self.db_path.exists():
            try:
                data = json.loads(self.db_path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    self.entries = data
            except Exception:
                self.entries = []

    def save(self):
        try:
            self.db_path.write_text(
                json.dumps(self.entries[-600:], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    @staticmethod
    def assinatura_tokens(codigo: str, sintoma: str, var_types: dict[str, str] | None = None) -> list[str]:
        base = _extrair_tokens_fallback(codigo, sintoma)
        if var_types:
            for vt in sorted(set(var_types.values()))[:4]:
                t = f"type_{vt}"
                if t not in base:
                    base.append(t)
        return base[:22]

    def recall(self, codigo: str, sintoma: str, var_types: dict[str, str] | None = None):
        res_map: dict[str, float] = {}
        regras: set[str] = set()
        t0 = time.perf_counter()

        if self.base_qrag is not None and hasattr(self.base_qrag, "recall"):
            try:
                hits = self.base_qrag.recall(f"{sintoma} {codigo[:250]}", top_k=12) or []
                for h in hits:
                    txt = str(h.get("content", "")) + " " + str(h.get("key", ""))
                    sc = float(h.get("quantum_resonance", 0.0)) / 100.0
                    for tok in txt.split():
                        if ":" in tok and any(tok.startswith(p) for p in ("cmp:", "bin:", "aug:", "bool:", "unary:", "const:", "var:", "call", "slice:", "dyn:", "fail:", "mine:")):
                            rid = tok.strip(",.;\"'`")
                            regras.add(rid)
                            res_map[rid] = max(res_map.get(rid, 0.0), sc)
            except Exception:
                pass

        toks = set(self.assinatura_tokens(codigo, sintoma, var_types))
        ep_scores: dict[str, float] = {}
        for ent in self.entries:
            etoks = set(ent.get("tokens", []))
            if not etoks:
                continue
            inter = len(toks & etoks)
            if inter == 0:
                continue
            jaccard = inter / len(toks | etoks)
            reward = float(ent.get("reward", 0.0))
            sc = jaccard * reward
            for rid in ent.get("rule_ids", []):
                regras.add(rid)
                ep_scores[rid] = ep_scores.get(rid, 0.0) + sc

        for rid, sc in ep_scores.items():
            if sc > 0:
                self.episodic_hits += 1
                res_map[rid] = max(res_map.get(rid, 0.0), min(1.5, sc))
            elif sc < -0.3:
                res_map[rid] = max(-0.5, res_map.get(rid, 0.0) + sc)

        recall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return res_map, regras, recall_ms

    def record_outcome(
        self,
        codigo: str,
        sintoma: str,
        var_types: dict[str, str],
        rule_id: str,
        ok: bool,
        overfit: bool = False,
    ):
        rids = [r.strip() for r in re.split(r"[+]|->", rule_id) if r.strip()]
        if not rids:
            return
        toks = self.assinatura_tokens(codigo, sintoma, var_types)
        delta = 1.0 if (ok and not overfit) else (-0.8 if overfit else -0.05)
        if ok and not overfit and len(rids) >= 2:
            delta = 1.4

        toks_set = set(toks)
        for ent in self.entries:
            if set(ent.get("tokens", [])) == toks_set and ent.get("rule_ids") == rids:
                ent["reward"] = round(max(-1.0, min(5.0, float(ent.get("reward", 0.0)) + delta)), 3)
                ent["uses"] = int(ent.get("uses", 0)) + 1
                if ok and not overfit:
                    self.total_learned_session += 1
                self.save()
                return

        if ok or overfit:
            self.entries.append({
                "tokens": toks,
                "rule_ids": rids,
                "reward": round(delta, 3),
                "uses": 1,
            })
            if ok and not overfit:
                self.total_learned_session += 1
            self.save()
