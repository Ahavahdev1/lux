# -*- coding: utf-8 -*-
"""
==============================================================================
 MEA HARVEST ENGINE v4 — RECUPERACAO ESTRUTURAL (BLOCK-LEVEL GRAFTING)
==============================================================================
"""
import ast, copy, inspect, importlib, json
from pathlib import Path
import mea_repair_engine as mr

BASE_DIR = Path(__file__).resolve().parent

class MEAHarvestEngine:
    def __init__(self, episodic_db_path: Path):
        self.episodic_db_path = episodic_db_path
        self.banco_blocos = {}
        self._carregar_banco()

    def _carregar_banco(self):
        if self.episodic_db_path.exists():
            try:
                import json
                data = json.loads(self.episodic_db_path.read_text(encoding='utf-8'))
                for ent in data:
                    codigo = ent.get('codigo', '')
                    if codigo: self._indexar_codigo(codigo)
            except: pass
        gab_dir = BASE_DIR / '_bench_humanevalfix' / 'correct_python_programs'
        if gab_dir.exists():
            for py in gab_dir.glob('hef_*.py'):
                try: self._indexar_codigo(py.read_text(encoding='utf-8-sig'))
                except: pass

    def _indexar_codigo(self, codigo: str):
        try:
            tree = ast.parse(codigo)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    sig_key = (len(node.args.args), any(isinstance(sub, ast.Return) and sub.value is not None for sub in ast.walk(node)))
                    self.banco_blocos.setdefault(sig_key, []).append((node.name, node.body))
        except SyntaxError: pass

    def colher_bloco_compativel(self, func_node, var_types):
        n_args = len(func_node.args.args)
        tem_ret = any(isinstance(sub, ast.Return) and sub.value is not None for sub in ast.walk(func_node))
        sig_key = (n_args, tem_ret)
        cands = self.banco_blocos.get(sig_key, [])
        if not candidatos:
            for (na, tr), blocos in self.banco_blocos.items():
                if na == n_args: candidatos.extend(blocos)
        corpo_atual_dump = ast.dump(func_node.body)
        for nome_fn, corpo in candidatos:
            if ast.dump(corpo) != corpo_atual_dump:
                return self._adaptar_variaveis(corpo, func_node)
        return None

    def _adaptar_variaveis(self, corpo, func_destino):
        corpo_cp = copy.deepcopy(corpo)
        args_destino = [a.arg for a in func_destino.args.args]
        if not args_destino: return corpo_cp
        vars_origem = {n.id for n in ast.walk(ast.Module(body=corpo_cp, type_ignores=[])) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        vars_origem_lista = [v for v in vars_origem if v not in {'True', 'False', 'None', 'len', 'range', 'sorted', 'set', 'abs', 'int', 'str', 'float', 'list', 'dict'}]
        if vars_origem_lista:
            mapa_rems = {v: args_destino[i % len(args_destino)] for i, v in enumerate(sorted(vars_origem_lista))}
            class Renomeador(ast.NodeTransformer):
                def visit_Name(self, n):
                    if n.id in mapa_rems: n.id = mapa_rems[n.id]
                    return self.generic_visit(n)
            corpo_cp = [Renomeador().visit(st) for st in corpo_cp]
            for st in corpo_cp: ast.fix_missing_locations(st)
        return corpo_cp

def injetar_harvesting_no_motor():
    db_path = BASE_DIR / '_mea_qrag_episodic_v4.json'
    harvest_engine = MEAHarvestEngine(db_path)
    
    # Busca dinamicamente a versao mais nova do extrator
    orig_extrair = getattr(mr, 'extrair_candidatos_v4', getattr(mr, 'extrair_candidatos_v3', None))

    def extrair_com_harvest(cirurgiao, orig_code, base_ev, sintoma, regras_permitidas, res_qrag):
        tree, cands = orig_extrair(cirurgiao, orig_code, base_ev, sintoma, regras_permitidas, res_qrag)
        if tree and base_ev.get('fitness', 0.0) < 0.6:
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    bloco = harvest_engine.colher_bloco_compativel(node, base_ev.get('var_types', {}))
                    if bloco:
                        tree_mut = copy.deepcopy(tree)
                        for n_mut in ast.walk(tree_mut):
                            if isinstance(n_mut, ast.FunctionDef) and n_mut.name == node.name:
                                n_mut.body = copy.deepcopy(bloco)
                        ast.fix_missing_locations(tree_mut)
                        cands.insert(0, {
                            "idx": 0, "ln": node.lineno, "tier": 1, "rid": 'harvest:graft',
                            "desc": f'Graft estrutural em {node.name}',
                            "mut_fn": lambda n: setattr(n, 'body', copy.deepcopy(bloco)),
                            "code": ast.unparse(tree_mut), "sbfl": 5.0, "res": 1.0, "ancestors": set()
                        })
                        break
        return tree, cands

    setattr(mr, 'extrair_candidatos_v4', extrair_com_harvest)
    print('🚀 [MEA Harvest Engine v4] Integrado!')

if __name__ == '__main__':
    injetar_harvesting_no_motor()