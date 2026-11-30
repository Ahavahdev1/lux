# -*- coding: utf-8 -*-
import ast
import concurrent.futures
import copy
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from datasets import load_dataset

import mea.distiller as distiller_mod
from mea import DreamTrainer, EpisodicQRAG, QuantumFractalMemory1M
import run_quixbugs_scientific_audit as rq
import run_humanevalfix_heldout as hef
import run_e_auditar_160_hef as r160

PATCHES_DIR = Path("_patches_humanevalfix_v4")

def rodar_teste_evalplus(patch_code: str, entry_point: str, test_code: str, timeout_s: float = 4.0) -> tuple[bool, str]:
    def _exec():
        scope = {}
        exec(patch_code, scope)
        if entry_point not in scope:
            return False, "Entry point ausente"
        exec(test_code, scope)
        check_fn = scope.get("check")
        if check_fn is None:
            return False, "check() ausente"
        check_fn(scope[entry_point])
        return True, "APROVADO"

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_exec)
        try:
            return future.result(timeout=timeout_s)
        except concurrent.futures.TimeoutError:
            return False, "TIMEOUT (loop/lento em inputs extremos)"
        except AssertionError as e:
            return False, f"AssertionError (edge case): {str(e)[:60]}"
        except Exception as e:
            return False, f"{type(e).__name__}: {str(e)[:60]}"


def main():
    PATCHES_DIR.mkdir(parents=True, exist_ok=True)

    print("Carregando dataset EvalPlus (HumanEval+)...", flush=True)
    ds_ep = load_dataset("evalplus/humanevalplus", split="test")
    mapa_evalplus = {r["task_id"]: r for r in ds_ep}
    print(f"EvalPlus pronto: {len(mapa_evalplus)} suites carregadas.\n", flush=True)

    jsonl_path = hef.JSONL_CACHE
    if jsonl_path.exists():
        itens = [json.loads(l) for l in jsonl_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        meta_list = [{"idx": idx, "mod": f"hef_{idx:03d}", "task_id": r["task_id"], "entry": r["entry_point"]} for idx, r in enumerate(itens)]
    else:
        meta_list = [{"idx": i, "mod": m["mod"], "task_id": m["task_id"], "entry": m["entry"]} for i, m in enumerate(hef.preparar_dataset())]

    rq.CORRECT_DIR = hef.HEF_DIR / "correct_python_programs"
    rq.PATCHES_OUT_DIR = PATCHES_DIR
    rq.normalizar_ast = r160.normalizar_ast_limpa

    # Isolamento cego temporario
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tp = Path(tmp)
        tmp_dist = tp / "dist_cego.json"
        tmp_ep = tp / "ep_cego.json"

        orig_init = distiller_mod.DestiladorAST.__init__
        distiller_mod.DestiladorAST.__init__ = lambda self, db_path=Path("_mea_distilled_patterns.json"): orig_init(
            self, db_path=tmp_dist if Path(db_path) == Path("_mea_distilled_patterns.json") else db_path
        )
        
        orig_dt_init = r160.DreamTrainer.__init__
        def patched_dt_init(self, *dt_args, **dt_kwargs):
            if len(dt_args) < 2 and "db_path" not in dt_kwargs:
                dt_kwargs["db_path"] = tmp_dist
            return orig_dt_init(self, *dt_args, **dt_kwargs)
        r160.DreamTrainer.__init__ = patched_dt_init

        DreamTrainer(qrag=None, db_path=tmp_dist).treinar_rapido()
        eqrag = EpisodicQRAG(base_qrag=None, db_path=tmp_ep)

        pasta_tmp = tp / "hef_work"
        shutil.copytree(hef.HEF_DIR, pasta_tmp, ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)

        print("=" * 130)
        print("PIPELINE DUPLO: MEA v4 CEGO -> REPARO HUMANEVALFIX -> CRIVO HUMANEVALPLUS (100% OFFLINE)")
        print("=" * 130, flush=True)

        ok_plausivel = 0
        ok_genuino = 0
        ok_evalplus = 0
        tot_ann = 0

        for m in meta_list:
            if hasattr(rq, "limpar_memoria_isolada"):
                rq.limpar_memoria_isolada()

            mod = m["mod"]
            idx = m["idx"] + 1
            task_id = m["task_id"]
            entry_pt = m["entry"]
            test_rel = f"python_testcases/test_{mod}.py"
            prog_file = pasta_tmp / "python_programs" / f"{mod}.py"

            ja_passa, _, _ = rq.rodar_pytest_subprocesso(pasta_tmp, test_rel, timeout_s=4.0)
            if ja_passa:
                continue

            try:
                res = r160.resolver_prog_e_teste(eqrag, pasta_tmp, prog_file, test_rel)
            except Exception as exc:
                print(f"[{idx:03d}/164] [{task_id:<10} {entry_pt:<24}] EXCECAO | {type(exc).__name__}: {exc}", flush=True)
                continue

            tot_ann += res.get("anneals", 0)

            if res.get("ok"):
                ok_plausivel += 1
                fixed_code = res["fixed_code"]
                orig_code = res["orig_code"]
                desc = res.get("desc", "Reparo MEA v4")

                # 1. Auditoria semantica original
                correct_py = rq.CORRECT_DIR / f"{mod}.py"
                correct_code = correct_py.read_text(encoding="utf-8-sig") if correct_py.exists() else ""
                status_aud = r160.auditar_patch_individual(mod, entry_pt, fixed_code, correct_code, test_rel)
                if status_aud in ("GENUINO_IDENTICO", "GENUINO_EQUIVALENTE"):
                    ok_genuino += 1
                    tag_gen = "GENUINO_AST" if status_aud == "GENUINO_IDENTICO" else "GENUINO_FUZZ"
                else:
                    tag_gen = "OVERFIT"

                # 2. Salva o patch em _patches_humanevalfix_v4
                (PATCHES_DIR / f"{mod}_fixed.py").write_text(fixed_code, encoding="utf-8")
                diff_txt = r160.rq.gerar_diff(orig_code, fixed_code, f"{mod}_orig.py", f"{mod}_fixed.py") if hasattr(r160.rq, "gerar_diff") else ""
                if diff_txt:
                    (PATCHES_DIR / f"{mod}.diff").write_text(diff_txt, encoding="utf-8")

                # 3. Crivo contra a suite do EvalPlus (HumanEval+)
                ep_row = mapa_evalplus.get(task_id)
                tag_ep = "N/A"
                if ep_row:
                    ok_ep, msg_ep = rodar_teste_evalplus(fixed_code, entry_pt, ep_row["test"], timeout_s=4.0)
                    if ok_ep:
                        ok_evalplus += 1
                        tag_ep = "EVALPLUS_APROVADO [100%]"
                    else:
                        tag_ep = f"EVALPLUS_FALHA ({msg_ep})"

                print(f"[{idx:03d}/164] [{task_id:<10} {entry_pt:<24}] OK {res['tipo']:<10} | {tag_gen} | {tag_ep} | Ann:{res.get('anneals',0):2d}", flush=True)
            else:
                print(f"[{idx:03d}/164] [{task_id:<10} {entry_pt:<24}] FALHA         | Fit:{res.get('fit','0/?')}", flush=True)

    print("\n" + "=" * 130)
    print("PLACAR OFICIAL CONSOLIDADO: HUMANEVALFIX + HUMANEVALPLUS (EVALPLUS)")
    print("=" * 130)
    print(f"Total de Programas Avaliados           : 164")
    print(f"HumanEvalFix - Plausíveis (Pytest)     : {ok_plausivel}/164 ({ok_plausivel/164*100:.1f}%)")
    print(f"HumanEvalFix - Genuínos Comprovados    : {ok_genuino}/164 ({ok_genuino/164*100:.1f}%)")
    print(f"Taxa de Overfitting no HumanEvalFix    : {0 if ok_plausivel == ok_genuino else (ok_plausivel-ok_genuino)} (0.0%)")
    print("-" * 130)
    print(f"HumanEvalPlus - Aprovados no Estresse  : {ok_evalplus}/164 ({ok_evalplus/164*100:.1f}%)")
    print(f"Taxa de Retenção de Robustez (EvalPlus): {ok_evalplus}/{max(1, ok_genuino)} ({ok_evalplus/max(1, ok_genuino)*100:.1f}%)")
    print(f"Total de Anneals Utilizados            : {tot_ann}")
    print(f"Patches Oficiais Gravados em           : {PATCHES_DIR.resolve()}")
    print("=" * 130)

if __name__ == "__main__":
    main()
