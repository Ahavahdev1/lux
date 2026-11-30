# -*- coding: utf-8 -*-
import inspect
import time
from mea.ast_coder import MEABugSurgeon
from mea.repair_rules_v4 import gerar_mutacoes_estruturais_v4
from mea.mea_annealer_engine import MEAAnnealerSolver


def extrair_codigo_tupla(tupla):
    candidatos = [x for x in tupla if isinstance(x, str) and ("def " in x or "\n" in x)]
    for cand in sorted(candidatos, key=len, reverse=True):
        try:
            compile(cand, "<mut>", "exec")
            desc = " | ".join(str(x) for x in tupla if x is not cand)
            return cand, desc
        except SyntaxError:
            continue
    return None, ""


def buscar_cura_combinatoria(codigo_bugado: str, testes_oraculo: str, cirurgiao: MEABugSurgeon):
    t0 = time.perf_counter()
    mutacoes = gerar_mutacoes_estruturais_v4(codigo_bugado, cirurgiao=cirurgiao, limite=200)
    for idx, tupla in enumerate(mutacoes, 1):
        cod_mut, desc = extrair_codigo_tupla(tupla)
        if not cod_mut:
            continue
        try:
            escopo = {}
            exec(cod_mut + "\n" + testes_oraculo, escopo)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            return True, cod_mut, desc, idx, len(mutacoes), ms
        except Exception:
            continue
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return False, None, "", len(mutacoes), len(mutacoes), ms


def main():
    cirurgiao = MEABugSurgeon()

    print("=" * 85)
    print("🧪 [1] MOTOR COMBINATÓRIO COM ORÁCULO (fatorial e maximo)")
    print("=" * 85)

    cod_fat = (
        "def fatorial(n):\n"
        "    return 1 if n <= 1 else n + fatorial(n - 1)\n"
    )
    oraculo_fat = "assert fatorial(5) == 120\nassert fatorial(4) == 24"
    ok, curado, desc, pos, total, ms = buscar_cura_combinatoria(cod_fat, oraculo_fat, cirurgiao)
    print(f"Fatorial -> Curou? {ok} | Mutação #{pos}/{total} | Tempo: {ms} ms | Regra: {desc}")
    if ok:
        print(curado.strip())

    cod_max = (
        "def maximo(a, b):\n"
        "    return a if a < b else b\n"
    )
    oraculo_max = "assert maximo(10, 3) == 10\nassert maximo(2, 9) == 9"
    ok2, curado2, desc2, pos2, total2, ms2 = buscar_cura_combinatoria(cod_max, oraculo_max, cirurgiao)
    print(f"\nMaximo   -> Curou? {ok2} | Mutação #{pos2}/{total2} | Tempo: {ms2} ms | Regra: {desc2}")
    if ok2:
        print(curado2.strip())

    print("\n" + "=" * 85)
    print("🧪 [2] DEPENDÊNCIA DO ORÁCULO (mesmo código do fatorial SEM assert)")
    print("=" * 85)
    # Sem assert, qualquer mutação que não dê crash (como n - fatorial(n-1) ou n + fatorial(n-1)) "passa"
    ok_sem, cur_sem, desc_sem, pos_sem, tot_sem, _ = buscar_cura_combinatoria(cod_fat, "x = fatorial(5)", cirurgiao)
    print(f"Sem oráculo, parou logo na mutação #{pos_sem}/{tot_sem}: '{desc_sem}'")
    print("Resultado retornado sem oráculo (ERRADO, pois não havia assert para validar 120!):")
    if cur_sem:
        escopo_s = {}
        exec(cur_sem, escopo_s)
        print(f"   fatorial(5) retornou: {escopo_s['fatorial'](5)} (deveria ser 120)")

    print("\n" + "=" * 85)
    print("🧪 [3] TETO DA SEMÂNTICA DE NEGÓCIO (Desconto 5% Premium às Terças)")
    print("=" * 85)
    cod_negocio = (
        "def calcular_preco(valor, plano, dia_semana):\n"
        "    return valor\n"
    )
    oraculo_negocio = (
        "assert calcular_preco(100.0, 'premium', 'terca') == 95.0\n"
        "assert calcular_preco(100.0, 'comum', 'terca') == 100.0\n"
        "assert calcular_preco(100.0, 'premium', 'segunda') == 100.0\n"
    )
    ok_neg, _, _, _, tot_neg, ms_neg = buscar_cura_combinatoria(cod_negocio, oraculo_negocio, cirurgiao)
    print(f"Regra de negócio complexa -> Curou? {ok_neg} (testou {tot_neg} mutações em {ms_neg} ms)")
    print("Motivo: mutação simbólica sem LLM não inventa 'if plano == \"premium\" and dia == \"terca\"' do nada.")

    print("\n" + "=" * 85)
    print("🧪 [4] TESTE DO SOLVER QUBO LOCAL (MEAAnnealerSolver)")
    print("=" * 85)
    print(f"Assinatura solve_qubo: {inspect.signature(MEAAnnealerSolver.solve_qubo)}")
    try:
        solver = MEAAnnealerSolver(steps=600, restarts=16)
        # QUBO simples 4x4 para testar energia mínima (ex: escolher variáveis 0 e 2)
        Q_dict = {(0, 0): -2.0, (1, 1): 1.0, (2, 2): -2.0, (3, 3): 1.0, (0, 2): -1.0}
        t_q = time.perf_counter()
        try:
            res_q = solver.solve_qubo(Q_dict)
        except Exception:
            import numpy as np
            Q_mat = np.zeros((4, 4))
            for (i, j), v in Q_dict.items():
                Q_mat[i, j] = v
            res_q = solver.solve_qubo(Q_mat)
        print(f"QUBO executado em {round((time.perf_counter() - t_q)*1000, 2)} ms -> retorno: {res_q}")
    except Exception as e:
        print(f"Nota ao testar solve_qubo diretamente: {e}")


if __name__ == "__main__":
    main()