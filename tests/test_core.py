"""Testes reais da Fase 1 — executados com pytest."""
import os
import tempfile

import pytest

from genesis.agents.analyst import extract_numbers
from genesis.agents.reviewer import check_text
from genesis.core import GenesisCore
from genesis.memory import Memory


@pytest.fixture()
def core():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield GenesisCore(db_path=path)
    os.unlink(path)


def test_route_research(core):
    assert core.route("pesquise sobre energia solar") == "research"


def test_route_analyst(core):
    assert core.route("analise os números 10, 20 e 30") == "analyst"


def test_route_developer(core):
    assert core.route("crie um código python para somar") == "developer"


def test_route_default_is_research(core):
    assert core.route("olá, tudo bem?") == "research"


def test_empty_task_raises(core):
    with pytest.raises(ValueError):
        core.run_task("   ")


def test_unknown_agent_raises(core):
    with pytest.raises(ValueError):
        core.run_task("teste", agent_name="inexistente")


def test_run_task_returns_quality_and_saves_memory(core):
    result = core.run_task("analise os números: 10, 20, 30")
    assert result.agent == "analyst"
    assert result.quality >= 0
    assert "média: 20.00" in result.output
    assert len(core.memory.list()) >= 1


def test_analyst_numbers():
    assert extract_numbers("10, 20 e 30") == [10.0, 20.0, 30.0]


def test_reviewer_detects_empty():
    score, issues = check_text("")
    assert score == 0.0
    assert issues


def test_reviewer_detects_bad_python():
    score, issues = check_text("```python\ndef f(:\n```")
    assert score < 1.0
    assert any("sintaxe" in i for i in issues)


def test_memory_save_and_search():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    mem = Memory(path)
    mem.save("note", "energia solar no Brasil", source="teste")
    assert len(mem.search("solar")) == 1
    assert len(mem.search("inexistente")) == 0
    os.unlink(path)


def test_evolution_never_auto_applies(core):
    """Proposta criada por falha fica 'pending' — nunca 'applied' sozinha."""
    pid = core.evolution.record_failure("falha de teste", before="0.1")
    proposals = core.memory.list_proposals()
    assert any(p["id"] == pid and p["status"] == "pending" for p in proposals)
    assert not any(p["status"] == "applied" for p in proposals)


# --- Regressões da Fase 2 ---

def test_fallback_research_does_not_echo_prompt(core):
    """Fase 2: sem Ollama, Research não pode devolver o prompt interno."""
    result = core.run_task("pesquise sobre energia solar no Brasil", agent_name="research")
    assert "Contexto recebido" not in result.output
    assert "modo offline" in result.output


def test_fallback_analyst_only_real_stats(core):
    result = core.run_task("analise os números: 10, 20, 30", agent_name="analyst")
    assert "Contexto recebido" not in result.output
    assert "média: 20.00" in result.output


def test_analyst_ignores_count_and_year():
    """Fase 2: 'analise 2 produtos ... em 2026' não pode virar [2, 10, 20, 2026]."""
    assert extract_numbers("analise 2 produtos com valores 10 e 20 em 2026") == [10.0, 20.0]
    assert extract_numbers("analise os números: 10, 20, 30") == [10.0, 20.0, 30.0]


def test_memory_persists_across_instances():
    """Fase 2: salvar, fechar e reabrir o mesmo arquivo SQLite."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    Memory(path).save("note", "persistencia fase 2", source="teste")
    assert len(Memory(path).search("persistencia fase 2")) == 1
    os.unlink(path)


def test_evolution_approve_reject():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    mem = Memory(path)
    pid = mem.create_proposal("t", "d")
    assert mem.set_proposal_status(pid, "approved") is True
    assert mem.list_proposals()[0]["status"] == "approved"
    assert mem.set_proposal_status(pid, "rejected") is True
    assert mem.list_proposals()[0]["status"] == "rejected"
    assert mem.set_proposal_status(99999, "approved") is False
    os.unlink(path)


def test_python_m_genesis_works():
    """Fase 2: `python -m genesis` não pode falhar com 'No module named __main__'."""
    import subprocess
    import sys

    env = dict(os.environ, GENESIS_DB_PATH=tempfile.mktemp(suffix=".db"))
    r = subprocess.run(
        [sys.executable, "-m", "genesis", "analise os números: 1, 2"],
        capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)),
        env=env, timeout=30,
    )
    assert r.returncode == 0, r.stderr
    assert "média: 1.50" in r.stdout
