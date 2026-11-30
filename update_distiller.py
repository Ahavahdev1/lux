# -*- coding: utf-8 -*-
import ast, copy, json, hashlib, re

def _inst_tpl(tpl, bindings):
    if isinstance(tpl, list): return [_inst_tpl(x, bindings) for x in tpl]
    if not isinstance(tpl, dict): return tpl
    if "_builtin" in tpl: return ast.Name(id=tpl["_builtin"], ctx=getattr(ast, tpl.get("_ctx", "Load"))())
    if "_var" in tpl:
        # PROTECAO TOTAL: Se nao esta no binding, retorna None e o loop descarta o candidato
        if tpl["_var"] not in bindings: return None
        return ast.Name(id=bindings[tpl["_var"]], ctx=getattr(ast, tpl.get("_ctx", "Load"))())
    if "_type" in tpl:
        cls = getattr(ast, tpl["_type"])
        kw = {}
        for k, v in tpl.items():
            if k not in ("_type", "_ctx"):
                res = _inst_tpl(v, bindings)
                if res is None: return None # Propaga falha
                kw[k] = res
        if "ctx" in cls._fields: kw["ctx"] = getattr(ast, tpl.get("_ctx", "Load"))()
        return cls(**kw)
    return tpl

# Sobrescreve o distiller.py no disco
import mea.distiller as dist
# (Apenas para garantir que o resto do arquivo seja mantido, vamos sobrescrever apenas o metodo problemático)
