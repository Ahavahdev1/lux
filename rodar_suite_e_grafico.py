# -*- coding: utf-8 -*-
import html
import json
import os
import re
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "relatorio_testes"
LOG_DIR = OUT_DIR / "logs"
OUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

SUITES = [
    ("Qualidade & Anti-Alucinacao", "test_benchmark_calibrado.py", 120),
    ("Qualidade & Anti-Alucinacao", "test_zero_alucinacao_militar.py", 180),
    ("Qualidade & Anti-Alucinacao", "testar_tudo_agora.py", 120),
    ("Qualidade & Anti-Alucinacao", "test_benchmark_global_suite.py", 180),
    ("Qualidade & Anti-Alucinacao", "test_benchmark_real_ollama.py", 180),
    ("Qualidade & Anti-Alucinacao", "teste_prompt_sinonimos.py", 90),
    ("Determinismo & Red Team", "test_qrag_determinismo.py", 90),
    ("Determinismo & Red Team", "test_qrag_redteam_avancado.py", 90),
    ("Determinismo & Red Team", "test_qrag_stress_redteam.py", 90),
    ("Determinismo & Red Team", "test_qrag_zero_retention.py", 90),
    ("Determinismo & Red Team", "teste_estresse.py", 120),
    ("API & Integracao", "test_mea_vault_app_e2e.py", 120),
    ("API & Integracao", "teste_mea_obsidian.py", 120),
    ("API & Integracao", "test_cliente_servidor.py", 90),
    ("API & Integracao", "rodar_todas_perguntas.py", 180),
    ("Escala 1M & Concorrencia", "benchmark_1m_escala.py", 240),
    ("Escala 1M & Concorrencia", "benchmark_16_threads.py", 240),
]


def porta_aberta(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def subir_servidor(script: str, port: int, env: dict):
    if porta_aberta(port) or not (BASE / script).exists():
        return None
    proc = subprocess.Popen(
        [sys.executable, str(BASE / script)],
        cwd=str(BASE),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )
    for _ in range(30):
        if porta_aberta(port):
            return proc
        if proc.poll() is not None:
            return None
        time.sleep(0.5)
    return proc


def _num(s: str):
    if not s:
        return None
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def extrair_metricas(nome: str, txt: str) -> dict:
    m = {}
    # Fracoes do tipo 21/21, 11/11, 8/8 (prioriza linhas de resumo/placar)
    linhas_resumo = [ln for ln in txt.splitlines() if re.search(r"aprovad|homologad|placar|relat[o?]rio|in-domain|tudo|e2e|pentest", ln, re.I)]
    fonte_fracs = "\n".join(linhas_resumo) if linhas_resumo else txt
    fracs = re.findall(r"\b(\d+)\s*/\s*(\d+)\b", fonte_fracs) or re.findall(r"\b(\d+)\s*/\s*(\d+)\b", txt)
    valid_fracs = [(int(a), int(b)) for a, b in fracs if 0 < int(b) <= 500 and int(a) <= int(b)]
    if valid_fracs:
        a, b = valid_fracs[-1]
        m["passados"] = a
        m["total_casos"] = b
        m["taxa_acerto_pct"] = round((a / b) * 100.0, 2)

    # Percentual explicito de aprovacao / in-domain / ood / alucinacao
    if (g := re.search(r"IN-DOMAIN[^\d\n]*(\d+(?:[.,]\d+)?)%", txt, re.I)):
        m["in_domain_pct"] = _num(g.group(1))
    if (g := re.search(r"ABSTEN[C?][A?]O CALIBRADA[^\d\n]*(\d+(?:[.,]\d+)?)%", txt, re.I)):
        m["ood_pct"] = _num(g.group(1))
    if (g := re.search(r"ALUCINA[C?][A?]O[^\d\n]*(\d+(?:[.,]\d+)?)%", txt, re.I)):
        m["alucinacao_pct"] = _num(g.group(1))

    # Latencias ms (media, p50, p95, p99)
    if (g := re.search(r"p50\s*[=:]\s*(\d+(?:[.,]\d+)?)\s*ms", txt, re.I)):
        m["p50_ms"] = _num(g.group(1))
    if (g := re.search(r"p95\s*[=:]\s*(\d+(?:[.,]\d+)?)\s*ms", txt, re.I)):
        m["p95_ms"] = _num(g.group(1))
    if (g := re.search(r"p99\s*[=:]\s*(\d+(?:[.,]\d+)?)\s*ms", txt, re.I)):
        m["p99_ms"] = _num(g.group(1))

    ms_vals = [_num(x) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*ms", txt, re.I)]
    ms_vals = [x for x in ms_vals if x is not None and x < 60000]
    if ms_vals:
        m["lat_media_ms"] = round(sum(ms_vals) / len(ms_vals), 3)

    # QPS / Docs/s / RAM MB
    qps_matches = [_num(x) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*QPS", txt, re.I)]
    if qps_matches:
        m["qps"] = max(qps_matches)
    if (g := re.search(r"(\d+(?:[.,]\d+)?)\s*docs/s", txt, re.I)):
        m["docs_por_s"] = _num(g.group(1))
    if (g := re.search(r"(\d+(?:[.,]\d+)?)\s*MB", txt, re.I)):
        m["ram_mb"] = _num(g.group(1))

    return m


def gerar_png(resultados: list, resumo_global: dict):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as ex:
        print(f"[Aviso] matplotlib indisponivel ({ex}). HTML interativo sera gerado normalmente.")
        return None

    plt.style.use("dark_background")
    fig, axes = plt.subplots(2, 2, figsize=(16, 10), facecolor="#0f172a")
    fig.suptitle(
        f"MEA / Q-RAG Dashboard de Testes & Metricas ({resumo_global['passaram']}/{resumo_global['total']} Aprovados)",
        fontsize=15, fontweight="bold", color="#f8fafc", y=0.97
    )

    # 1) Tempo de execucao e status por script
    ax = axes[0, 0]
    ax.set_facecolor("#1e293b")
    nomes = [r["script"].replace(".py", "") for r in resultados]
    durs = [r["duracao_s"] for r in resultados]
    cores = ["#22c55e" if r["status"] == "PASSOU" else ("#f59e0b" if r["status"] == "TIMEOUT" else "#ef4444") for r in resultados]
    y_pos = range(len(nomes))
    ax.barh(list(y_pos), durs, color=cores, height=0.7)
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(nomes, fontsize=8, color="#e2e8f0")
    ax.invert_yaxis()
    ax.set_xlabel("Tempo (s)", color="#cbd5e1")
    ax.set_title("Status e Duracao por Suite", color="#38bdf8", fontweight="bold")
    ax.grid(axis="x", alpha=0.2)

    # 2) Taxa de acerto (%) das suites com contagem X/Y
    ax = axes[0, 1]
    ax.set_facecolor("#1e293b")
    com_taxa = [r for r in resultados if "taxa_acerto_pct" in r["metricas"]]
    if com_taxa:
        n2 = [r["script"].replace(".py", "") for r in com_taxa]
        v2 = [r["metricas"]["taxa_acerto_pct"] for r in com_taxa]
        c2 = ["#22c55e" if v >= 99.9 else ("#eab308" if v >= 80 else "#ef4444") for v in v2]
        ax.bar(range(len(n2)), v2, color=c2, width=0.6)
        ax.set_xticks(range(len(n2)))
        ax.set_xticklabels(n2, rotation=28, ha="right", fontsize=8, color="#e2e8f0")
        ax.set_ylim(0, 110)
        for i, v in enumerate(v2):
            ax.text(i, v + 2, f"{v:.1f}%", ha="center", fontsize=8, color="#f8fafc")
    else:
        ax.text(0.5, 0.5, "Sem contagens X/Y parseadas", ha="center", va="center", color="#94a3b8")
    ax.set_title("Taxa de Aprovacao por Suite (%)", color="#38bdf8", fontweight="bold")
    ax.grid(axis="y", alpha=0.2)

    # 3) Latencia media observada (ms) por script
    ax = axes[1, 0]
    ax.set_facecolor("#1e293b")
    com_lat = [r for r in resultados if "lat_media_ms" in r["metricas"]][:12]
    if com_lat:
        n3 = [r["script"].replace(".py", "") for r in com_lat]
        v3 = [r["metricas"]["lat_media_ms"] for r in com_lat]
        ax.bar(range(len(n3)), v3, color="#a855f7", width=0.6)
        ax.set_xticks(range(len(n3)))
        ax.set_xticklabels(n3, rotation=28, ha="right", fontsize=8, color="#e2e8f0")
        for i, v in enumerate(v3):
            ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=7.5, color="#f8fafc")
    else:
        ax.text(0.5, 0.5, "Sem latencias ms parseadas", ha="center", va="center", color="#94a3b8")
    ax.set_ylabel("ms", color="#cbd5e1")
    ax.set_title("Latencia Media Reportada (ms)", color="#38bdf8", fontweight="bold")
    ax.grid(axis="y", alpha=0.2)

    # 4) Resumo por categoria (Passou vs Falhou) + Escala QPS
    ax = axes[1, 1]
    ax.set_facecolor("#1e293b")
    cats = []
    for r in resultados:
        if r["categoria"] not in cats:
            cats.append(r["categoria"])
    ok_cat = [sum(1 for r in resultados if r["categoria"] == c and r["status"] == "PASSOU") for c in cats]
    fail_cat = [sum(1 for r in resultados if r["categoria"] == c and r["status"] != "PASSOU") for c in cats]
    x4 = range(len(cats))
    ax.bar(x4, ok_cat, label="PASSOU", color="#22c55e", width=0.5)
    ax.bar(x4, fail_cat, bottom=ok_cat, label="FALHOU/TIMEOUT", color="#ef4444", width=0.5)
    ax.set_xticks(list(x4))
    ax.set_xticklabels(cats, rotation=15, ha="right", fontsize=8.5, color="#e2e8f0")
    ax.legend(facecolor="#0f172a", edgecolor="#334155")
    ax.set_title("Aprovacao por Categoria", color="#38bdf8", fontweight="bold")
    ax.grid(axis="y", alpha=0.2)

    plt.tight_layout(rect=[0, 0.02, 1, 0.94])
    png_path = OUT_DIR / "dashboard_metricas.png"
    fig.savefig(png_path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    return png_path


def gerar_html(resultados: list, resumo_global: dict):
    dados_js = json.dumps({"resumo": resumo_global, "resultados": resultados}, ensure_ascii=False).replace("</", "<\\/")
    linhas_tabela = []
    for i, r in enumerate(resultados):
        badge = (
            '<span class="badge ok">PASSOU</span>'
            if r["status"] == "PASSOU"
            else f'<span class="badge fail">{html.escape(r["status"])}</span>'
        )
        m_items = []
        met = r["metricas"]
        if "passados" in met:
            m_items.append(f"{met['passados']}/{met['total_casos']} ({met['taxa_acerto_pct']}%)")
        if "in_domain_pct" in met:
            m_items.append(f"In-Domain: {met['in_domain_pct']}%")
        if "ood_pct" in met:
            m_items.append(f"OOD: {met['ood_pct']}%")
        if "alucinacao_pct" in met:
            m_items.append(f"Aluc: {met['alucinacao_pct']}%")
        if "p50_ms" in met:
            m_items.append(f"p50={met['p50_ms']}ms")
        if "p95_ms" in met:
            m_items.append(f"p95={met['p95_ms']}ms")
        if "qps" in met:
            m_items.append(f"{met['qps']} QPS")
        if "ram_mb" in met:
            m_items.append(f"{met['ram_mb']} MB")
        if "lat_media_ms" in met and "p50_ms" not in met:
            m_items.append(f"lat~{met['lat_media_ms']}ms")
        met_str = " | ".join(m_items) if m_items else "-"
        log_esc = html.escape(r["log_resumo"])
        linhas_tabela.append(f"""
        <tr>
          <td>{html.escape(r['categoria'])}</td>
          <td><strong>{html.escape(r['script'])}</strong></td>
          <td>{badge}</td>
          <td>{r['duracao_s']:.2f}s</td>
          <td class="mono">{html.escape(met_str)}</td>
          <td><button onclick="toggleLog({i})">Ver log</button></td>
        </tr>
        <tr id="log-{i}" class="log-row" style="display:none">
          <td colspan="6"><pre>{log_esc}</pre></td>
        </tr>""")

    html_out = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<title>MEA / Q-RAG ? Dashboard Completo de Testes</title>
<style>
  body {{ margin:0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background:#0b1120; color:#e2e8f0; }}
  .wrap {{ max-width:1380px; margin:0 auto; padding:24px; }}
  h1 {{ margin:0 0 6px; font-size:24px; color:#f8fafc; }}
  .sub {{ color:#94a3b8; font-size:13px; margin-bottom:20px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:14px; margin-bottom:22px; }}
  .kpi {{ background:#111827; border:1px solid #1e293b; border-radius:10px; padding:16px; }}
  .kpi .lbl {{ font-size:12px; color:#94a3b8; text-transform:uppercase; }}
  .kpi .val {{ font-size:26px; font-weight:700; margin-top:6px; color:#38bdf8; }}
  .kpi .val.ok {{ color:#22c55e; }} .kpi .val.fail {{ color:#ef4444; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-bottom:22px; }}
  .card {{ background:#111827; border:1px solid #1e293b; border-radius:10px; padding:16px; }}
  .card h3 {{ margin:0 0 12px; font-size:15px; color:#38bdf8; }}
  canvas {{ width:100%; height:320px; display:block; }}
  table {{ width:100%; border-collapse:collapse; background:#111827; border:1px solid #1e293b; border-radius:10px; overflow:hidden; font-size:13px; }}
  th, td {{ padding:10px 12px; border-bottom:1px solid #1e293b; text-align:left; }}
  th {{ background:#0f172a; color:#94a3b8; font-weight:600; }}
  .mono {{ font-family:Consolas, monospace; font-size:12px; color:#cbd5e1; }}
  .badge {{ padding:3px 8px; border-radius:999px; font-size:11px; font-weight:700; }}
  .badge.ok {{ background:#14532d; color:#86efac; }}
  .badge.fail {{ background:#7f1d1d; color:#fca5a5; }}
  button {{ background:#1e293b; color:#e2e8f0; border:1px solid #334155; padding:4px 10px; border-radius:6px; cursor:pointer; font-size:12px; }}
  button:hover {{ background:#334155; }}
  .log-row pre {{ margin:0; max-height:280px; overflow:auto; background:#020617; padding:12px; border-radius:6px; font-size:11.5px; color:#cbd5e1; white-space:pre-wrap; }}
  @media (max-width:960px) {{ .grid {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>MEA / Q-RAG ? Dashboard Geral de Testes &amp; Metricas</h1>
  <div class="sub">Gerado em {html.escape(resumo_global['timestamp'])} | Diretorio: {html.escape(str(BASE))}</div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Suites Executadas</div><div class="val">{resumo_global['total']}</div></div>
    <div class="kpi"><div class="lbl">Aprovadas</div><div class="val ok">{resumo_global['passaram']}</div></div>
    <div class="kpi"><div class="lbl">Falharam / Timeout</div><div class="val {'fail' if resumo_global['falharam'] else 'ok'}">{resumo_global['falharam']}</div></div>
    <div class="kpi"><div class="lbl">Taxa Global</div><div class="val ok">{resumo_global['taxa_global_pct']}%</div></div>
    <div class="kpi"><div class="lbl">Tempo Total</div><div class="val">{resumo_global['tempo_total_s']}s</div></div>
  </div>

  <div class="grid">
    <div class="card"><h3>Duracao por Suite (segundos)</h3><canvas id="cDur"></canvas></div>
    <div class="card"><h3>Taxa de Aprovacao Extraida (%)</h3><canvas id="cAcc"></canvas></div>
    <div class="card"><h3>Latencia Media Observada (ms)</h3><canvas id="cLat"></canvas></div>
    <div class="card"><h3>Aprovacao por Categoria</h3><canvas id="cCat"></canvas></div>
  </div>

  <table>
    <thead>
      <tr><th>Categoria</th><th>Script</th><th>Status</th><th>Duracao</th><th>Metricas Extraidas</th><th>Log</th></tr>
    </thead>
    <tbody>
      {''.join(linhas_tabela)}
    </tbody>
  </table>
</div>
<script>
const DATA = {dados_js};
function toggleLog(i) {{
  const el = document.getElementById('log-' + i);
  el.style.display = (el.style.display === 'none') ? 'table-row' : 'none';
}}
function drawHBar(id, items) {{
  const c = document.getElementById(id), ctx = c.getContext('2d');
  const W = c.width = c.clientWidth * 2, H = c.height = Math.max(640, items.length * 32);
  c.style.height = (H / 2) + 'px';
  ctx.scale(2, 2);
  const w = W / 2, h = H / 2, padL = 185, padR = 48, padT = 10, padB = 18;
  const maxV = Math.max(1, ...items.map(x => x.val));
  const rowH = (h - padT - padB) / Math.max(1, items.length);
  ctx.font = '11px Segoe UI';
  items.forEach((it, i) => {{
    const y = padT + i * rowH;
    ctx.fillStyle = '#cbd5e1';
    ctx.textAlign = 'right';
    ctx.fillText(it.label.slice(0, 26), padL - 8, y + rowH * 0.68);
    const bw = ((w - padL - padR) * it.val) / maxV;
    ctx.fillStyle = it.color;
    ctx.fillRect(padL, y + 3, Math.max(2, bw), Math.max(8, rowH - 7));
    ctx.fillStyle = '#f8fafc';
    ctx.textAlign = 'left';
    ctx.fillText(it.txt, padL + bw + 6, y + rowH * 0.68);
  }});
}}
drawHBar('cDur', DATA.resultados.map(r => ({{
  label: r.script.replace('.py', ''),
  val: r.duracao_s,
  txt: r.duracao_s.toFixed(2) + 's',
  color: r.status === 'PASSOU' ? '#22c55e' : '#ef4444'
}})));
const accItems = DATA.resultados.filter(r => r.metricas.taxa_acerto_pct !== undefined).map(r => ({{
  label: r.script.replace('.py', ''),
  val: r.metricas.taxa_acerto_pct,
  txt: r.metricas.taxa_acerto_pct + '%',
  color: r.metricas.taxa_acerto_pct >= 99.9 ? '#22c55e' : '#eab308'
}}));
drawHBar('cAcc', accItems.length ? accItems : [{{label:'Sem X/Y', val:0, txt:'0', color:'#64748b'}}]);
const latItems = DATA.resultados.filter(r => r.metricas.lat_media_ms !== undefined).map(r => ({{
  label: r.script.replace('.py', ''),
  val: r.metricas.lat_media_ms,
  txt: r.metricas.lat_media_ms + ' ms',
  color: '#a855f7'
}}));
drawHBar('cLat', latItems.length ? latItems : [{{label:'Sem ms', val:0, txt:'0', color:'#64748b'}}]);

const cats = [...new Set(DATA.resultados.map(r => r.categoria))];
drawHBar('cCat', cats.map(cat => {{
  const sub = DATA.resultados.filter(r => r.categoria === cat);
  const ok = sub.filter(r => r.status === 'PASSOU').length;
  return {{
    label: cat,
    val: (ok / sub.length) * 100,
    txt: ok + '/' + sub.length + ' (' + Math.round((ok / sub.length) * 100) + '%)',
    color: ok === sub.length ? '#38bdf8' : '#f59e0b'
  }};
}}));
</script>
</body>
</html>"""
    html_path = OUT_DIR / "dashboard_metricas.html"
    html_path.write_text(html_out, encoding="utf-8")
    return html_path


def main():
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"

    procs_iniciados = []
    try:
        print("[1/3] Verificando servidores locais (8001 / 8002)...")
        for srv, porta in (("qrag_server.py", 8001), ("mea_vault_app.py", 8002)):
            p = subir_servidor(srv, porta, env)
            if p is not None:
                procs_iniciados.append((srv, p))
                print(f"  -> Servidor {srv} iniciado em background na porta {porta}.")

        print("[2/3] Executando todas as suites de testes e benchmarks...\n")
        resultados = []
        t_global = time.perf_counter()

        for cat, script, timeout_s in SUITES:
            arq = BASE / script
            if not arq.exists():
                continue
            print(f"  >>> Rodando {script} ...", flush=True)
            t0 = time.perf_counter()
            try:
                proc = subprocess.run(
                    [sys.executable, str(arq)],
                    cwd=str(BASE),
                    env=env,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_s,
                )
                dur = round(time.perf_counter() - t0, 3)
                saida = (proc.stdout or "") + ("\n[STDERR]\n" + proc.stderr if proc.stderr else "")
                status = "PASSOU" if proc.returncode == 0 else f"FALHOU ({proc.returncode})"
            except subprocess.TimeoutExpired as ex:
                dur = round(time.perf_counter() - t0, 3)
                saida = f"[TIMEOUT apos {timeout_s}s]\n" + str(ex.stdout or "")
                status = "TIMEOUT"

            (LOG_DIR / f"{script}.log").write_text(saida, encoding="utf-8")
            met = extrair_metricas(script, saida)
            print(f"      [{status}] em {dur:.2f}s | metricas={met}")
            resultados.append({
                "categoria": cat,
                "script": script,
                "status": status,
                "duracao_s": dur,
                "metricas": met,
                "log_resumo": saida[-6000:],
            })

        total = len(resultados)
        passaram = sum(1 for r in resultados if r["status"] == "PASSOU")
        falharam = total - passaram
        resumo_global = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total": total,
            "passaram": passaram,
            "falharam": falharam,
            "taxa_global_pct": round((passaram / total) * 100.0, 2) if total else 0.0,
            "tempo_total_s": round(time.perf_counter() - t_global, 2),
        }

        print("\n[3/3] Gerando JSON, PNG e Dashboard HTML...")
        (OUT_DIR / "metricas_consolidadas.json").write_text(
            json.dumps({"resumo": resumo_global, "resultados": resultados}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        png_p = gerar_png(resultados, resumo_global)
        html_p = gerar_html(resultados, resumo_global)
        print(f"  -> JSON: {OUT_DIR / 'metricas_consolidadas.json'}")
        if png_p:
            print(f"  -> PNG : {png_p}")
        print(f"  -> HTML: {html_p}")
        print(f"\nPLACAR FINAL: {passaram}/{total} suites aprovadas ({resumo_global['taxa_global_pct']}%) em {resumo_global['tempo_total_s']}s")

    finally:
        for srv, p in procs_iniciados:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except Exception:
                    p.kill()
                print(f"  -> Servidor temporario {srv} encerrado.")


if __name__ == "__main__":
    main()
