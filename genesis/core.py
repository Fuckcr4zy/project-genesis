"""GENESIS CORE — cérebro central.

Interpreta a solicitação, distribui para o agente certo, coordena,
avalia o resultado com o Reviewer e registra tudo na memória.
"""
from __future__ import annotations

from dataclasses import dataclass

from .agents import AnalystAgent, DeveloperAgent, ResearchAgent, ReviewerAgent
from .agents.base import AgentResult, BaseAgent
from .evolution import Evolution
from .llm import get_provider
from .memory import Memory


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
        self.reviewer = ReviewerAgent(self.memory, self.llm)
        self.agents: dict[str, BaseAgent] = {
            "research": ResearchAgent(self.memory, self.llm),
            "developer": DeveloperAgent(self.memory, self.llm),
            "analyst": AnalystAgent(self.memory, self.llm),
            "reviewer": self.reviewer,
        }

    def route(self, task: str) -> str:
        """Classificação por palavras-chave — Fase 1. Fase 2: classificador por LLM."""
        lowered = task.lower()
        scores: dict[str, int] = {}
        for name, agent in self.agents.items():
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

    def list_agents(self) -> list[dict]:
        return [
            {"name": a.name, "description": a.description}
            for a in self.agents.values()
        ]
