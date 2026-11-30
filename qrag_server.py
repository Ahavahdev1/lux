# -*- coding: utf-8 -*-
"""
MEA Q-GUARD SERVER v3.0 - Auditoria Factual Deterministica & Zero-Retention
"""

import os
import secrets
import time
from typing import Any, Dict, List, Tuple

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mea.qrag import QuantumFractalMemory

load_dotenv(override=True)

OLLAMA_HOST = (os.getenv("OLLAMA_HOST") or "http://127.0.0.1:11434").strip().rstrip("/")
if not OLLAMA_HOST.startswith(("http://", "https://")):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
if OLLAMA_HOST.startswith("http://0.0.0.0"):
    OLLAMA_HOST = OLLAMA_HOST.replace("http://0.0.0.0", "http://127.0.0.1", 1)
if ":" not in OLLAMA_HOST.split("://", 1)[1]:
    OLLAMA_HOST = f"{OLLAMA_HOST}:11434"

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:1.5b")
QGUARD_API_KEY = os.getenv("QGUARD_API_KEY", "").strip()
MAX_BODY_BYTES = int(os.getenv("QGUARD_MAX_BODY_BYTES", str(512 * 1024)))

app = FastAPI(
    title="MEA Q-Guard Deterministic AI Audit Gateway",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def limite_payload_anti_oom(request: Request, call_next):
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return JSONResponse(
            status_code=413,
            content={"status": "blocked", "motivo": "PAYLOAD_TOO_LARGE_MAX_512KB"}
        )
    return await call_next(request)


def _validar_chave(x_qguard_key: str | None) -> None:
    if not QGUARD_API_KEY:
        return
    if not x_qguard_key:
        raise HTTPException(status_code=401, detail="Header X-QGuard-Key ausente.")
    if not secrets.compare_digest(x_qguard_key, QGUARD_API_KEY):
        raise HTTPException(status_code=403, detail="X-QGuard-Key invalida.")


class AuditPayload(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)
    documents: List[Dict[str, str]] = Field(..., min_length=1, max_length=250)
    llm_response: str = Field(..., min_length=1, max_length=20000)
    top_k: int = Field(default=3, ge=1, le=10)
    custom_antonyms: List[Tuple[str, str]] = Field(default_factory=list, max_length=100)


class TransientQueryPayload(BaseModel):
    documents: List[Dict[str, str]] = Field(..., min_length=1, max_length=250)
    prompt: str = Field(..., min_length=1, max_length=4000)
    top_k: int = Field(default=3, ge=1, le=10)
    custom_antonyms: List[Tuple[str, str]] = Field(default_factory=list, max_length=100)


@app.get("/api/v1/ai/status")
def status_ai():
    return {
        "status": "secure",
        "mode": "Zero-Retention / Stateless RAM-Only",
        "engine": "MEA Q-Guard Deterministic Fact Auditor",
        "endpoints": ["/api/v1/ai/audit", "/api/v1/ai/query-stateless"],
        "auth_enabled": bool(QGUARD_API_KEY),
        "ollama_model": OLLAMA_MODEL,
    }


@app.post("/api/v1/ai/audit")
def auditar_llm_externa(payload: AuditPayload, x_qguard_key: str | None = Header(default=None)):
    """Modo A (Bring Your Own LLM): audita em < 1 ms na CPU sem chamar LLM."""
    _validar_chave(x_qguard_key)
    t0 = time.perf_counter()

    qrag = QuantumFractalMemory(memory_file=None, n_qubits=64)
    for idx, doc in enumerate(payload.documents):
        qrag.remember(
            key=doc.get("key", f"doc_{idx}"),
            content=str(doc.get("content", ""))[:16000],
            category=doc.get("category", "general"),
        )

    evidencias = qrag.recall(payload.query, top_k=payload.top_k)
    if not evidencias:
        return {
            "aprovado": False,
            "status": "BLOQUEIO_DETERMINISTICO",
            "motivo": "Zero coerencia factual entre a pergunta e os documentos fornecidos.",
            "evidencias_utilizadas": [],
            "resposta_segura": "Não possuo informações suficientes nos documentos fornecidos para responder a esta pergunta.",
            "latencia_ms": round((time.perf_counter() - t0) * 1000, 3),
        }

    contexto_oficial = "\n\n".join([f"[{ev['key']}]:\n{ev['content']}" for ev in evidencias])
    audit = qrag.auditar_resposta(
        query=payload.query,
        conteudo_oficial=contexto_oficial,
        texto_gerado=payload.llm_response,
        fallback_seguro=evidencias[0]["content"],
        custom_antonyms=payload.custom_antonyms,
    )

    aprovado = audit["status"] == "SUCESSO_AUDITADO_TOTAL"
    return {
        "aprovado": aprovado,
        "status": audit["status"],
        "motivo": audit.get("motivo"),
        "evidencias_utilizadas": evidencias,
        "resposta_segura": audit["resposta_segura"],
        "latencia_ms": round((time.perf_counter() - t0) * 1000, 3),
    }


@app.post("/api/v1/ai/query-stateless")
async def consultar_ia_stateless(
    payload: TransientQueryPayload,
    x_qguard_key: str | None = Header(default=None),
):
    """Modo B (RAG Completo Zero-Retention): busca em RAM + Ollama/LLM + auditoria deterministica."""
    _validar_chave(x_qguard_key)

    try:
        qrag = QuantumFractalMemory(memory_file=None, n_qubits=64)
        for idx, doc in enumerate(payload.documents):
            qrag.remember(
                key=doc.get("key", f"doc_{idx}"),
                content=str(doc.get("content", ""))[:16000],
                category=doc.get("category", "general"),
            )

        evidencias = qrag.recall(payload.prompt, top_k=payload.top_k)
        if not evidencias:
            return {
                "status": "BLOQUEIO_DETERMINISTICO",
                "evidencias_utilizadas": [],
                "resposta_segura": "Não possuo informações suficientes nos documentos fornecidos para responder a esta pergunta."
            }

        contexto_oficial = "\n\n".join([f"[{ev['key']}]:\n{ev['content']}" for ev in evidencias])
        system_prompt = (
            "Você é um assistente corporativo estritamente determinístico. "
            "Responda à pergunta baseando-se APENAS nos documentos fornecidos abaixo. "
            "Mantenha exatamente os mesmos números, unidades, polaridade e nomes dos documentos.\n\n"
            f"DOCUMENTOS DE REFERÊNCIA:\n{contexto_oficial}"
        )

        ollama_url = f"{OLLAMA_HOST}/api/generate"
        req_payload = {
            "model": OLLAMA_MODEL,
            "prompt": f"{system_prompt}\n\nPERGUNTA:\n{payload.prompt}\n\nRESPOSTA:",
            "stream": False,
            "options": {"temperature": 0.0, "num_ctx": 4096}
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(ollama_url, json=req_payload)
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail="Erro ao comunicar com motor de IA.")
            resposta_llm = resp.json().get("response", "").strip()

        audit = qrag.auditar_resposta(
            query=payload.prompt,
            conteudo_oficial=contexto_oficial,
            texto_gerado=resposta_llm,
            fallback_seguro=evidencias[0]["content"],
            custom_antonyms=payload.custom_antonyms,
        )

        if audit["status"] != "SUCESSO_AUDITADO_TOTAL":
            return {
                "status": audit["status"],
                "motivo_auditoria": audit.get("motivo"),
                "evidencias_utilizadas": evidencias,
                "resposta_segura": audit["resposta_segura"],
            }

        return {
            "status": "SUCESSO_ZERO_RETENTION",
            "evidencias_utilizadas": evidencias,
            "resposta_segura": resposta_llm
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


os.makedirs("public", exist_ok=True)


@app.get("/")
def raiz():
    return RedirectResponse(url="/index.html")


app.mount("/app", StaticFiles(directory="public", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("QRAG_PORT", 8001))
    print(f"[*] MEA Q-Guard Server rodando em http://localhost:{port}")
    uvicorn.run("qrag_server:app", host="127.0.0.1", port=port, reload=False)
