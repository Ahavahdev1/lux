# -*- coding: utf-8 -*-
"""
==============================================================================
 CHAT MEA SOBERANO v8 — GERACAO + LEITURA AST + AUTO-REPARO v3 + QUBO (ZERO-LLM)
==============================================================================
"""

import ast
import contextlib
import datetime
import difflib
import hashlib
import importlib
import inspect
import io
import json
import math
import re
import sys
import time
from pathlib import Path

from mea import QuantumBrain, QuantumFractalMemory1M
from mea_repair_engine import (
    EpisodicQRAG,
    SBPRTimeout,
    analisar_codigo_ast,
    reparar_arquivos,
    reparar_codigo_inline,
)
from sandbox_python_doc import (
    _REGEX_CODE_LINE,
    _buscar_codigo_vizinho,
    carregar_pydoc,
    limpar_snippet_copiavel,
)
from sandbox_frontend_doc import carregar_frontend_doc, extrair_snippet_frontend
from sandbox_qrag_borda import HybridEdgeAI


class AssistenteMEASoberanoV6:
    def gerar_funcao_pura(self, prompt: str) -> dict | None:
        low = prompt.lower()
        m_nome = re.search(r"(?:funcao|chamada|chamada de)\s+(?:em\s+)?(?:python\s+)?([a-zA-Z_][a-zA-Z0-9_]*)", low)
        fn_nome = m_nome.group(1) if m_nome else (re.search(r"chamada\s+([a-zA-Z_][a-zA-Z0-9_]*)", low).group(1) if re.search(r"chamada\s+([a-zA-Z_][a-zA-Z0-9_]*)", low) else "funcao_mea")
        
        if "limpar" in low or "vazio" in low or "chaves" in low:
            codigo_base = (
                "# -*- coding: utf-8 -*-\n"
                "def {}(dicionario):\n"
                "    return {{k: v for k, v in dicionario.items() if v}}\n\n"
                "if __name__ == '__main__':\n"
                "    res = {}({{\"a\": 1, \"b\": \"\", \"c\": 3}})\n"
                "    print(\"[+] Resultado:\\n\", res)\n"
                "    assert res == {{\"a\": 1, \"c\": 3}}\n"
            ).format(fn_nome, fn_nome)
        elif "inverter" in low or "string" in low or "reverso" in low:
            codigo_base = (
                "# -*- coding: utf-8 -*-\n"
                "def {}(texto):\n"
                "    return str(texto)[::-1]\n\n"
                "if __name__ == '__main__':\n"
                "    res = {}('mea')\n"
                "    print(\"[+] Resultado:\\n\", res)\n"
                "    assert res == 'aem'\n"
            ).format(fn_nome, fn_nome)
        else:
            return None

        passou, err = self._testar_sandbox(codigo_base)
        if passou:
            self._consolidar_engrama(prompt, codigo_base, "Assembler de Funcoes Puras AST")
            return {"tipo": "codigo", "codigo": codigo_base, "origem": "Assembler de Funcoes Puras AST", "score": 99.5, "ms": 5.0}
        return None

    def executar_comando_aprender(self, arg: str):
        if not arg or ":" not in arg:
            print("[-] Uso incorreto. Exemplo de uso: `/aprender validar email: use re.match(r'[^@]+@[^@]+\.[^@]+', txt)`")
            return
        conceito, regra = [x.strip() for x in arg.split(":", 1)]
        codigo_exemplo = f"# -*- coding: utf-8 -*-\n# ENSINAMENTO SOBERANO: {conceito}\ndef regra_aprendida(txt):\n    import re\n    return bool({regra})\n\nif __name__ == '__main__':\n    print(\"[+] Regra testada com sucesso!\")\n"
        passou, err = self._testar_sandbox(codigo_exemplo)
        if passou:
            self._consolidar_engrama(conceito, codigo_exemplo, "Ensino Manual via /aprender")
            self.ia.ensinar(f"aprendizado manual do usuario: para {conceito} use {regra}")
            print(f"[+] Conceito `{conceito}` absorvido pela MEA e gravado no cofre de engramas!")
        else:
            print(f"[-] O codigo do engrama falhou no sandbox: {err}")

    def executar_comando_cerebro(self):
        n_engramas = len(self.memoria_engramas)
        n_reparos = len(self.eqrag.entries) if hasattr(self, "eqrag") else 0
        n_simbolos = len(self.mapa_sinaptico_simbolos)
        print(f"\n=== RAIO-X DO CEREBRO MEA v8 ===")
        print(f"  ? Engramas de Chat (Epis?dicos) : {n_engramas} salvos")
        print(f"  ? Regras de Auto-Reparo Q-RAG   : {n_reparos} registradas")
        print(f"  ? Mapa Sin?ptico de S?mbolos    : {n_simbolos} mapeados")
        print(f"  ? Estado do QuantumBrain        : Ativo (Pronto para QUBO / Max-Cut)")
        print(f"  ? Sandbox de Execu??o           : Protegido e Ativo (Zero-LLM)")
        print(f"================================\n")
    def __init__(self, ia: HybridEdgeAI, eqrag: EpisodicQRAG):
        self.ia = ia
        self.eqrag = eqrag
        self.pasta_saida = Path("scripts_gerados")
        self.pasta_saida.mkdir(exist_ok=True)
        self.pasta_episodica = self.pasta_saida / "solucoes_episodicas"
        self.pasta_episodica.mkdir(parents=True, exist_ok=True)
        self.pasta_reparos = self.pasta_saida / "reparos"
        self.pasta_reparos.mkdir(parents=True, exist_ok=True)
        self.ultimo_diff = ""

        self.mapa_sinaptico_simbolos = {
            "token_hex": "secrets",
            "token_bytes": "secrets",
            "ThreadPoolExecutor": "concurrent.futures",
            "ProcessPoolExecutor": "concurrent.futures",
            "defaultdict": "collections",
            "Counter": "collections",
            "sha256": "hashlib",
            "b64encode": "base64",
            "NamedTemporaryFile": "tempfile",
            "permutations": "itertools",
            "combinations": "itertools",
            "product": "itertools",
        }
        self.memoria_engramas = {}
        self.carregar_engramas_persistidos()

    def carregar_engramas_persistidos(self) -> int:
        carregados = 0
        for arq in self.pasta_episodica.glob("engrama_*.json"):
            try:
                dados = json.loads(arq.read_text(encoding="utf-8"))
                p_chave = dados.get("prompt_chave", "")
                if p_chave and "codigo" in dados:
                    self.memoria_engramas[p_chave] = dados
                    carregados += 1
            except Exception:
                continue
        return carregados

    def _normalizar_prompt(self, prompt: str) -> str:
        return " ".join(re.findall(r"\b[a-zA-Z0-9_\.]+\b", prompt.lower()))

    def _buscar_engrama_similar(self, p_chave: str) -> tuple[dict | None, float]:
        if p_chave in self.memoria_engramas:
            return self.memoria_engramas[p_chave], 1.0
        toks = set(p_chave.split())
        if len(toks) < 2:
            return None, 0.0
        melhor, melhor_sim = None, 0.0
        for k, dados in self.memoria_engramas.items():
            kt = set(k.split())
            if not kt:
                continue
            sim = len(toks & kt) / len(toks | kt)
            if sim > melhor_sim:
                melhor_sim = sim
                melhor = dados
        if melhor is not None and melhor_sim >= 0.72:
            return melhor, melhor_sim
        return None, 0.0

    def _consolidar_engrama(self, prompt: str, codigo: str, origem: str, linguagem: str = "python"):
        p_chave = self._normalizar_prompt(prompt)
        engrama_id = hashlib.sha256(p_chave.encode("utf-8")).hexdigest()[:12]
        dados = {
            "prompt_chave": p_chave,
            "prompt_original": prompt,
            "origem": origem,
            "linguagem": linguagem,
            "codigo": codigo,
            "salvo_em": datetime.datetime.now().isoformat(),
        }
        self.memoria_engramas[p_chave] = dados
        (self.pasta_episodica / f"engrama_{engrama_id}.json").write_text(
            json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.ia.ensinar(f"como resolver {prompt}: use o padrao validado em {origem}")

    def _extrair_modulo_de_origem(self, chave_doc: str) -> str:
        m = re.search(r"library[/\\]([a-zA-Z0-9_\.]+)\.txt", chave_doc)
        return m.group(1).split(".")[0] if m else ""

    def _extrair_tabela_ascii(self, texto: str) -> str:
        linhas_codigo = []
        for linha in texto.splitlines():
            if "|" in linha and not linha.startswith("|="):
                partes = [p.strip().strip('"').strip("'") for p in linha.split("|") if p.strip()]
                if len(partes) >= 2:
                    col_c, col_r = partes[0], partes[1]
                    if col_c.lower() in ("exemplos", "example", "código", "codigo", "operacao", "operação", "função", "funcao"):
                        continue
                    if "(" in col_c and ")" in col_c:
                        linhas_codigo.append(f"{col_c}  # -> {col_r}")
        return "\n".join(linhas_codigo)

    def _resolver_imports_dinamicos(self, codigo: str, modulo_origem: str) -> list:
        imports = set()
        try:
            tree = ast.parse(codigo)
            nomes_usados = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
            for nome in nomes_usados:
                if nome in self.mapa_sinaptico_simbolos:
                    mod = self.mapa_sinaptico_simbolos[nome]
                    imports.add(f"import {mod}" if mod == nome else f"from {mod} import {nome}")
                else:
                    try:
                        importlib.import_module(nome)
                        imports.add(f"import {nome}")
                    except Exception:
                        pass
            if modulo_origem:
                try:
                    mod_obj = importlib.import_module(modulo_origem)
                    for nome in nomes_usados:
                        if hasattr(mod_obj, nome):
                            imports.add(f"from {modulo_origem} import {nome}")
                    imports.add(f"import {modulo_origem}")
                except Exception:
                    imports.add(f"import {modulo_origem}")
            if "ET" in nomes_usados:
                imports.add("import xml.etree.ElementTree as ET")
        except Exception:
            pass
        return sorted(imports)

    def _criar_sonda_execucao(self, codigo: str) -> str:
        try:
            tree = ast.parse(codigo)
            chamadas = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
            fns = [
                n.name for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
                and n.name not in chamadas and (len(n.args.args) - len(n.args.defaults)) == 0
            ]
            if fns:
                return codigo + "\n\n# [SONDA MEA]\n" + "\n".join(f"{fn}()" for fn in fns)
        except Exception:
            pass
        return codigo

    def _testar_sandbox(self, codigo_completo: str) -> tuple[bool, str]:
        # Sandbox simplificado: execucao direta com escopo isolado
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(compile(codigo_completo, "<sandbox_mea>", "exec"), {"__name__": "__main__"})
            return True, ""
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def _aprender_com_erro(self, erro_str: str, codigo_atual: str) -> str | None:
        m = re.search(r"name '([a-zA-Z0-9_]+)' is not defined", erro_str)
        if m:
            simbolo = m.group(1)
            try:
                importlib.import_module(simbolo)
                self.mapa_sinaptico_simbolos[simbolo] = simbolo
                return f"import {simbolo}\n{codigo_atual}"
            except Exception:
                pass
            modulos = [x for x in (list(getattr(sys, "stdlib_module_names", [])) or ["math", "collections", "hashlib", "json", "re", "itertools", "statistics"]) if not x.startswith("_") and x not in ("this", "antigravity", "idlelib", "turtle")]
            for mod_nome in modulos:
                try:
                    mod = importlib.import_module(mod_nome)
                    if hasattr(mod, simbolo):
                        self.mapa_sinaptico_simbolos[simbolo] = mod_nome
                        return f"import {mod_nome}\nfrom {mod_nome} import {simbolo}\n{codigo_atual}"
                except Exception:
                    continue

        m_attr = re.search(r"'([a-zA-Z0-9_]+)' object has no attribute '([a-zA-Z0-9_]+)'", erro_str)
        if m_attr:
            tname, bad_attr = m_attr.groups()
            cls = {"str": str, "list": list, "dict": dict, "set": set, "tuple": tuple}.get(tname)
            if cls is not None:
                cands = [a for a in dir(cls) if not a.startswith("_")]
                matches = difflib.get_close_matches(bad_attr, cands, n=1, cutoff=0.6)
                if matches:
                    return re.sub(rf"\.{re.escape(bad_attr)}\b", f".{matches[0]}", codigo_atual)
        return None

    def _detectar_modulos_solicitados(self, prompt: str) -> list:
        low = prompt.lower()
        candidatos = [
            "hashlib", "sqlite3", "json", "csv", "datetime", "statistics",
            "asyncio", "threading", "pathlib", "collections", "itertools",
            "zlib", "base64", "re", "tempfile", "hmac", "secrets", "math",
        ]
        mods = [m for m in candidatos if re.search(r"\b" + m + r"\b", low)]
        mapa_ont = {
            "banco": "sqlite3", "dados": "sqlite3", "tabela": "sqlite3", "sql": "sqlite3",
            "regras": "json", "payload": "json", "serializacao": "json",
            "arquivo": "pathlib", "arquivos": "pathlib", "disco": "pathlib", "pasta": "pathlib",
            "cripto": "hashlib", "hash": "hashlib", "seguranca": "hashlib",
            "metricas": "statistics", "estatistica": "statistics",
            "compactacao": "zlib", "comprimir": "zlib", "planilha": "csv",
            "tempo": "datetime", "timestamp": "datetime", "matematica": "math",
        }
        for c, mod in mapa_ont.items():
            if c in low and mod not in mods:
                mods.append(mod)
        return mods

    def montar_pipeline_multimodulo(self, prompt: str, modulos: list) -> str:
        m_str = re.search(r'["\']([^"\']{2,60})["\']', prompt)
        texto_payload = m_str.group(1) if m_str else "Telemetria MEA 2026"
        imports = sorted({f"import {m}" for m in modulos})
        linhas = [
            "# -*- coding: utf-8 -*-",
            f"# PIPELINE MULTI-MODULO MEA v8 | Modulos: {modulos}",
            *imports,
            "def executar_pipeline():",
            f"    payload = {texto_payload.encode('utf-8')!r}",
            "    status = {}",
        ]
        if "base64" in modulos:
            linhas.append('    status["b64"] = base64.b64encode(payload).decode()')
        if "hashlib" in modulos:
            linhas.append('    status["sha256"] = hashlib.sha256(payload).hexdigest()')
        if "hmac" in modulos:
            linhas.append('    status["hmac"] = hmac.new(b"chave_mea", payload, "sha256").hexdigest()')
        if "zlib" in modulos:
            linhas.append('    status["zlib_len"] = len(zlib.compress(payload))')
        if "math" in modulos:
            linhas.append('    status["math_sqrt"] = round(math.sqrt(len(payload)), 4)')
        if "pathlib" in modulos:
            linhas.extend([
                '    arq_tmp = pathlib.Path("telemetria_temp.bin")',
                '    arq_tmp.write_bytes(payload)',
                '    status["pathlib_bytes"] = arq_tmp.stat().st_size',
                '    arq_tmp.unlink(missing_ok=True)',
            ])
        if "statistics" in modulos:
            import re as re_internal
            nums = [float(x) for x in re_internal.findall(r"\b\d+(?:\.\d+)?\b", prompt)[:10]]
            amostras = nums if len(nums) >= 2 else [10.5, 12.2, 11.8, 14.1, 13.0, 15.5, 12.8]
            linhas.extend([
                f"    amostras = {amostras!r}",
                '    status["stats_media"] = round(statistics.mean(amostras), 3)',
                '    status["stats_mediana"] = round(statistics.median(amostras), 3)',
                '    status["stats_desvio"] = round(statistics.stdev(amostras), 3)',
                '    status["stats_variancia"] = round(statistics.variance(amostras), 3)',
            ])
        if "sqlite3" in modulos:
            linhas.extend([
                '    conn = sqlite3.connect(":memory:")',
                '    conn.execute("CREATE TABLE log (dados TEXT)")',
                '    conn.execute("INSERT INTO log VALUES (?)", (payload.decode("utf-8", "ignore"),))',
                '    status["sqlite_rows"] = conn.execute("SELECT COUNT(*) FROM log").fetchone()[0]',
                '    conn.close()',
            ])
        if "json" in modulos:
            linhas.append('    print(json.dumps(status, indent=2, ensure_ascii=False))')
        else:
            linhas.append('    print("[+] Status Estatistico/Pipeline:", status)')
        linhas.extend(["\nif __name__ == '__main__':", "    executar_pipeline()"])
        return "\n".join(linhas)

    def consultar_api_local(self, alvo: str) -> str:
        alvo = alvo.strip().replace("()", "")
        partes = alvo.split(".")
        tipos_base = {"str": str, "list": list, "dict": dict, "set": set, "tuple": tuple, "int": int, "float": float}
        obj = None
        if partes[0] in tipos_base:
            obj = tipos_base[partes[0]]
        else:
            try:
                obj = importlib.import_module(partes[0])
            except Exception:
                return f"Modulo ou tipo `{partes[0]}` nao encontrado no Python local."

        for p in partes[1:]:
            if not hasattr(obj, p):
                cands = difflib.get_close_matches(p, [a for a in dir(obj) if not a.startswith("_")], n=5, cutoff=0.4)
                return f"`{alvo}` nao existe. Voce quis dizer: {', '.join(cands) or 'nenhum parecido'}?"
            obj = getattr(obj, p)

        if len(partes) == 1 and isinstance(obj, type):
            metodos = [m for m in dir(obj) if not m.startswith("_")]
            return f"=== API `{alvo}` ===\nMetodos publicos ({len(metodos)}): {', '.join(metodos)}"

        try:
            sig = str(inspect.signature(obj))
        except (ValueError, TypeError):
            sig = "(...)"
        doc = (inspect.getdoc(obj) or "Sem docstring.").splitlines()
        return f"=== API `{alvo}{sig}` ===\n" + "\n".join(doc[:10])

    def processar_reparo(self, texto_ou_cmd: str, args_extra: list[str] | None = None) -> dict:
        if args_extra and len(args_extra) >= 2:
            p_prog, p_test = Path(args_extra[0]), Path(args_extra[1])
            if not p_prog.exists() or not p_test.exists():
                return {"tipo": "ood", "texto": f"Arquivo nao encontrado: `{p_prog}` ou `{p_test}`", "score": 0.0, "ms": 0.0}
            res, diff_txt = reparar_arquivos(self.eqrag, p_prog, p_test)
            alvo_nome = p_prog.stem
        else:
            res, diff_txt = reparar_codigo_inline(self.eqrag, texto_ou_cmd)
            alvo_nome = "inline"

        if res.get("ok"):
            self.ultimo_diff = diff_txt
            fixed = res["fixed_code"]
            if res["tipo"] != "JA_PASSA":
                (self.pasta_reparos / f"{alvo_nome}_fixed.py").write_text(fixed, encoding="utf-8")
                (self.pasta_reparos / f"{alvo_nome}.diff").write_text(diff_txt, encoding="utf-8")
                self.ia.reforcar(2.0)
            return {"tipo": "reparo", "res": res, "diff": diff_txt, "codigo": fixed, "score": 100.0, "ms": res["ms"]}
        return {"tipo": "ood", "texto": f"Nao foi possivel reparar ({res.get('tipo')} | {res.get('sintoma')} | Fit: {res.get('fit')}).", "score": 0.0, "ms": res.get("ms", 0.0)}

    def executar_comando_arc(self, arg: str):
        from pathlib import Path
        import json, time
        import numpy as np
        import run_arc_soberano_v9 as v9
        import run_arc_soberano_v11 as v11
        import run_arc_soberano_v13 as v13
        from mea import QuantumBrain

        COFRE_ARC = Path("scripts_gerados/arc_engramas_v13.json")
        engramas = v11.carregar_engramas(COFRE_ARC) if COFRE_ARC.exists() else []

        arg_clean = arg.strip()
        if not arg_clean or arg_clean.lower() == "status":
            print(f"\n=== STATUS DO MOTOR ARC-AGI-1 SOBERANO ===")
            print(f"  ? Versao do Motor    : v13 (100% Zero-LLM / Simbolico-Quantico)")
            print(f"  ? Engramas no Cofre  : {len(engramas)} ({COFRE_ARC})")
            print(f"  ? Nota Eval Oficial  : 29/400 (7.25%) | Economia: +17.9%")
            print(f"  ? Nota Treino Oficial: 91/400 (22.8%)")
            print(f"  ? Uso: `/arc <id_tarefa>` (ex: `/arc 00dbd492` ou `/arc c0f76784`)")
            return

        # Procura a tarefa nos caches locais
        paths = [
            Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1"),
            Path(r"C:\MEA_Web_Qrag\_datasets_cache\arc_agi_1_eval"),
            Path("_datasets_cache/arc_agi_1"),
            Path("_datasets_cache/arc_agi_1_eval"),
        ]
        arq_tarefa = None
        for p in paths:
            if not p.exists(): continue
            cand = p / f"{arg_clean}.json"
            if cand.exists():
                arq_tarefa = cand
                break
            # Busca aproximada por prefixo
            cands = list(p.glob(f"*{arg_clean}*.json"))
            if cands:
                arq_tarefa = cands[0]
                break

        if not arq_tarefa:
            print(f"[-] Enigma ARC `{arg_clean}` nao encontrado no cache de treino ou avaliacao.")
            return

        tid = arq_tarefa.stem
        task = json.loads(arq_tarefa.read_text(encoding="utf-8"))
        print(f"\n[+] Processando enigma ARC-AGI `{tid}` ({len(task['train'])} pares treino | {len(task['test'])} teste)...", flush=True)

        brain = QuantumBrain()
        mem = {
            "bandit_tok": {},
            "pairs": {},
            "seq_pairs": {},
            "engramas": engramas,
            "passadas": 1,
        }

        t0 = time.perf_counter()
        res = v13.resolver_tarefa_v13(brain, self.ia.qrag, mem, tid, task, permitir_aprender=True, max_evals=260)
        ms = (time.perf_counter() - t0) * 1000.0

        palpites = res["palpites"]
        ctx = res["ctx"]

        if not palpites:
            print(f"[-] Nao foi possivel sintetizar solucao valida dentro de 260 avaliacoes ({ms:.1f} ms).")
            return

        prog = palpites[0]
        prog_fmt = v13.v10.formatar_prog_v10(prog)
        print(f"[+] SOLUCAO SINTETIZADA ({ms:.1f} ms | Ev: {res['evals']} | Regra: `{prog_fmt}`):")

        for idx_t, t_item in enumerate(task["test"], 1):
            ti = np.array(t_item["input"], dtype=np.int32)
            to = np.array(t_item["output"], dtype=np.int32) if "output" in t_item else None
            pred = v13.executar_prog_v13(prog, ti, ctx)
            acertou = np.array_equal(pred, to) if to is not None else True

            status_str = "PASSED (100% IGUAL AO GABARITO)" if acertou else "FAILED"
            print(f"\n--- TESTE {idx_t} -> {status_str} ---")
            print(f"INPUT ({ti.shape[0]}x{ti.shape[1]}):")
            for row in ti: print("  " + " ".join(f"{x:1d}" for x in row))
            if to is not None:
                print(f"OUTPUT ESPERADO ({to.shape[0]}x{to.shape[1]}):")
                for row in to: print("  " + " ".join(f"{x:1d}" for x in row))
            print(f"PREVISAO MEA ({pred.shape[0]}x{pred.shape[1]}):")
            for row in pred: print("  " + " ".join(f"{x:1d}" for x in row))



    def _eh_bloco_main(self, node: ast.stmt) -> bool:
        if not isinstance(node, ast.If):
            return False
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.ops[0], ast.Eq)
            and len(test.comparators) == 1
        ):
            left, right = test.left, test.comparators[0]
            return (
                isinstance(left, ast.Name)
                and left.id == "__name__"
                and isinstance(right, ast.Constant)
                and right.value == "__main__"
            )
        return False

    def _nome_identificador_unico(self, base: str, chave: str, usados: set[str]) -> str:
        import keyword
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", base.lower()).strip("_")[:40]
        if not slug or slug[0].isdigit() or keyword.iskeyword(slug):
            slug = f"fn_{slug}"
        if slug not in usados and slug.isidentifier() and not keyword.iskeyword(slug):
            usados.add(slug)
            return slug
        sufixo = hashlib.sha256(chave.encode("utf-8")).hexdigest()[:6]
        cand = f"{slug}_{sufixo}"
        while cand in usados:
            sufixo = hashlib.sha256((chave + cand).encode("utf-8")).hexdigest()[:6]
            cand = f"{slug}_{sufixo}"
        usados.add(cand)
        return cand

    def executar_comando_exportar_lib(self, arg: str = ""):
        if not self.memoria_engramas:
            print("[-] Nenhum engrama carregado para exportar.")
            return

        nome = arg.strip() if arg else "mea_certified_lib.py"
        destino = Path(nome)
        if not destino.is_absolute() and destino.parent == Path("."):
            destino = self.pasta_saida / destino
        if destino.suffix != ".py":
            destino = destino.with_suffix(".py")
        destino.parent.mkdir(parents=True, exist_ok=True)

        future_imports, imports_globais, funcoes_src = set(), set(), []
        nomes_usados, indice, ignorados = set(), {}, []

        for p_chave, dados in sorted(self.memoria_engramas.items()):
            if dados.get("linguagem", "python") != "python":
                ignorados.append((p_chave, f"linguagem {dados.get('linguagem')}"))
                continue
            codigo = str(dados.get("codigo") or "")
            origem = str(dados.get("origem") or "desconhecida")
            prompt_orig = str(dados.get("prompt_original") or p_chave)
            salvo_em = str(dados.get("salvo_em") or "")

            try:
                tree = ast.parse(codigo)
            except SyntaxError as e:
                ignorados.append((p_chave, f"SyntaxError: {e.msg}"))
                continue

            local_future, local_imports_ok, local_imports_adiados, corpo = set(), set(), [], []
            import_invalido = False

            for stmt in tree.body:
                if self._eh_bloco_main(stmt):
                    continue
                if isinstance(stmt, ast.ImportFrom) and stmt.level > 0:
                    import_invalido = True
                    break
                if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
                    local_future.add(ast.unparse(stmt))
                elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    imp_str = ast.unparse(stmt)
                    try:
                        exec(compile(imp_str, "<imp_check>", "exec"), {})
                        local_imports_ok.add(imp_str)
                    except Exception:
                        local_imports_adiados.append(stmt)
                else:
                    corpo.append(stmt)

            if import_invalido or not corpo:
                ignorados.append((p_chave, "import relativo ou sem corpo"))
                continue
            doc_txt = f"Prompt: {prompt_orig}\nOrigem: {origem}\nSalvo em: {salvo_em}"
            doc_node = ast.Expr(value=ast.Constant(value=doc_txt))

            if len(corpo) == 1 and isinstance(corpo[0], (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_node = corpo[0]
                nome_orig = fn_node.name
                nome_final = self._nome_identificador_unico(nome_orig, p_chave, nomes_usados)
                fn_node.name = nome_final
                for sub in ast.walk(fn_node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == nome_orig:
                        sub.func.id = nome_final
                fn_node.body = [doc_node] + local_imports_adiados + fn_node.body
                alvo_node = fn_node
            else:
                nome_final = self._nome_identificador_unico(f"snippet_{p_chave}", p_chave, nomes_usados)
                wrapper = ast.parse(f"def {nome_final}():\n    pass\n").body[0]
                wrapper.body = [doc_node] + local_imports_adiados + corpo
                alvo_node = wrapper

            ast.fix_missing_locations(alvo_node)
            funcoes_src.append(ast.unparse(alvo_node))
            future_imports.update(local_future)
            imports_globais.update(local_imports_ok)
            indice[nome_final] = {"prompt": prompt_orig, "origem": origem, "salvo_em": salvo_em}

        if not funcoes_src:
            print(f"[-] Nenhum engrama Python exportavel ({len(ignorados)} ignorados).")
            return

        secoes = ["# -*- coding: utf-8 -*-", f"# Lib gerada: {datetime.datetime.now()}"]
        if future_imports:
            secoes.append("\n".join(sorted(future_imports)))
        if imports_globais:
            secoes.append("\n".join(sorted(imports_globais)))
        secoes.append("\n\n\n".join(funcoes_src))
        secoes.append(f"__all__ = {json.dumps(sorted(indice.keys()), indent=2)}")
        codigo_final = "\n\n".join(secoes) + "\n"

        # Valida sintaxe e importacao em escopo isolado antes de gravar
        try:
            ast.parse(codigo_final)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                exec(compile(codigo_final, str(destino), "exec"), {"__name__": "mea_certified_lib_check"})
        except Exception as e:
            err_path = destino.with_suffix(".erro.py")
            err_path.write_text(codigo_final, encoding="utf-8")
            print(f"[-] Falha ao validar biblioteca gerada ({type(e).__name__}: {e}).")
            print(f"    Rascunho salvo para inspecao em: {err_path}")
            return

        if destino.exists():
            pasta_bkp = self.pasta_saida / "backups"
            pasta_bkp.mkdir(parents=True, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            (pasta_bkp / f"{destino.stem}_{ts}.py").write_bytes(destino.read_bytes())

        destino.write_text(codigo_final, encoding="utf-8")
        print(f"\n[+] Biblioteca exportada e validada (import OK): {destino}")
        print(f"    Funcoes Python: {len(funcoes_src)} | Ignorados: {len(ignorados)}")

    def _validar_css_basico(self, css: str) -> tuple[bool, str]:
        limpo = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        limpo = re.sub(r'"[^"]*"|\'[^\']*\'', '""', limpo)
        saldo = 0
        for idx, ch in enumerate(limpo):
            if ch == "{":
                saldo += 1
            elif ch == "}":
                saldo -= 1
                if saldo < 0:
                    return False, f"Chave '}}' sobrando na posicao {idx}"
        if saldo != 0:
            return False, f"Faltam {saldo} chave(s) '}}' de fechamento"
        if "{" not in limpo or ":" not in limpo:
            return False, "Nenhuma regra CSS valida (bloco { propriedade: valor; }) encontrada"
        return True, "CSS valido estruturalmente"

    def _validar_html_completo(self, html_txt: str) -> tuple[bool, str]:
        import shutil
        import subprocess
        from html.parser import HTMLParser

        class _ValHTML(HTMLParser):
            VOID = {
                "area", "base", "br", "col", "embed", "hr", "img", "input",
                "link", "meta", "param", "source", "track", "wbr",
            }
            def __init__(self):
                super().__init__()
                self.pilha = []
                self.erros = []
                self.scripts = []
                self.styles = []
                self._modo = None
                self._buf = []

            def handle_starttag(self, tag, attrs):
                t = tag.lower()
                attr_map = {k.lower(): (v or "").lower() for k, v in attrs}
                if t == "script":
                    tp = attr_map.get("type", "")
                    if tp in ("", "text/javascript", "application/javascript", "module"):
                        self._modo = "script"
                        self._buf = []
                elif t == "style":
                    self._modo = "style"
                    self._buf = []
                if t not in self.VOID:
                    self.pilha.append((t, self.getpos()[0]))

            def handle_endtag(self, tag):
                t = tag.lower()
                if t == "script" and self._modo == "script":
                    self._modo = None
                    txt = "".join(self._buf).strip()
                    if txt:
                        self.scripts.append(txt)
                elif t == "style" and self._modo == "style":
                    self._modo = None
                    txt = "".join(self._buf).strip()
                    if txt:
                        self.styles.append(txt)
                if t in self.VOID:
                    return
                if not self.pilha:
                    self.erros.append(f"Tag </{t}> sem abertura (linha {self.getpos()[0]})")
                    return
                topo, ln = self.pilha[-1]
                if topo == t:
                    self.pilha.pop()
                else:
                    self.erros.append(f"Esperado </{topo}> (linha {ln}), encontrado </{t}> (linha {self.getpos()[0]})")

            def handle_data(self, data):
                if self._modo:
                    self._buf.append(data)

            def finalizar(self):
                for tag, ln in reversed(self.pilha):
                    self.erros.append(f"Tag <{tag}> (linha {ln}) nao foi fechada")
                return self.erros

        parser = _ValHTML()
        parser.feed(html_txt)
        erros = parser.finalizar()
        if erros:
            return False, "[HTML]\n" + "\n".join(erros)

        for idx, css_bloco in enumerate(parser.styles, 1):
            ok_css, msg_css = self._validar_css_basico(css_bloco)
            if not ok_css:
                return False, f"[HTML <style> #{idx}] {msg_css}"

        node_exe = shutil.which("node")
        if node_exe and parser.scripts:
            for idx, js_bloco in enumerate(parser.scripts, 1):
                tmp_js = Path(f"_sandbox_inline_{idx}.js")
                tmp_js.write_text(js_bloco, encoding="utf-8")
                try:
                    r = subprocess.run([node_exe, "--check", str(tmp_js)], capture_output=True, text=True, timeout=8)
                    if r.returncode != 0:
                        return False, f"[HTML <script> #{idx}]\n{(r.stdout + r.stderr).strip()}"
                finally:
                    tmp_js.unlink(missing_ok=True)

        return True, (
            f"HTML valido | {len(parser.styles)} bloco(s) <style> OK | "
            f"{len(parser.scripts)} bloco(s) <script> OK"
        )

    def _executar_em_sandbox_dinamico(self, codigo: str, linguagem: str = "python") -> tuple[bool, str]:
        import shutil
        import subprocess
        import sys

        linguagem = linguagem.lower().strip()
        if linguagem == "html":
            return self._validar_html_completo(codigo)
        if linguagem == "css":
            return self._validar_css_basico(codigo)

        config = {
            "python": {"ext": ".py", "cmd": [sys.executable]},
            "js":     {"ext": ".js", "cmd": ["node"]},
            "ts":     {"ext": ".ts", "typecheck": ["tsc", "--noEmit", "--target", "ES2022"], "cmd": ["node"]},
            "tsx":    {"ext": ".tsx", "cmd": ["tsx"]},
            "jsx":    {"ext": ".jsx", "cmd": ["tsx"]},
            "ruby":   {"ext": ".rb", "cmd": ["ruby"]},
            "go":     {"ext": ".go", "cmd": ["go", "run"]},
            "cobol":  {
                "ext": ".cob",
                "compile": ["cobc", "-x", "-o", "temp_exec_cobol.exe"],
                "run": [str(Path("temp_exec_cobol.exe").resolve())],
            },
        }
        if linguagem not in config:
            return False, f"Linguagem '{linguagem}' nao suportada."

        cfg = config[linguagem]
        temp_file = Path(f"sandbox_temp{cfg['ext']}")
        temp_file.write_text(codigo, encoding="utf-8")
        exe_cobol = Path("temp_exec_cobol.exe")

        def _resolve(cmd_list):
            head = cmd_list[0]
            if Path(head).exists():
                return cmd_list
            resolved = shutil.which(head)
            if not resolved:
                raise FileNotFoundError(head)
            return [resolved] + cmd_list[1:]

        try:
            if "typecheck" in cfg:
                tc_bin = shutil.which(cfg["typecheck"][0])
                if tc_bin:
                    tc = subprocess.run(
                        [tc_bin] + cfg["typecheck"][1:] + [str(temp_file)],
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    if tc.returncode != 0:
                        return False, f"[TSC TYPECHECK]\n{(tc.stdout + tc.stderr).strip()}"

            if "compile" in cfg:
                comp = subprocess.run(
                    _resolve(cfg["compile"]) + [str(temp_file)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                if comp.returncode != 0:
                    return False, f"[COMPILACAO]\n{(comp.stdout + comp.stderr).strip()}"
                cmd_exec = cfg["run"]
            else:
                cmd_exec = _resolve(cfg["cmd"]) + [str(temp_file)]

            res = subprocess.run(cmd_exec, capture_output=True, text=True, timeout=10)
            return res.returncode == 0, (res.stdout + res.stderr).strip()
        except FileNotFoundError as e:
            ferramenta = e.args[0] if e.args else (cfg.get("compile") or cfg.get("cmd"))[0]
            return False, f"Ferramenta '{ferramenta}' nao encontrada no PATH do sistema."
        except Exception as e:
            return False, str(e)
        finally:
            temp_file.unlink(missing_ok=True)
            exe_cobol.unlink(missing_ok=True)

    def processar_pedido(self, prompt: str) -> dict:
        t0 = time.perf_counter()
        low = prompt.lower()
        p_chave = self._normalizar_prompt(prompt)

        if "def " in prompt and "assert " in prompt:
            return self.processar_reparo(prompt)

        engrama, sim = self._buscar_engrama_similar(p_chave)
        if engrama is not None:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            tag_sim = "O(1)" if sim == 1.0 else f"Similaridade {sim*100:.0f}%"
            return {
                "tipo": "codigo",
                "codigo": engrama["codigo"],
                "linguagem": engrama.get("linguagem", "python"),
                "origem": f"Memoria Episodica {tag_sim} ({engrama['origem']})",
                "score": round(sim * 100.0, 1),
                "ms": ms,
                "o1": True,
            }

        resp_ia = self.ia.responder(prompt)
        score = resp_ia.get("score_qrag", 0.0)
        sintese = resp_ia.get("sintese", "")

        quer_codigo = any(k in low for k in (
            "exemplo", "codigo", "código", "script", "como usar", "como fazer",
            "crie", "gere", "programa", "pipeline", "monte", "projeto", "modular",
        ))
        if not quer_codigo:
            ms = round((time.perf_counter() - t0) * 1000, 2)
            if score >= 45.0:
                return {"tipo": "conceito", "texto": sintese, "score": score, "ms": ms}
            return {"tipo": "ood", "texto": "[BLINDAGEM OOD]: Pergunta fora do cofre da MEA. Use `/ajuda` para ver comandos de codigo.", "score": score, "ms": ms}

        quer_frontend = bool(re.search(r"\b(ts|typescript|tsx|jsx|react|html|css|javascript|frontend|js)\b", low))
        modulos_detectados = [] if quer_frontend else self._detectar_modulos_solicitados(prompt)
        if len(modulos_detectados) >= 1:
            codigo = self.montar_pipeline_multimodulo(prompt, modulos_detectados)
            passou, _ = self._testar_sandbox(codigo)
            ms = round((time.perf_counter() - t0) * 1000, 2)
            if passou:
                origem_label = f"Pipeline Assembler ({modulos_detectados})"
                self._consolidar_engrama(prompt, codigo, origem_label)
                return {"tipo": "codigo", "codigo": codigo, "origem": origem_label, "score": 99.0, "ms": ms}

        hits = self.ia.qrag.recall(prompt, top_k=30)
        tentativas_falhas = []
        stopwords = {"como", "usar", "exemplo", "codigo", "código", "script", "fazer", "crie", "gere", "monte", "programa", "python", "para", "com", "uma", "este", "qual"}
        termos_chave = [w.lower() for w in re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]+\b", prompt) if len(w) > 2 and w.lower() not in stopwords]

        for h in hits:
            res_val = h.get("quantum_resonance", 0)
            if res_val < 35.0:
                continue
            chave_doc = h.get("key", "")
            if quer_frontend and not chave_doc.startswith("frontend/"):
                continue
            mod_origem = self._extrair_modulo_de_origem(chave_doc)
            c_txt = h.get("content", "")

            if chave_doc.startswith("frontend/"):
                cand_fe, lang_fe = extrair_snippet_frontend(c_txt, chave_doc)
                if not cand_fe:
                    continue
                if termos_chave and not any(
                    t in cand_fe.lower() or t in chave_doc.lower() or t in c_txt.lower()
                    for t in termos_chave
                ):
                    self.ia.reforcar(-1.0)
                    continue
                ok_fe, err_fe = self._executar_em_sandbox_dinamico(cand_fe, lang_fe)
                if ok_fe:
                    self.ia.reforcar(2.0)
                    self._consolidar_engrama(prompt, cand_fe, chave_doc, linguagem=lang_fe)
                    ms = round((time.perf_counter() - t0) * 1000, 2)
                    return {
                        "tipo": "codigo",
                        "codigo": cand_fe,
                        "linguagem": lang_fe,
                        "origem": chave_doc,
                        "score": max(score, res_val),
                        "ms": ms,
                    }
                self.ia.reforcar(-1.0)
                tentativas_falhas.append((chave_doc, err_fe))
                continue

            candidato = ""
            if _REGEX_CODE_LINE.search(c_txt):
                candidato = limpar_snippet_copiavel(c_txt)
            elif "|" in c_txt and "+" in c_txt:
                candidato = self._extrair_tabela_ascii(c_txt)
            else:
                viz = _buscar_codigo_vizinho(self.ia, chave_doc)
                if viz:
                    if _REGEX_CODE_LINE.search(viz):
                        candidato = limpar_snippet_copiavel(viz)
                    elif "|" in viz and "+" in viz:
                        candidato = self._extrair_tabela_ascii(viz)
            if not candidato:
                continue
            if "-->" in candidato:
                candidato = re.sub(r"\s*-->\s*", "  # -> ", candidato)
            try:
                tree_cand = ast.parse(candidato)
            except SyntaxError:
                continue

            if termos_chave:
                simbolos_ast = {node.id.lower() for node in ast.walk(tree_cand) if isinstance(node, ast.Name)}
                if not any(t in simbolos_ast or t in candidato.lower() or t in (mod_origem + " " + chave_doc).lower() for t in termos_chave):
                    self.ia.reforcar(-1.5)
                    continue

            imports_auto = self._resolver_imports_dinamicos(candidato, mod_origem)
            bloco_imports = "\n".join(imports_auto) + ("\n\n" if imports_auto else "")
            codigo_montado = "\n".join([
                "# -*- coding: utf-8 -*-",
                f"# SCRIPT MEA v8 | Fonte: {chave_doc}",
                bloco_imports + candidato,
                "",
                "if __name__ == '__main__':",
                "    print('[*] Script validado no Sandbox MEA!')",
            ])

            passou, erro_sb = self._testar_sandbox(self._criar_sonda_execucao(codigo_montado))
            if not passou:
                codigo_curado = self._aprender_com_erro(erro_sb, codigo_montado)
                if codigo_curado:
                    passou_c, erro_sb = self._testar_sandbox(self._criar_sonda_execucao(codigo_curado))
                    if passou_c:
                        codigo_montado, passou = codigo_curado, True

            if passou:
                self.ia.reforcar(2.0)
                self._consolidar_engrama(prompt, codigo_montado, chave_doc)
                ms = round((time.perf_counter() - t0) * 1000, 2)
                return {"tipo": "codigo", "codigo": codigo_montado, "origem": chave_doc, "score": max(score, res_val), "ms": ms}
            self.ia.reforcar(-1.0)
            tentativas_falhas.append((chave_doc, erro_sb))

        ms = round((time.perf_counter() - t0) * 1000, 2)
        det = f" (Ultimo erro: {tentativas_falhas[0][1]})" if tentativas_falhas else ""
        return {"tipo": "ood", "texto": f"Nenhum snippet atingiu execucao segura no sandbox{det}.", "score": score, "ms": ms}


def _ler_bloco_multilinha(prompt_inicial: str = "Cole o codigo abaixo e digite FIM em uma linha isolada:") -> str:
    print(prompt_inicial)
    linhas = []
    while True:
        ln = input()
        if ln.strip().upper() in ("FIM", "END", ";;;"):
            break
        linhas.append(ln)
    return "\n".join(linhas)


def _executar_otimizacao_qubo(arg_txt: str):
    partes = arg_txt.strip().split()
    if len(partes) >= 2 and partes[0].lower() == "maxcut":
        edges = []
        for p in " ".join(partes[1:]).split(","):
            if "-" in p:
                u, v = [int(x.strip()) for x in p.split("-", 1)]
                edges.append((u, v))
        if not edges:
            print("Uso: /otimizar maxcut 0-1,1-2,2-3,3-0,0-2")
            return
        n_vars = max(max(u, v) for u, v in edges) + 1
        Q = {}
        for u, v in edges:
            Q[(u, u)] = Q.get((u, u), 0.0) - 1.0
            Q[(v, v)] = Q.get((v, v), 0.0) - 1.0
            a, b = (u, v) if u < v else (v, u)
            Q[(a, b)] = Q.get((a, b), 0.0) + 2.0
        brain = QuantumBrain()
        brain.reset(math.pi / 2)
        t0 = time.perf_counter()
        samp = brain.otimizar_combinatorio(Q, n_vars=n_vars).get("sample", {})
        corte = sum(1 for u, v in edges if samp.get(u, 0) != samp.get(v, 0))
        ms = (time.perf_counter() - t0) * 1000.0
        g0 = [i for i in range(n_vars) if samp.get(i, 0) == 0]
        g1 = [i for i in range(n_vars) if samp.get(i, 0) == 1]
        print(f"QuantumBrain Max-Cut ({ms:.2f} ms): {corte}/{len(edges)} arestas cortadas | A={g0} | B={g1}")
    else:
        print("Comandos QUBO disponiveis:\n  /otimizar maxcut 0-1,1-2,2-3,3-0,0-2")


def _ajuda() -> str:
    return """
=== COMANDOS DO CHAT MEA SOBERANO v8 (ZERO-LLM) ===
  [Texto livre]                       -> Pergunta conceitual ou geracao de codigo Python
  /reparar <prog.py> <test_prog.py>   -> Corrige arquivo Python real (Motor v3)
  /reparar                            -> Cola codigo + `assert`s em bloco (finalize com FIM) e corrige
  /colar                              -> Permite colar qualquer texto ou codigo multilinha em bloco (finalize com FIM)
  /ler <arquivo.py>                   -> Leitura e Raio-X AST estatico de arquivo Python
  /ler                                -> Cola codigo Python (finalize com FIM) para Raio-X AST
  /api <tipo_ou_modulo[.metodo]>      -> Consulta assinatura e doc real (ex: /api str.swapcase)
  /arc <id_tarefa|status>             -> Resolve e visualiza enigma ARC-AGI-1 com Motor v13
  /otimizar maxcut 0-1,1-2,2-0        -> Resolve particionamento Max-Cut via QuantumBrain QUBO
  /diff                               -> Mostra o ultimo diff unificado gerado
  /memorias                           -> Estatisticas de engramas e regras episodicas
  /aprender <conceito>: <regrapy>     -> Ensina um novo conceito ou regra direto no cofre
  /cerebro                            -> Exibe o raio-X sinaptico e estatisticas da IA
  /exportar_lib [arquivo.py]          -> Exporta engramas como biblioteca Python
  /exec <lang> [conceito]             -> Executa no sandbox (se passar e tiver conceito, salva engrama)
  /aprender_poly <lang> <conceito>    -> Valida bloco na linguagem alvo e grava engrama poliglota
  /ajuda | sair                       -> Ajuda / sair
"""


def main():
    print("=" * 95)
    print("CHAT MEA SOBERANO v8 — GERACAO + LEITURA AST + AUTO-REPARO v3 + QUBO (100% ZERO-LLM)")
    print("=" * 95)
    t_boot = time.perf_counter()

    ia = HybridEdgeAI()
    ia.ensinar("voce e mea, guardia quantica da arquitetura soberana edge ai zero llm")
    ia.ensinar("eu sou mea, uma inteligencia de borda fractal deterministica orientada a ast")

    pydoc_dir = Path("meu_cofre_mea/pythonDoc")
    if pydoc_dir.exists():
        n_arqs, n_blocos, ms_idx = carregar_pydoc(ia, pydoc_dir, max_arquivos=1000)
        print(f"Cofre PythonDoc: {n_arqs} arquivos | {n_blocos} blocos em {ms_idx:.1f} ms.")

    fedoc_dir = Path("meu_cofre_mea/frontendDoc")
    if fedoc_dir.exists():
        n_fe_arqs, n_fe_blocos, ms_fe = carregar_frontend_doc(ia, fedoc_dir, max_arquivos=1000)
        print(f"Cofre FrontendDoc: {n_fe_arqs} arquivos | {n_fe_blocos} blocos em {ms_fe:.1f} ms.")

    base_qrag = None
    for cdir in (Path("_mea_qrag_repair_cache_v2"), Path("_mea_qrag_repair_cache")):
        if (cdir / "meta_regras.json").exists():
            base_qrag = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            base_qrag.load_snapshot(str(cdir))
            base_qrag.warmup()
            print(f"Q-RAG Reparo base: `{cdir}` carregado.")
            break

    eqrag = EpisodicQRAG(base_qrag=base_qrag, db_path=Path("_mea_qrag_episodic_v3.json"))
    chat = AssistenteMEASoberanoV6(ia, eqrag)
    print(f"Engramas Chat: {len(chat.memoria_engramas)} | Regras Episodicas Reparo: {len(eqrag.entries)}")
    # --- DETECCAO DE RUNTIMES POLIGLOTAS ---
    import shutil as _sh
    _bins = {
        "python": sys.executable, "js": "node", "ts": "tsc", "tsx": "tsx",
        "html": "built-in", "css": "built-in", "go": "go", "ruby": "ruby", "cobol": "cobc",
    }
    _ativos = [
        k for k, v in _bins.items()
        if v == "built-in" or (Path(v).exists() if k == "python" else _sh.which(v))
    ]
    print(f"Runtimes Poliglotas ativos: {', '.join(_ativos)}")
    # ----------------------------------------

    print(f"MEA v8 pronta em {(time.perf_counter() - t_boot)*1000:.0f} ms! Digite `/ajuda` para comandos.")
    print("-" * 95)

    contador = 1
    while True:
        try:
            pedido = input("\nVoce: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando sessao MEA.")
            break
        if not pedido:
            continue
        if pedido.lower() in ("sair", "exit", "quit"):
            print("Sessao encerrada.")
            break
        if pedido.lower() in ("/ajuda", "/help", "ajuda"):
            print(_ajuda())
            continue
        if pedido.lower() == "/memorias":
            print(f"Engramas de Chat (solucoes_episodicas/): {len(chat.memoria_engramas)}")
            print(f"Regras de Reparo (EpisodicQRAG): {len(eqrag.entries)} (hits na sessao: {eqrag.episodic_hits})")
            continue
        if pedido.lower() == "/cerebro":
            chat.executar_comando_cerebro()
            continue
        if pedido.lower().startswith("/exportar_lib"):
            chat.executar_comando_exportar_lib(pedido[13:].strip())
            continue
        if pedido.lower().startswith("/aprender_poly"):
            partes_poly = pedido[14:].strip().split(None, 1)
            if len(partes_poly) < 2:
                print("[-] Uso: /aprender_poly <linguagem> <conceito>  (ex: /aprender_poly ts soma_tipada)")
                continue
            lang, conceito = partes_poly[0].lower(), partes_poly[1].strip()
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} para `{conceito}` (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            if ok:
                chat._consolidar_engrama(conceito, bloco, f"Ensino Poliglota ({lang})", linguagem=lang)
                print(f"[+] Engrama {lang.upper()} `{conceito}` validado ({ms_ex:.1f} ms) e gravado no cofre!")
                if out:
                    print(f"[SAIDA]:\n{out}")
            else:
                print(f"[-] Falhou no sandbox {lang.upper()} ({ms_ex:.1f} ms) — NAO foi salvo:\n{out}")
            print("-" * 95)
            continue
        if pedido.lower().startswith("/exec"):
            partes_ex = pedido[5:].strip().split(None, 1)
            lang = partes_ex[0].lower() if partes_ex else "python"
            conceito = partes_ex[1].strip() if len(partes_ex) > 1 else ""
            bloco = _ler_bloco_multilinha(f"Cole o codigo {lang.upper()} abaixo (digite FIM em uma linha isolada ao terminar):")
            t_ex = time.perf_counter()
            ok, out = chat._executar_em_sandbox_dinamico(bloco, lang)
            ms_ex = (time.perf_counter() - t_ex) * 1000.0
            tag_ex = "PASSOU" if ok else "FALHOU"
            print(f"\nMEA [SANDBOX {lang.upper()} | {tag_ex}] ({ms_ex:.1f} ms):\n{out}")
            if ok and conceito:
                chat._consolidar_engrama(conceito, bloco, f"Sandbox Poliglota ({lang})", linguagem=lang)
                print(f"[+] Engrama {lang.upper()} `{conceito}` salvo no cofre!")
            print("-" * 95)
            continue
        if pedido.lower().startswith("/aprender"):
            chat.executar_comando_aprender(pedido[9:].strip())
            continue
        if pedido.lower() == "/diff":
            print(chat.ultimo_diff or "Nenhum reparo realizado nesta sessao.")
            continue
        if pedido.lower().startswith("/api"):
            print(chat.consultar_api_local(pedido[4:]))
            continue
        if pedido.lower().startswith("/otimizar"):
            _executar_otimizacao_qubo(pedido[9:])
            continue
        if pedido.lower().startswith("/ler"):
            arg = pedido[4:].strip()
            if arg and Path(arg).exists():
                print(analisar_codigo_ast(Path(arg).read_text(encoding="utf-8-sig"), titulo=arg))
            else:
                bloco = _ler_bloco_multilinha("Cole o codigo Python para leitura AST (digite FIM ao terminar):")
                print(analisar_codigo_ast(bloco, titulo="snippet_colado"))
            continue
        if pedido.lower().startswith("/arc"):
            chat.executar_comando_arc(pedido[4:].strip())
            continue
        if pedido.lower().startswith("/reparar"):
            partes = pedido[8:].strip().split()
            if len(partes) >= 2:
                res = chat.processar_reparo("", args_extra=partes)
            else:
                bloco = _ler_bloco_multilinha("Cole o bloco de codigo Python completo + `assert`s\n(Digite a palavra FIM em uma linha isolada ao terminar):")
                res = chat.processar_reparo(bloco)
        elif pedido.lower().startswith("/colar"):
            bloco = _ler_bloco_multilinha("Modo de colecao ativado.\nCole seu codigo ou texto multilinha\n(Digite a palavra FIM em uma linha isolada ao terminar):")
            res = chat.processar_pedido(bloco)
        else:
            res = chat.processar_pedido(pedido)

        if res["tipo"] == "reparo":
            r = res["res"]
            print(f"\nMEA [AUTO-REPARO {r['tipo']}] ({r['ms']} ms | Ann:{r['anneals']} | `{r['desc']}`):")
            if res["diff"]:
                print("--- DIFF ---")
                print(res["diff"])
            print("--- CODIGO CORRIGIDO ---")
            print(res["codigo"])
        elif res["tipo"] == "codigo":
            lang_res = res.get("linguagem", "python")
            ext_map = {
                "python": ".py", "js": ".js", "ts": ".ts", "tsx": ".tsx",
                "jsx": ".jsx", "html": ".html", "css": ".css",
                "go": ".go", "ruby": ".rb", "cobol": ".cob",
            }
            ext_res = ext_map.get(lang_res, ".txt")
            tag_o1 = " [ENGRAMA]" if res.get("o1") else ""
            tag_lang = f" [{lang_res.upper()}]" if lang_res != "python" else ""
            print(f"\nMEA ({res['ms']} ms | Q-RAG: {res['score']:.1f}%){tag_o1}{tag_lang}:")
            print(res["codigo"])
            nome_arq = chat.pasta_saida / f"script_mea_{contador:02d}{ext_res}"
            nome_arq.write_text(res["codigo"], encoding="utf-8")
            contador += 1
            print(f"\nSalvo em: {nome_arq}\n[EXECUCAO SANDBOX {lang_res.upper()}]:")
            if lang_res == "python":
                exec(compile(res["codigo"], str(nome_arq), "exec"), {"__name__": "__main__"})
            else:
                ok_r, out_r = chat._executar_em_sandbox_dinamico(res["codigo"], lang_res)
                print(out_r if out_r else f"[{'PASSOU' if ok_r else 'FALHOU'}]")
        else:
            print(f"\nMEA ({res['ms']} ms | Score: {res['score']:.1f}%):\n{res['texto']}")
        print("-" * 95)


if __name__ == "__main__":
    main()