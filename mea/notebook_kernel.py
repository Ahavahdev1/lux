# -*- coding: utf-8 -*-
import ast, base64, io, json, os, queue, subprocess, sys, threading, time, traceback
from collections import deque
from pathlib import Path
from typing import Any, Dict, Optional

def _worker_main():
    os.environ["MPLBACKEND"] = "Agg"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    cwd = os.getcwd()
    if cwd not in sys.path: sys.path.insert(0, cwd)
    if hasattr(sys.stdin, "reconfigure"): sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    proto_out = sys.stdout
    def _nb_sh(c):
        _r = subprocess.run(c, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if _r.stdout: print(_r.stdout, end="")
        if _r.stderr: print(_r.stderr, end="", file=sys.stderr)
    ns: Dict[str, Any] = {"__name__": "__main__", "_sh": _nb_sh}
    exec_count = 0
    while True:
        line = sys.stdin.readline()
        if not line: break
        line = line.strip()
        if not line: continue
        try: req = json.loads(line)
        except Exception as e:
            proto_out.write(json.dumps({"ok": False, "error": f"JSON error: {e}"}) + "\n")
            proto_out.flush(); continue
        code = req.get("code", "")
        exec_count += 1
        cell_name = f"<cell-{exec_count}>"
        out_buf, err_buf = io.StringIO(), io.StringIO()
        result_repr, result_html, images, err_trace = "", "", [], ""
        t0 = time.perf_counter()
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out_buf, err_buf
        try:
            _prep = []
            for _ln in code.splitlines():
                _st = _ln.lstrip()
                if _st.startswith("!"): _prep.append(f"{_ln[:len(_ln)-len(_st)]}_sh({json.dumps(_st[1:].strip())})")
                else: _prep.append(_ln)
            tree = ast.parse("\n".join(_prep), mode="exec")
            last_expr = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last_expr = ast.Expression(body=tree.body.pop().value)
                ast.fix_missing_locations(last_expr)
            exec(compile(tree, cell_name, "exec"), ns, ns)
            if last_expr is not None:
                val = eval(compile(last_expr, cell_name, "eval"), ns, ns)
                if val is not None:
                    result_repr = repr(val)
                    if hasattr(val, "_repr_html_"):
                        try: result_html = str(val._repr_html_())
                        except Exception: pass
            if "matplotlib.pyplot" in sys.modules:
                try:
                    plt = sys.modules["matplotlib.pyplot"]
                    for fnum in list(plt.get_fignums()):
                        fig = plt.figure(fnum); b = io.BytesIO()
                        fig.savefig(b, format="png", bbox_inches="tight", dpi=110)
                        images.append(base64.b64encode(b.getvalue()).decode("ascii"))
                        plt.close(fig)
                except Exception: pass
        except Exception:
            _rtb = traceback.format_exc().splitlines()
            _ic = next((_k for _k, _ln in enumerate(_rtb) if 'File "<cell-' in _ln), None)
            err_trace = "\n".join(([_rtb[0]] + _rtb[_ic:]) if _ic is not None else _rtb)
        finally: sys.stdout, sys.stderr = old_out, old_err
        ms = round((time.perf_counter() - t0) * 1000, 2)
        resp = {"ok": not bool(err_trace), "exec_count": exec_count, "stdout": out_buf.getvalue(), "stderr": err_buf.getvalue(), "result": result_repr, "html": result_html, "images": images, "error": err_trace, "ms": ms}
        proto_out.write(json.dumps(resp, ensure_ascii=False) + "\n")
        proto_out.flush()

class IsolatedNotebookKernel:
    def __init__(self, cwd: Optional[Path] = None):
        self.cwd = Path(cwd or Path.cwd()).resolve()
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._q: Optional[queue.Queue] = None
        self._err_tail: deque = deque(maxlen=40)
    def _start(self):
        env = os.environ.copy(); env["MPLBACKEND"] = "Agg"; env["PYTHONIOENCODING"] = "utf-8"; env["PYTHONUNBUFFERED"] = "1"
        self._proc = subprocess.Popen([sys.executable, "-u", str(Path(__file__).resolve()), "--worker"], cwd=str(self.cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env)
        q: queue.Queue = queue.Queue(); self._q = q; proc_ref = self._proc; err_tail = self._err_tail; err_tail.clear()
        def _r_out():
            try:
                while proc_ref.stdout:
                    ln = proc_ref.stdout.readline()
                    if not ln: break
                    q.put(ln)
            except Exception: pass
            finally: q.put(None)
        def _r_err():
            try:
                while proc_ref.stderr:
                    ln = proc_ref.stderr.readline()
                    if not ln: break
                    err_tail.append(ln.rstrip())
            except Exception: pass
        threading.Thread(target=_r_out, daemon=True).start()
        threading.Thread(target=_r_err, daemon=True).start()
    def kill(self):
        if self._proc is not None:
            pid = self._proc.pid
            try:
                if os.name == "nt": subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=5)
                else: self._proc.kill()
            except Exception: pass
            self._proc = None; self._q = None
    def restart(self):
        with self._lock: self.kill(); self._start(); return {"status": "RESTARTED", "pid": self._proc.pid if self._proc else None}
    def execute(self, code: str, timeout: float = 20.0) -> Dict[str, Any]:
        with self._lock:
            if self._proc is None or self._proc.poll() is not None: self._start()
            try: self._proc.stdin.write(json.dumps({"code": code}, ensure_ascii=False) + "\n"); self._proc.stdin.flush()
            except Exception as e: self.kill(); return {"ok": False, "timeout": False, "error": f"Send error: {e}", "ms": 0}
            t0 = time.perf_counter(); deadline = t0 + timeout
            while True:
                rem = max(0.05, deadline - time.perf_counter())
                try: raw = self._q.get(timeout=rem)
                except queue.Empty:
                    self.kill()
                    return {"ok": False, "timeout": True, "exec_count": 0, "stdout": "", "stderr": "", "result": "", "html": "", "images": [], "error": f"TIMEOUT ({timeout}s): Loop infinito encerrado via taskkill sem travar o servidor.", "ms": round((time.perf_counter() - t0) * 1000, 1)}
                if raw is None:
                    tail = "\n".join(self._err_tail)
                    self.kill()
                    return {"ok": False, "timeout": False, "error": f"Kernel encerrou.\n{tail}", "ms": round((time.perf_counter() - t0) * 1000, 1)}
                s = raw.strip()
                if s.startswith("{"):
                    try: d = json.loads(s); d["timeout"] = False; return d
                    except Exception: pass

if __name__ == "__main__":
    if "--worker" in sys.argv: _worker_main()
