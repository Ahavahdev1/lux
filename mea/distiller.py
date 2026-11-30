# -*- coding: utf-8 -*-
import ast
import copy
import hashlib
import json
import re
import builtins
from pathlib import Path

BUILTINS_LITERAIS = set(dir(builtins)) | {"True", "False", "None"}

def _serializar_ast(node, var_map, next_id):
    if isinstance(node, list): return [_serializar_ast(x, var_map, next_id) for x in node]
    if not isinstance(node, ast.AST): return node
    if isinstance(node, ast.Name):
        ctx = type(node.ctx).__name__
        if node.id in BUILTINS_LITERAIS: return {"_builtin": node.id, "_ctx": ctx}
        if node.id not in var_map:
            var_map[node.id] = f"$V{next_id[0]}"
            next_id[0] += 1
        return {"_var": var_map[node.id], "_ctx": ctx}
    d = {"_type": type(node).__name__}
    for f in node._fields:
        if f not in ("ctx", "type_comment", "type_ignores"): d[f] = _serializar_ast(getattr(node, f), var_map, next_id)
    if hasattr(node, "ctx"): d["_ctx"] = type(node.ctx).__name__
    return d

def _match_tpl(tpl, node, bindings):
    if isinstance(tpl, list): return isinstance(node, list) and len(tpl) == len(node) and all(_match_tpl(t, n, bindings) for t, n in zip(tpl, node))
    if not isinstance(tpl, dict):
        if isinstance(tpl, bool) or isinstance(node, bool):
            return type(tpl) is type(node) and tpl == node
        return tpl == node
    if "_builtin" in tpl: return isinstance(node, ast.Name) and node.id == tpl["_builtin"]
    if "_var" in tpl:
        if not isinstance(node, ast.Name) or node.id in BUILTINS_LITERAIS: return False
        vkey = tpl["_var"]
        if vkey in bindings: return bindings[vkey] == node.id
        bindings[vkey] = node.id
        return True
    if "_type" in tpl:
        if not isinstance(node, ast.AST) or type(node).__name__ != tpl["_type"]: return False
        return all(hasattr(node, k) and _match_tpl(v, getattr(node, k), bindings) for k, v in tpl.items() if k not in ("_type", "_ctx"))
    return False

_MISSING = object()

def _inst_tpl(tpl, bindings):
    def _rec(x):
        if isinstance(x, list):
            out = []
            for item in x:
                ri = _rec(item)
                if ri is _MISSING:
                    return _MISSING
                out.append(ri)
            return out
        if not isinstance(x, dict):
            return x
        if "_builtin" in x:
            return ast.Name(id=x["_builtin"], ctx=getattr(ast, x.get("_ctx", "Load"))())
        if "_var" in x:
            if x["_var"] not in bindings:
                return _MISSING
            return ast.Name(id=bindings[x["_var"]], ctx=getattr(ast, x.get("_ctx", "Load"))())
        if "_type" in x:
            cls = getattr(ast, x["_type"])
            kw = {}
            for k, v in x.items():
                if k not in ("_type", "_ctx"):
                    res = _rec(v)
                    if res is _MISSING:
                        return _MISSING
                    kw[k] = res
            if "ctx" in cls._fields:
                kw["ctx"] = getattr(ast, x.get("_ctx", "Load"))()
            return cls(**kw)
        return x

    res = _rec(tpl)
    return None if res is _MISSING else res

def _par_minimo(na, nb):
    if type(na) is not type(nb) or not isinstance(na, ast.AST): return na, nb
    diffs = []
    for f in na._fields:
        if f in ("ctx", "type_comment", "type_ignores"): continue
        va, vb = getattr(na, f), getattr(nb, f)
        if isinstance(va, list) and isinstance(vb, list):
            if len(va) != len(vb): return na, nb
            sd = [(xa, xb) for xa, xb in zip(va, vb) if (ast.dump(xa) if isinstance(xa, ast.AST) else xa) != (ast.dump(xb) if isinstance(xb, ast.AST) else xb)]
            if len(sd) > 1: return na, nb
            if len(sd) == 1: diffs.append(sd[0])
        else:
            if (ast.dump(va) if isinstance(va, ast.AST) else va) != (ast.dump(vb) if isinstance(vb, ast.AST) else vb): diffs.append((va, vb))
    if len(diffs) == 1 and isinstance(diffs[0][0], ast.AST) and isinstance(diffs[0][1], ast.AST):
        if isinstance(diffs[0][0], (ast.operator, ast.cmpop, ast.boolop, ast.unaryop, ast.Name, ast.Constant)): return na, nb
        return _par_minimo(diffs[0][0], diffs[0][1])
    return na, nb

def _substituir_no_por_idx(tree, idx, novo):
    if novo is None:
        return False
    nodes = list(ast.walk(tree))
    alvo = nodes[idx]
    for p in nodes:
        for f in p._fields:
            v = getattr(p, f)
            if v is alvo: setattr(p, f, novo); return True
            if isinstance(v, list):
                for i, e in enumerate(v):
                    if e is alvo: v[i] = novo; return True
    return False

class DestiladorAST:
    # (Metodos mantidos iguais...)
    def __init__(self, db_path=Path("_mea_distilled_patterns.json")):
        self.db_path = Path(db_path)
        self.padroes = []
        self._load()
    def _load(self):
        if self.db_path.exists():
            try:
                bruto = json.loads(self.db_path.read_text(encoding="utf-8-sig"))
                vistos = {}
                for r in bruto:
                    rid = r.get("rid")
                    if not rid:
                        continue
                    if rid not in vistos:
                        vistos[rid] = r
                    else:
                        vistos[rid]["usos"] = vistos[rid].get("usos", 1) + r.get("usos", 1)
                self.padroes = list(vistos.values())
            except:
                self.padroes = []
    def save(self):
        self.db_path.write_text(json.dumps(self.padroes[-300:], indent=2, ensure_ascii=False), encoding="utf-8")
    def destilar_e_salvar(self, antes, depois, origem="TRIAL", features=None, erro_txt=None):
        ta, tb = ast.parse(antes), ast.parse(depois)
        sa, sb = _par_minimo(ta, tb)
        if ast.dump(sa) == ast.dump(sb): return None
        vm, nid = {}, [0]
        tpl_a, tpl_b = _serializar_ast(sa, vm, nid), _serializar_ast(sb, vm, nid)
        rid = hashlib.sha1((json.dumps(tpl_a)+json.dumps(tpl_b)).encode()).hexdigest()[:10]
        for r in self.padroes:
            if r.get("rid") == rid:
                r["usos"] = r.get("usos", 1) + 1
                self.save()
                return r
        reg = {"rid": rid, "origem": origem, "exemplo_antes": ast.unparse(sa), "exemplo_depois": ast.unparse(sb), "tpl_a": tpl_a, "tpl_b": tpl_b, "features": features or [], "usos": 1}
        self.padroes.append(reg); self.save(); return reg
    def gerar_candidatos(self, codigo, ignorar_asserts=True, erro_txt=None, qrag=None):
        tree = ast.parse(codigo)
        nodes = list(ast.walk(tree))
        cands = []
        for r in self.padroes:
            for idx, n in enumerate(nodes):
                binds = {}
                if _match_tpl(r["tpl_a"], n, binds):
                    novo = _inst_tpl(r["tpl_b"], binds)
                    if novo is None:
                        continue
                    t2 = copy.deepcopy(tree)
                    if _substituir_no_por_idx(t2, idx, novo):
                        try:
                            ast.fix_missing_locations(t2)
                            cands.append((ast.unparse(t2), r["rid"], "distill"))
                        except Exception:
                            continue
        return cands

class OllamaTeacher:
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip("/")
    def detectar_modelo(self) -> str | None:
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=1.2) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                modelos = [m["name"] for m in data.get("models", [])]
                return modelos[0] if modelos else None
        except: return None
    def propor_correcao(self, codigo_bugado: str, erro: str, modelo: str | None = None) -> str | None:
        mod = modelo or self.detectar_modelo()
        if not mod: return None
        # ... (seu codigo de consulta ollama aqui) ...
        return None
