# -*- coding: utf-8 -*-
import json, re, textwrap
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from mea import QuantumFractalMemory1M
from mea.notebook_kernel import IsolatedNotebookKernel

_CRASES = chr(96) * 3
_CANON_MEM: Optional[QuantumFractalMemory1M] = None
_WORKING_MEM: Dict[str, List[Dict]] = {}
_QA_KERNEL: Optional[IsolatedNotebookKernel] = None
_QA_CWD: Optional[str] = None
_BLOQUEADOS_EXEC = ("uvicorn.run", "rmtree(", "os.remove(", ".unlink(", "format-volume", "taskkill", "input(", "os.system(", "subprocess.")

def record_working_attempt(file_key: str, patch_preview: str, error_msg: str, failed: bool):
    hist = _WORKING_MEM.setdefault(file_key, [])
    hist.append({
        "ts": datetime.now().strftime("%H:%M:%S"),
        "patch": (patch_preview or "")[:140],
        "erro": (error_msg or "OK")[:220],
        "failed": failed
    })
    if len(hist) > 5:
        hist.pop(0)

def get_working_context(file_key: str) -> str:
    hist = [h for h in _WORKING_MEM.get(file_key, []) if h.get("failed")]
    if not hist:
        return ""
    linhas = ["[WORKING MEMORY - TENTATIVAS ANTERIORES QUE FALHARAM (NAO REPETIR)]:"]
    for i, h in enumerate(hist[-3:], 1):
        linhas.append(f"- Tentativa #{i} [{h['ts']}]: {h['erro']}")
    return "\n".join(linhas) + "\n"

def limpar_sintaxe_ia(codigo: str) -> str:
    if not codigo:
        return ""
    codigo = re.sub(r"<think>[\s\S]*?</think>", "", codigo, flags=re.IGNORECASE)
    codigo = re.sub(rf"^{_CRASES}[a-zA-Z0-9_-]*\s*", "", codigo.strip(), flags=re.MULTILINE)
    codigo = re.sub(rf"{_CRASES}\s*$", "", codigo.strip(), flags=re.MULTILINE)
    linhas = codigo.replace("\r\n", "\n").splitlines()
    gatilhos = ("here is", "sure,", "below is", "modified", "corrected", "aqui está", "aqui esta", "claro", "apologies")
    while linhas:
        ls = linhas[0].strip().lower()
        if not ls or any(g in ls for g in gatilhos):
            linhas.pop(0)
            continue
        break
    return textwrap.dedent("\n".join(linhas)).strip()

def extrair_codigo_limpo(texto: str) -> str:
    if not texto or not isinstance(texto, str):
        return ""
    padrao = rf"{_CRASES}(?:typescript|tsx|ts|javascript|jsx|js|python|py|rust|rs|go|java|json)?\s*([\s\S]*?){_CRASES}"
    blocos = re.findall(padrao, texto, re.IGNORECASE)
    candidato = max(blocos, key=len).strip() if blocos else texto.strip()
    return limpar_sintaxe_ia(candidato)

def obter_canon_contexto(intencao: str) -> str:
    global _CANON_MEM
    try:
        if _CANON_MEM is None:
            _CANON_MEM = QuantumFractalMemory1M(memory_file=None, n_qubits=64)
            _CANON_MEM.warmup()
            mods = {
                "pathlib": ("Manipulacao de caminhos pastas arquivos mkdir rglob", "from pathlib import Path; p = Path('pasta'); p.mkdir(parents=True, exist_ok=True)"),
                "hashlib": ("Hash criptografico sha256 sha512 md5 digests", "import hashlib; h = hashlib.sha256(txt.encode('utf-8')).hexdigest()"),
                "json": ("Serializacao JSON dumps loads", "import json; s = json.dumps(dados, indent=2); obj = json.loads(s)"),
                "re": ("Expressoes regulares regex limpeza sub findall match", "import re; limpo = re.sub(r'[^\\w\\s]', '', texto).lower()"),
                "datetime": ("Datas horas timestamps timedelta strftime", "from datetime import datetime; agora = datetime.now().strftime('%Y-%m-%d %H:%M:%S')"),
                "collections": ("Estruturas Counter deque defaultdict pilha", "from collections import Counter, deque; c = Counter(itens)"),
                "asyncio": ("Programacao assincrona Queue gather create_task", "import asyncio; await asyncio.gather(t1, t2)"),
                "math": ("Funcoes matematicas sqrt factorial ceil floor pi", "import math; r = math.sqrt(16)"),
            }
            batch = [(f"modulo_{k} {k}", f"MODULO: {k} | {d} | IMPORT: import {k} | EXEMPLO: {ex}", "python_canon") for k, (d, ex) in mods.items()]
            _CANON_MEM.remember_batch(batch, auto_save=False)

        termos = [t for t in re.findall(r"[a-zA-Z0-9_.]+", intencao) if "." in t or len(t) > 3]
        q = " ".join(termos) if termos else intencao
        hits = _CANON_MEM.recall(q, top_k=2)
        docs = [h["content"] for h in hits if h.get("quantum_resonance", 0.0) >= 12.0]
        if docs:
            return "\n[GROUND TRUTH STDLIB PYTHON]:\n" + "\n".join(docs) + "\n"
    except Exception:
        pass
    return ""

def _get_qa_kernel(cwd: str) -> IsolatedNotebookKernel:
    global _QA_KERNEL, _QA_CWD
    target_cwd = str(Path(cwd).resolve())
    if _QA_KERNEL is None or _QA_CWD != target_cwd:
        if _QA_KERNEL is not None:
            try: _QA_KERNEL.kill()
            except Exception: pass
        _QA_KERNEL = IsolatedNotebookKernel(cwd=Path(target_cwd))
        _QA_CWD = target_cwd
    return _QA_KERNEL

def validar_no_kernel_mea(codigo: str, cwd: str, forbid_raise: bool = False, syntax_only: bool = False) -> Tuple[bool, str]:
    if not codigo or not codigo.strip():
        return False, "Codigo vazio"
    try:
        compile(codigo, "<mea_qa>", "exec")
    except SyntaxError as e:
        return False, f"SyntaxError linha {e.lineno}: {e.msg}"

    if forbid_raise and re.search(r"\braise\s+", codigo):
        return False, "Uso de 'raise' detectado. Retorne None ou valor padrao seguro."

    low = codigo.lower()
    if syntax_only or len(codigo.splitlines()) > 150 or any(b in low for b in _BLOQUEADOS_EXEC):
        return True, "Sintaxe AST OK (execucao isolada dispensada)"

    try:
        kern = _get_qa_kernel(cwd)
        wrapper = f"exec(compile({json.dumps(codigo)}, '<mea_qa>', 'exec'), {{'__name__': '__main__'}})"
        r = kern.execute(wrapper, timeout=4.0)
        if not r.get("ok"):
            err_txt = (r.get("error") or r.get("stderr") or "Erro de Runtime").strip()
            linhas = [l for l in err_txt.splitlines() if l.strip()]
            resumo = " | ".join(linhas[-2:]) if linhas else "Erro de Runtime"
            return False, resumo[:220]
        out_ls = (r.get("stdout") or "").strip().splitlines()
        prev = f" -> {out_ls[0][:55]}" if out_ls else ""
        return True, f"EXIT 0{prev}"
    except Exception as ex:
        return False, f"Falha Kernel QA: {ex}"
