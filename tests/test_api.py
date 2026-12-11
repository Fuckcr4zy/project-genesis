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
    assert set(data["agents"]) == {"research", "developer", "analyst", "reviewer"}


def test_agents(client):
    r = client.get("/agents")
    assert r.status_code == 200
    assert len(r.json()["agents"]) == 4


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
