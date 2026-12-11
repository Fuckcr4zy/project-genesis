"""GENESIS CORE — cérebro central.

Fase 1/2: interpreta a solicitação, distribui para o agente certo, avalia
com o Reviewer e registra tudo na memória.
Fase 3: além do modo single-agent (run_task, preservado), coordena a
colaboração multiagente via Orchestrator (run_collaborative).
Cada agente usa seu próprio provedor/modelo Ollama (get_provider_for);
sem Ollama, o agente usa fallback e o sistema informa modo 'development'.
"""
from __future__ import annotations

from dataclasses import dataclass

from .agents import (
    AnalystAgent,
    CriticAgent,
    DeveloperAgent,
    ResearchAgent,
    ReviewerAgent,
    SynthesizerAgent,
)
from .agents.base import AgentResult, BaseAgent
from .evolution import Evolution
from .llm import get_provider, get_provider_for, system_mode
from .memory import Memory
from .orchestrator import CollaborationResult, Orchestrator


@dataclass
class TaskResult:
    task: str
    agent: str
    output: str
    confidence: float
    quality: float
    issues: list
    provider: str


class GenesisCore:
    def __init__(self, memory: Memory | None = None, db_path: str | None = None):
        self.memory = memory or Memory(db_path)
        self.llm = get_provider()
        self.evolution = Evolution(self.memory)
        # Fase 3: um provedor por agente (modelo próprio via OLLAMA_MODEL_<AGENTE>)
        self.reviewer = ReviewerAgent(self.memory, get_provider_for("reviewer"))
        self.agents: dict[str, BaseAgent] = {
            "research": ResearchAgent(self.memory, get_provider_for("research")),
            "developer": DeveloperAgent(self.memory, get_provider_for("developer")),
            "analyst": AnalystAgent(self.memory, get_provider_for("analyst")),
            "reviewer": self.reviewer,
            "critic": CriticAgent(self.memory, get_provider_for("critic")),
            "synthesizer": SynthesizerAgent(self.memory, get_provider_for("synthesizer")),
        }
        self.orchestrator = Orchestrator(self)

    @property
    def mode(self) -> str:
        return system_mode()

    def route(self, task: str) -> str:
        """Classificação por palavras-chave — Fase 1. Fase 2: classificador por LLM."""
        lowered = task.lower()
        scores: dict[str, int] = {}
        for name, agent in self.agents.items():
            if name in ("critic", "synthesizer"):
                continue  # Critic/Synthesizer só entram na colaboração, não no roteamento simples
            scores[name] = sum(1 for kw in agent.keywords if kw in lowered)
        best = max(scores, key=lambda k: scores[k])
        return best if scores[best] > 0 else "research"

    def run_task(self, task: str, agent_name: str = "auto") -> TaskResult:
        if not task or not task.strip():
            raise ValueError("task vazia")
        name = self.route(task) if agent_name in ("auto", "", None) else agent_name
        if name not in self.agents:
            raise ValueError(f"agente desconhecido: {name}. Disponíveis: {sorted(self.agents)}")

        result: AgentResult = self.agents[name].run(task)
        quality, issues = self.reviewer.evaluate(result.output)

        self.memory.save_task(task, name, result.output, quality)
        if quality < 0.5:
            self.evolution.record_failure(
                f"Qualidade baixa ({quality:.2f}) no agente {name}: {issues}",
                before=str(quality),
            )
        else:
            self.memory.log_experience("success", f"agente={name} quality={quality:.2f} task={task[:120]}")

        return TaskResult(
            task=task, agent=name, output=result.output,
            confidence=result.confidence, quality=quality,
            issues=issues, provider=result.provider,
        )

    def run_collaborative(self, task: str) -> CollaborationResult:
        """Fase 3: colaboração multiagente completa (ver orchestrator.py)."""
        return self.orchestrator.run(task)

    def list_agents(self) -> list[dict]:
        return [
            {"name": a.name, "description": a.description}
            for a in self.agents.values()
        ]

    def agent_status(self) -> list[dict]:
        """Fase 3: estado de cada agente para o painel."""
        return [
            {
                "name": a.name,
                "role": a.identity.role,
                "description": a.description,
                "model": a.identity.model,
                "provider": a.llm.name,
                "status": "operational" if a.llm.name == "ollama" else "development",
            }
            for a in self.agents.values()
        ]
