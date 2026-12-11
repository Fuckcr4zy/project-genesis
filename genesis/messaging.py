"""Protocolo interno de mensagens entre agentes — Fase 3.

Cada mensagem registra: identificador da tarefa, agente de origem,
agente de destino, conteúdo, data/horário e estado.

Anti-loop / limites (reais, testados):
- MAX_MESSAGES_PER_TASK = 50 — acima disso, send() levanta LimitExceeded.
- MAX_ROUNDS = 3 — o orquestrador nunca faz mais que 3 rodadas de revisão.
- Mensagem idêntica (origem, destino, conteúdo) repetida na mesma tarefa
  é recusada como duplicata — impede ping-pong entre dois agentes.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

MAX_MESSAGES_PER_TASK = 50
MAX_ROUNDS = 3


class LimitExceeded(Exception):
    """Limite de execução atingido — a colaboração para de forma controlada."""


@dataclass
class Message:
    task_id: str
    from_agent: str
    to_agent: str
    content: str
    state: str = "pending"  # pending | delivered | processed | failed
    round_no: int = 1
    created_at: float = field(default_factory=time.time)
    id: int | None = None

    def fingerprint(self) -> str:
        raw = f"{self.task_id}|{self.from_agent}|{self.to_agent}|{self.content}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


class MessageBus:
    """Barramento de mensagens de uma tarefa. Persiste no SQLite via Memory."""

    def __init__(self, memory, task_id: str):
        self.memory = memory
        self.task_id = task_id
        self._seen: set[str] = set()

    def count(self) -> int:
        return len(self.memory.list_messages(self.task_id))

    def send(self, from_agent: str, to_agent: str, content: str, round_no: int = 1) -> Message:
        if round_no > MAX_ROUNDS:
            raise LimitExceeded(f"rodada {round_no} excede o máximo de {MAX_ROUNDS}")
        if self.count() >= MAX_MESSAGES_PER_TASK:
            raise LimitExceeded(f"tarefa {self.task_id} excedeu {MAX_MESSAGES_PER_TASK} mensagens")
        msg = Message(
            task_id=self.task_id, from_agent=from_agent, to_agent=to_agent,
            content=content, state="delivered", round_no=round_no,
        )
        fp = msg.fingerprint()
        if fp in self._seen:
            raise LimitExceeded(f"mensagem duplicada recusada (anti-loop): {from_agent} -> {to_agent}")
        self._seen.add(fp)
        msg.id = self.memory.save_message(msg)
        return msg

    def mark(self, message: Message, state: str) -> None:
        assert state in {"pending", "delivered", "processed", "failed"}
        message.state = state
        self.memory.set_message_state(message.id, state)

    def history(self) -> list[dict]:
        return self.memory.list_messages(self.task_id)
