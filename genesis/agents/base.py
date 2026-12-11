"""Contrato de todos os agentes do Genesis."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..llm import BaseProvider
from ..memory import Memory


@dataclass
class AgentResult:
    agent: str
    task: str
    output: str
    confidence: float = 0.5  # 0..1
    provider: str = "fallback"
    extra: dict = field(default_factory=dict)


class BaseAgent:
    name: str = "base"
    description: str = ""
    keywords: tuple[str, ...] = ()

    def __init__(self, memory: Memory, llm: BaseProvider):
        self.memory = memory
        self.llm = llm

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        raise NotImplementedError

    def _recall(self, query: str, limit: int = 5) -> list[dict]:
        """Todo agente consulta a memória compartilhada antes de responder."""
        try:
            return self.memory.search(query, limit=limit)
        except Exception:
            return []

    def _ask_llm(self, prompt: str, system: str = "") -> str:
        return self.llm.generate(prompt, system=system).text
