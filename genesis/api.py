"""API FastAPI — interface HTTP do Genesis."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .core import GenesisCore
from .memory import Memory

app = FastAPI(title="PROJECT GENESIS", version="0.1.0",
              description="Infraestrutura de IA coletiva, modular e open source — Fase 1: Fundação")

_core: GenesisCore | None = None


def get_core() -> GenesisCore:
    global _core
    if _core is None:
        _core = GenesisCore()
    return _core


def reset_core() -> None:
    """Só para testes: descarta o singleton (ex.: trocar GENESIS_DB_PATH)."""
    global _core
    _core = None


class TaskRequest(BaseModel):
    task: str = Field(..., min_length=1, description="Solicitação em linguagem natural")
    agent: str = Field("auto", description="auto | research | developer | analyst | reviewer")


class MemoryRequest(BaseModel):
    kind: str = "note"
    content: str = Field(..., min_length=1)
    source: str = ""


@app.get("/health")
def health():
    core = get_core()
    return {
        "status": "ok",
        "version": "0.1.0",
        "llm_provider": core.llm.name,
        "llm_model": getattr(core.llm, "model", "fallback-offline"),
        "agents": [a["name"] for a in core.list_agents()],
    }


@app.post("/task")
def run_task(req: TaskRequest):
    core = get_core()
    try:
        r = core.run_task(req.task, req.agent)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "task": r.task, "agent": r.agent, "output": r.output,
        "confidence": r.confidence, "quality": r.quality,
        "issues": r.issues, "provider": r.provider,
    }


@app.get("/agents")
def agents():
    return {"agents": get_core().list_agents()}


@app.get("/memory")
def list_memory(kind: str | None = None, limit: int = 20):
    return {"memories": get_core().memory.list(kind=kind, limit=limit)}


@app.post("/memory")
def save_memory(req: MemoryRequest):
    mid = get_core().memory.save(req.kind, req.content, source=req.source)
    return {"id": mid, "kind": req.kind, "content": req.content}


@app.get("/evolution/history")
def evolution_history():
    return get_core().evolution.history()


@app.post("/evolution/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: int):
    ok = get_core().evolution.approve(proposal_id)
    if not ok:
        raise HTTPException(status_code=404, detail="proposta não encontrada")
    return {"id": proposal_id, "status": "approved",
            "note": "Aprovação NÃO aplica a mudança em produção na Fase 1."}


@app.post("/evolution/proposals/{proposal_id}/reject")
def reject_proposal(proposal_id: int):
    ok = get_core().evolution.reject(proposal_id)
    if not ok:
        raise HTTPException(status_code=404, detail="proposta não encontrada")
    return {"id": proposal_id, "status": "rejected"}


@app.get("/")
def index():
    html = Path(__file__).parent.parent / "static" / "index.html"
    if html.exists():
        return FileResponse(html)
    return {"message": "PROJECT GENESIS — Fase 1. Veja /docs"}
