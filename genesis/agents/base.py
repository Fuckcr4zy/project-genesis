"""Contrato de todos os agentes do Genesis — Fase 3.

Cada agente tem identidade própria: nome, função, instruções (system prompt),
modelo Ollama próprio (ou fallback) e registro de atividades na memória
compartilhada — com acesso controlado: o agente só lê/escreve através dos
métodos aqui definidos, nunca acessa o SQLite diretamente.
"""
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


@dataclass(frozen=True)
class AgentIdentity:
    name: str
    role: str
    description: str
    system_prompt: str
    model: str = ""  # vazio = modelo padrão (OLLAMA_MODEL)


class BaseAgent:
    name: str = "base"
    description: str = ""
    keywords: tuple[str, ...] = ()
    role: str = ""
    system_prompt: str = "Você é um agente do PROJECT GENESIS. Responda em português, de forma direta e estruturada."

    def __init__(self, memory: Memory, llm: BaseProvider):
        self.memory = memory
        self.llm = llm

    @property
    def identity(self) -> AgentIdentity:
        from ..config import settings

        return AgentIdentity(
            name=self.name,
            role=self.role or self.name,
            description=self.description,
            system_prompt=self.system_prompt,
            model=settings.model_for(self.name),
        )

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        raise NotImplementedError

    def _recall(self, query: str, limit: int = 5) -> list[dict]:
        """Todo agente consulta a memória compartilhada antes de responder.

        Correção Fase 3: registros de atividade (kind='activity', ex.:
        '[research] iniciar subtarefa...') não são conhecimento — sem o
        filtro, o agente citava o próprio log como 'memória relevante'.
        """
        try:
            results = self.memory.search(query, limit=limit * 2)
            return [r for r in results if r.get("kind") != "activity"][:limit]
        except Exception:
            return []

    def _ask_llm(self, prompt: str, system: str = "") -> str:
        return self.llm.generate(prompt, system=system or self.system_prompt).text

    def log_activity(self, task_id: str, action: str, detail: str = "") -> None:
        """Registro de atividades do agente — vai para a memória persistente."""
        self.memory.save(
            kind="activity",
            content=f"[{self.name}] {action}: {detail}"[:1000],
            source=f"agent:{self.name}",
        )
        if task_id:
            self.memory.save_working(task_id, f"activity:{self.name}", f"{action}: {detail}"[:500])
