# -*- coding: utf-8 -*-
"""
MEA Dream Trainer — Auto-Sabotagem + Features Universais + Indexacao Q-RAG
Aprende padroes estruturais fora dos benchmarks e indexa por sintoma de erro/saida.
"""
import ast
import copy
import re
from pathlib import Path

from mea.distiller import DestiladorAST, _substituir_no_por_idx

FUNCOES_SAUDAVEIS_COFRE = [
    (
        "vault:diferenca_abs",
        "def dif_pos(x, y):\n    return abs(x - y)",
        [("dif_pos(3, 10)", 7), ("dif_pos(10, 3)", 7)],
    ),
    (
        "vault:unicos_ord",
        "def limpar_ord(seq):\n    return sorted(set(seq))",
        [("limpar_ord([3, 1, 2, 1])", [1, 2, 3]), ("limpar_ord(['b', 'a', 'b'])", ["a", "b"])],
    ),
    (
        "vault:divisao_lotes",
        "def qtd_lotes(total, cap):\n    return total // cap",
        [("qtd_lotes(10, 3)", 3), ("qtd_lotes(9, 4)", 2)],
    ),
    (
        "vault:piso_zero",
        "def saldo_min_zero(base, gasto):\n    return max(0, base - gasto)",
        [("saldo_min_zero(10, 15)", 0), ("saldo_min_zero(20, 5)", 15)],
    ),
]


def _extrair_got_expected_de_erro(erro_txt: str | None) -> tuple[bool, object, object]:
    if not erro_txt:
        return False, None, None
    linha0 = erro_txt.splitlines()[0].strip()
    m = re.search(r"assert\s+(.+?)\s*==\s*([^\n]+)$", linha0)
    if not m:
        return False, None, None
    try:
        got = ast.literal_eval(m.group(1).strip())
        exp = ast.literal_eval(m.group(2).strip())
        return True, got, exp
    except Exception:
        return False, None, None


def extrair_features_universais(
    codigo: str,
    erro: str | None = None,
    atual=None,
    esperado=None,
) -> list[str]:
    feats = []
    if erro:
        feats.append("err_" + re.sub(r"[^a-zA-Z0-9_]+", "_", erro.split(":")[0].strip()).strip("_"))
    else:
        feats.append("err_WrongOutput")

    if esperado is None and erro:
        ok_parse, got_p, exp_p = _extrair_got_expected_de_erro(erro)
        if ok_parse:
            atual, esperado = got_p, exp_p

    if esperado is not None:
        if type(atual) is not type(esperado):
            feats.append(f"tipo_{type(atual).__name__}_esperado_{type(esperado).__name__}")
        if isinstance(atual, (int, float)) and isinstance(esperado, (int, float)) and not isinstance(atual, bool) and not isinstance(esperado, bool):
            if atual < 0 <= esperado:
                feats.append("num_neg_quando_esperado_nao_neg")
            if abs(atual - esperado) == 1:
                feats.append("off_by_one")
            elif atual > esperado:
                feats.append("num_maior_que_esperado")
            elif atual < esperado:
                feats.append("num_menor_que_esperado")
        elif isinstance(atual, (list, tuple, str)) and isinstance(esperado, (list, tuple, str)):
            if len(atual) != len(esperado):
                feats.append("seq_len_diferente")
            if isinstance(atual, list) and len(atual) > len(set(map(repr, atual))) and len(esperado) == len(set(map(repr, esperado))):
                feats.append("seq_tem_duplicatas")
            try:
                if atual != sorted(atual) and esperado == sorted(esperado):
                    feats.append("seq_nao_ordenada")
            except Exception:
                pass
            if atual == esperado[::-1]:
                feats.append("seq_invertida")

    try:
        tree = ast.parse(codigo)
        for n in ast.walk(tree):
            if isinstance(n, ast.BinOp):
                feats.append(f"ast_bin_{type(n.op).__name__.lower()}")
            elif isinstance(n, ast.Compare):
                feats.append(f"ast_cmp_{type(n.ops[0]).__name__.lower()}")
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                if n.func.id in ("list", "set", "sorted", "len", "max", "min", "abs", "sum", "range"):
                    feats.append(f"ast_call_{n.func.id}")
            elif isinstance(n, (ast.For, ast.While)):
                feats.append(f"ast_{type(n).__name__.lower()}")
            elif isinstance(n, ast.Slice):
                feats.append("ast_slice")
    except SyntaxError:
        pass

    vistos = []
    for f in feats:
        if f and f not in vistos:
            vistos.append(f)
    return vistos


def _sabotar_universal(codigo_ok: str) -> list[str]:
    tree = ast.parse(codigo_ok)
    nodes = list(ast.walk(tree))
    out = []
    for idx, n in enumerate(nodes):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            if n.func.id in ("abs", "sorted", "set"):
                t2 = copy.deepcopy(tree)
                if _substituir_no_por_idx(t2, idx, copy.deepcopy(n.args[0])):
                    ast.fix_missing_locations(t2)
                    out.append(ast.unparse(t2))
            if n.func.id == "sorted" and isinstance(n.args[0], ast.Call) and isinstance(n.args[0].func, ast.Name) and n.args[0].func.id == "set":
                t2 = copy.deepcopy(tree)
                alvo = list(ast.walk(t2))[idx]
                alvo.func.id = "list"
                alvo.args = [copy.deepcopy(n.args[0].args[0])]
                ast.fix_missing_locations(t2)
                out.append(ast.unparse(t2))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "max" and len(n.args) == 2:
            for keep in (0, 1):
                t2 = copy.deepcopy(tree)
                if _substituir_no_por_idx(t2, idx, copy.deepcopy(n.args[keep])):
                    ast.fix_missing_locations(t2)
                    out.append(ast.unparse(t2))
        if isinstance(n, ast.BinOp):
            trocas = {ast.FloorDiv: ast.Div, ast.Div: ast.FloorDiv, ast.Add: ast.Sub, ast.Sub: ast.Add}
            if type(n.op) in trocas:
                t2 = copy.deepcopy(tree)
                list(ast.walk(t2))[idx].op = trocas[type(n.op)]()
                ast.fix_missing_locations(t2)
                out.append(ast.unparse(t2))
    return list(dict.fromkeys(out))


class DreamTrainer:
    def __init__(self, qrag=None, db_path: Path | str = Path("_mea_distilled_patterns.json")):
        self.qrag = qrag
        self.destilador = DestiladorAST(db_path=db_path)

    def treinar_rapido(self) -> int:
        aprendidos = 0
        for nome, cod_ok, casos in FUNCOES_SAUDAVEIS_COFRE:
            for cod_sab in _sabotar_universal(cod_ok):
                ns = {}
                falhou = False
                erro_obs, atual_obs, exp_obs = None, None, None
                try:
                    exec(compile(cod_sab, "<dream>", "exec"), ns)
                    for call_expr, exp_val in casos:
                        got = eval(compile(call_expr, "<dream_ev>", "eval"), ns)
                        if got != exp_val:
                            falhou = True
                            atual_obs, exp_obs = got, exp_val
                            break
                except Exception as e:
                    falhou = True
                    erro_obs = f"{type(e).__name__}: {e}"
                if not falhou:
                    continue
                feats = extrair_features_universais(cod_sab, erro_obs, atual_obs, exp_obs)
                reg = self.destilador.destilar_e_salvar(cod_sab, cod_ok, origem=nome, features=feats)
                if reg:
                    aprendidos += 1
                    if self.qrag is not None and hasattr(self.qrag, "remember"):
                        try:
                            self.qrag.remember(f"dream::{reg.get('rid', '')}::{nome}", f"RID={reg.get('rid', '')} | {' '.join(feats)}")
                        except Exception:
                            pass
        return aprendidos
