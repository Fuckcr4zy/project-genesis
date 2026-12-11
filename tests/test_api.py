"""Testes da API — Fase 2. Usam TestClient com um Core isolado (SQLite temporário)."""
import os
import tempfile
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from genesis.api import app
from genesis.core import GenesisCore


@pytest.fixture()
def client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    core = GenesisCore(db_path=path)
    with patch("genesis.api.get_core", return_value=core):
        yield TestClient(app)
    os.unlink(path)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    # Fase 3: 6 agentes (research, developer, analyst, reviewer, critic, synthesizer)
    assert set(data["agents"]) == {"research", "developer", "analyst", "reviewer", "critic", "synthesizer"}


def test_agents(client):
    r = client.get("/agents")
    assert r.status_code == 200
    assert len(r.json()["agents"]) == 6


def test_task_analyst_real_numbers(client):
    r = client.post("/task", json={"task": "analise os números: 5, 15"})
    assert r.status_code == 200
    data = r.json()
    assert data["agent"] == "analyst"
    assert "média: 10.00" in data["output"]
    assert "Contexto recebido" not in data["output"]  # regressão Fase 2


def test_task_empty_returns_422(client):
    r = client.post("/task", json={"task": ""})
    assert r.status_code == 422


def test_task_unknown_agent_returns_400(client):
    r = client.post("/task", json={"task": "oi", "agent": "zzz"})
    assert r.status_code == 400


def test_memory_post_then_get(client):
    r = client.post("/memory", json={"kind": "note", "content": "teste api fase 2"})
    assert r.status_code == 200
    r = client.get("/memory")
    assert r.status_code == 200
    assert any(m["content"] == "teste api fase 2" for m in r.json()["memories"])


def test_evolution_approve_missing_returns_404(client):
    r = client.post("/evolution/proposals/99999/approve")
    assert r.status_code == 404


def test_root_serves_ui(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "PROJECT GENESIS" in r.text


# --- Fase 3: colaboração ---

def _do_collaborate(client):
    r = client.post("/collaborate", json={"task": "analise os números: 10, 20, 30"})
    assert r.status_code == 200
    data = r.json()
    assert data["mode"] == "development"
    assert "média: 20.00" in data["final_output"]
    assert data["critic_verdict"] in {"pass", "needs_revision"}
    assert data["rounds_used"] <= 3
    return data["task_id"]


def test_collaborate_end_to_end(client):
    assert _do_collaborate(client)


def test_collaboration_detail_and_messages(client):
    task_id = _do_collaborate(client)
    r = client.get(f"/collaboration/{task_id}")
    assert r.status_code == 200
    assert len(r.json()["messages"]) >= 2
    assert r.json()["decisions"]
    r = client.get(f"/messages?task_id={task_id}")
    assert r.status_code == 200
    r = client.get(f"/decisions?task_id={task_id}")
    assert r.status_code == 200
    assert r.json()["decisions"]


def test_collaboration_not_found(client):
    assert client.get("/collaboration/inexistente").status_code == 404


def test_agents_include_critic_and_synthesizer_with_status(client):
    r = client.get("/agents")
    names = {a["name"] for a in r.json()["agents"]}
    assert {"critic", "synthesizer"} <= names
    for a in r.json()["agents"]:
        assert a["status"] in {"operational", "development"}
        assert a["provider"] in {"ollama", "fallback"}


def test_health_reports_mode(client):
    assert client.get("/health").json()["mode"] == "development"


def test_errors_endpoint(client):
    assert client.get("/errors").status_code == 200
