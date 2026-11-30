# -*- coding: utf-8 -*-
import contextlib
import json
import sys
from pathlib import Path

# Garante que nenhum print de import/warmup suje o canal JSON-RPC do stdout
with contextlib.redirect_stdout(sys.stderr):
    import mea_vault_app as m

SERVER_INFO = {"name": "neuroqrag-mea", "version": "1.0.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "mea_get_context",
        "description": "Busca cirurgica AST + docs em ~2ms (economiza ~89% de tokens comparado a ler arquivos inteiros).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Pergunta, simbolo, rota ou conceito a buscar"},
                "top_k": {"type": "integer", "description": "Quantidade maxima de blocos (padrao: 3)", "default": 3}
            },
            "required": ["query"]
        }
    },
    {
        "name": "mea_verify_patch",
        "description": "Firewall deterministico anti-alucinacao: verifica se funcoes, arquivos e rotas citados em um codigo/resposta existem no AST real do projeto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code_or_response": {"type": "string", "description": "Trecho de codigo, patch ou resposta gerada pela IA"},
                "query": {"type": "string", "description": "Pergunta original (opcional, para auditar claims numericos)", "default": ""}
            },
            "required": ["code_or_response"]
        }
    },
    {
        "name": "mea_blast_radius",
        "description": "Calcula os arquivos dependentes (Raio de Explosao) antes de modificar um modulo do repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Caminho relativo do arquivo (ex: mea_vault_app.py)"}
            },
            "required": ["file_path"]
        }
    },
    {
        "name": "mea_truth_audit",
        "description": "Audita arquivos Markdown contra o AST atual para encontrar citacoes quebradas de funcoes ou arquivos.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    }
]

def _call_tool(name: str, args: dict) -> str:
    if name == "mea_get_context":
        q = str(args.get("query", "")).strip()
        top_k = max(1, min(8, int(args.get("top_k", 3) or 3)))
        evs = m.qrag.recall(q, top_k=top_k)
        if not evs or evs[0]["quantum_resonance"] < 50.0:
            sc = evs[0]["quantum_resonance"] if evs else 0.0
            return f"ABSTENCAO_ACIONADA (score={sc}% < 50%). Nenhuma evidencia suficiente encontrada para: {q}"
        blocos = []
        for e in evs:
            if e["quantum_resonance"] >= 28.0:
                blocos.append(f"### {e['key']} (ressonancia: {e['quantum_resonance']}%)\n{e['content']}")
        return "\n\n---\n\n".join(blocos)

    if name == "mea_verify_patch":
        txt = str(args.get("code_or_response", ""))
        q = str(args.get("query", "")).strip()
        aud_cod = m.auditar_codigo_resposta(txt, m.INTEL_STATE["simbolos_reais"], m.INTEL_STATE["arquivos_reais"])
        if aud_cod["status"].startswith("VETO_"):
            return json.dumps({"aprovado": False, "status": aud_cod["status"], "motivo": aud_cod.get("motivo")}, ensure_ascii=False)
        if q:
            evs = m.qrag.recall(q, top_k=3)
            ctx = "\n---\n".join(e["content"][:1400] for e in evs if e["quantum_resonance"] >= 28.0)
            aud_cl = m.qrag.auditar_claims_detalhado(q, ctx, txt)
            return json.dumps({
                "aprovado": bool(aud_cl["aprovado"]),
                "status": aud_cl["status"],
                "motivo": aud_cl.get("motivo")
            }, ensure_ascii=False)
        return json.dumps({"aprovado": True, "status": aud_cod["status"]}, ensure_ascii=False)

    if name == "mea_blast_radius":
        rel = str(args.get("file_path", "")).strip()
        deps = m.calcular_impacto_arquivo(m.VAULT_DIR, rel, m.INTEL_STATE["arquivos_filtrados"])
        return json.dumps({"file": rel, "dependents_count": len(deps), "dependents": deps}, ensure_ascii=False)

    if name == "mea_truth_audit":
        import re
        md_files = [p for p in m.INTEL_STATE["arquivos_filtrados"] if p.suffix.lower() == ".md" and p.name != "__ARQUITETURA_MEA__.md"]
        simbolos = m.INTEL_STATE["simbolos_reais"]
        arqs = m.INTEL_STATE["arquivos_reais"]
        broken = []
        for md in md_files:
            rel = md.relative_to(m.VAULT_DIR).as_posix()
            txt = md.read_text(encoding="utf-8", errors="ignore")
            for ref in set(re.findall(r"`([a-zA-Z_][a-zA-Z0-9_]{3,})\(\)`", txt)):
                if ref not in simbolos:
                    broken.append({"doc": rel, "ref": f"{ref}()"})
            for fref in set(re.findall(r"`([a-zA-Z0-9_./-]+\.(?:py|js|html|css))`", txt)):
                if not any(ar == fref or ar.endswith("/" + fref) for ar in arqs):
                    broken.append({"doc": rel, "ref": fref})
        return json.dumps({"md_audited": len(md_files), "broken_refs": broken}, ensure_ascii=False)

    raise ValueError(f"Ferramenta desconhecida: {name}")

def _handle_req(req: dict):
    rid = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}

    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO
        }}
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            text = _call_tool(params.get("name", ""), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": f"Erro: {e}"}], "isError": True}}
    if rid is not None:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = _handle_req(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        except Exception as e:
            sys.stderr.write(f"[MCP ERROR] {e}\n")
            sys.stderr.flush()

if __name__ == "__main__":
    main()
