"""Testes da Fase 3 — inteligência coletiva. Todos executados de verdade."""
import os
import tempfile

import pytest

from genesis.agents.critic import CriticAgent
from genesis.agents.synthesizer import SynthesizerAgent
from genesis.core import GenesisCore
from genesis.llm import FallbackProvider, system_mode
from genesis.memory import Memory
from genesis.messaging import MAX_MESSAGES_PER_TASK, MAX_ROUNDS, LimitExceeded, MessageBus


@pytest.fixture()
def core():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield GenesisCore(db_path=path)
    os.unlink(path)


@pytest.fixture()
def memory():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = Memory(path)
    yield m
    os.unlink(path)


# --- Comunicação entre agentes ---

def test_bus_records_message_with_all_fields(memory):
    bus = MessageBus(memory, "task-1")
    msg = bus.send("core", "research", "pesquise X")
    assert msg.task_id == "task-1"
    assert msg.from_agent == "core" and msg.to_agent == "research"
    assert msg.state == "delivered" and msg.round_no == 1
    history = bus.history()
    assert len(history) == 1 and history[0]["content"] == "pesquise X"


def test_bus_rejects_duplicate_message(memory):
    bus = MessageBus(memory, "task-dup")
    bus.send("core", "research", "mesma mensagem")
    with pytest.raises(LimitExceeded):
        bus.send("core", "research", "mesma mensagem")


def test_bus_round_limit(memory):
    bus = MessageBus(memory, "task-round")
    with pytest.raises(LimitExceeded):
        bus.send("core", "research", "tarde demais", round_no=MAX_ROUNDS + 1)


def test_bus_message_limit(memory):
    bus = MessageBus(memory, "task-many")
    for i in range(MAX_MESSAGES_PER_TASK):
        bus.send("core", "research", f"mensagem {i}")
    with pytest.raises(LimitExceeded):
        bus.send("core", "research", "uma a mais")


# --- Distribuição de tarefas ---

def test_plan_includes_developer_for_code_task(core):
    agents = [s.agent for s in core.orchestrator.plan("crie um código python para somar dois números")]
    assert "research" in agents and "developer" in agents


def test_plan_includes_analyst_for_numbers_task(core):
    agents = [s.agent for s in core.orchestrator.plan("analise os números: 10, 20, 30")]
    assert "research" in agents and "analyst" in agents


def test_plan_respects_max_subtasks(core):
    plan = core.orchestrator.plan("crie um código python e analise os números: 1, 2, 3 e pesquise sobre o tema com muitos detalhes " + "x" * 100)
    assert len(plan) <= 4


def test_core_has_all_seven_agents(core):
    names = {a["name"] for a in core.agent_status()}
    assert {"research", "developer", "analyst", "reviewer", "critic", "synthesizer"} <= names
    for a in core.agent_status():
        assert a["role"] and a["model"]  # identidade + modelo próprio


# --- Compartilhamento de memória ---

def test_working_memory_is_cleared_after_collaboration(core):
    result = core.run_collaborative("analise os números: 10, 20, 30")
    assert core.memory.get_working(result.task_id) == []
    # ...mas o conhecimento persistente fica
    assert core.memory.get_collaboration(result.task_id) is not None


def test_decisions_are_recorded(core):
    result = core.run_collaborative("analise os números: 10, 20, 30")
    decisions = core.memory.list_decisions(result.task_id)
    assert decisions and any("analyst" in d["decision"] for d in decisions)


def test_shared_memory_between_agents(memory):
    memory.save("research", "energia solar no Brasil cresce", source="research-agent")
    assert len(memory.search("energia solar")) == 1


# --- Critic e Synthesizer ---

def test_critic_finds_divergent_totals(memory):
    critic = CriticAgent(memory, FallbackProvider())
    res = critic.run("teste", context={"contributions": {
        "research": "total: 100.00",
        "analyst": "total: 60.00",
    }})
    assert res.extra["verdict"] == "needs_revision"
    assert any("divergentes" in f["issue"] for f in res.extra["findings"])


def test_critic_passes_consistent_contributions(memory):
    critic = CriticAgent(memory, FallbackProvider())
    res = critic.run("teste", context={"contributions": {
        "research": "resumo consistente sobre o tema, sem números conflitantes.",
        "analyst": "Análise numérica (n=3):\n- total: 60.00\n- média: 20.00",
    }})
    assert res.extra["verdict"] == "pass"


def test_synthesizer_includes_every_agent(memory):
    synth = SynthesizerAgent(memory, FallbackProvider())
    res = synth.run("teste", context={
        "contributions": {"research": "achado A", "analyst": "achado B"},
        "findings": [], "quality": 0.9, "mode": "development",
    })
    assert "research" in res.output and "analyst" in res.output
    assert "achado A" in res.output and "achado B" in res.output


# --- Colaboração completa ---

def test_collaboration_end_to_end(core):
    result = core.run_collaborative("analise os números: 10, 20, 30")
    assert result.task_id
    assert result.mode == "development"  # sem Ollama neste ambiente
    assert "média: 20.00" in result.final_output
    assert result.quality > 0
    assert result.rounds_used <= MAX_ROUNDS
    assert len(result.messages) >= 2
    assert result.critic_verdict in {"pass", "needs_revision"}


def test_collaboration_empty_task_raises(core):
    with pytest.raises(ValueError):
        core.run_collaborative("   ")


# --- Tratamento de falhas ---

def test_collaboration_survives_agent_failure(core, monkeypatch):
    def boom(task, context=None):
        raise RuntimeError("agente quebrou de propósito")
    monkeypatch.setattr(core.agents["developer"], "run", boom)
    result = core.run_collaborative("crie um código python para somar e analise os números: 1, 2")
    assert result.final_output  # a colaboração completa mesmo assim
    assert any("developer" in e for e in result.errors)
    assert core.memory.list_errors()  # erro registrado na memória coletiva


# --- Limites de execução ---

def test_collaboration_respects_round_limit(core):
    result = core.run_collaborative("analise os números: 10, 20, 30")
    assert result.rounds_used <= MAX_ROUNDS


# --- Modo de desenvolvimento honesto ---

def test_system_mode_is_development_without_ollama():
    assert system_mode() == "development"


def test_collaboration_says_development_mode(core):
    result = core.run_collaborative("pesquise sobre energia solar")
    assert result.mode == "development"
    assert "development" in result.final_output or "modo offline" in result.final_output.lower() or "sem modelo" in result.final_output.lower()
