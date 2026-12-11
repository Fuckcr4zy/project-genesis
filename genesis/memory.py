"""MEMORY — memória persistente em SQLite.

Fase 1 — tabelas:
- memories:   fatos / aprendizados (kind, content, source, score)
- tasks:       tarefas executadas e seu resultado
- experiences: registro de erro/acerto para a Evolution
- proposals:   propostas de melhoria (nunca aplicadas sem aprovação)

Fase 3 — memória coletiva:
- messages:        protocolo entre agentes (task_id, origem, destino, conteúdo, estado)
- decisions:       histórico de decisões do Core (task_id, decisão, motivo, quem decidiu)
- working_memory:  memória de TRABALHO — por tarefa, efêmera, apagada ao fim da colaboração
- collaborations:  resultado consolidado de cada colaboração (task_id, saída final, qualidade, modo)
Separação: `memories`/`tasks`/`decisions`/`messages` são conhecimento persistente;
`working_memory` é rascunho da tarefa em curso e some quando ela termina.
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import settings


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or settings.db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT DEFAULT '',
    score REAL DEFAULT 0.0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task TEXT NOT NULL,
    agent TEXT NOT NULL,
    result TEXT NOT NULL,
    quality REAL DEFAULT 0.0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS experiences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    before_value TEXT DEFAULT '',
    after_value TEXT DEFAULT '',
    test_command TEXT DEFAULT 'pytest -q',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent TEXT NOT NULL,
    content TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending',
    round_no INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    rationale TEXT DEFAULT '',
    decided_by TEXT DEFAULT 'core',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS working_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS collaborations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL UNIQUE,
    task TEXT NOT NULL,
    final_output TEXT NOT NULL,
    quality REAL DEFAULT 0.0,
    mode TEXT NOT NULL DEFAULT 'development',
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_kind ON memories(kind);
CREATE INDEX IF NOT EXISTS idx_memories_content ON memories(content);
CREATE INDEX IF NOT EXISTS idx_messages_task ON messages(task_id);
CREATE INDEX IF NOT EXISTS idx_decisions_task ON decisions(task_id);
CREATE INDEX IF NOT EXISTS idx_working_task ON working_memory(task_id);
"""


class Memory:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or settings.db_path
        with _connect(self.db_path) as conn:
            conn.executescript(SCHEMA)
            conn.commit()

    # --- memories ---
    def save(self, kind: str, content: str, source: str = "", score: float = 0.0) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO memories (kind, content, source, score, created_at) VALUES (?, ?, ?, ?, ?)",
                (kind, content, source, score, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def search(self, query: str, kind: str | None = None, limit: int = 10) -> list[dict]:
        """Busca simples por substring (Fase 1). Fase 2: embeddings / FTS5."""
        with _connect(self.db_path) as conn:
            if kind:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE kind=? AND content LIKE ? ORDER BY created_at DESC LIMIT ?",
                    (kind, f"%{query}%", limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE content LIKE ? ORDER BY created_at DESC LIMIT ?",
                    (f"%{query}%", limit),
                ).fetchall()
            return [dict(r) for r in rows]

    def list(self, kind: str | None = None, limit: int = 20) -> list[dict]:
        with _connect(self.db_path) as conn:
            if kind:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE kind=? ORDER BY created_at DESC LIMIT ?",
                    (kind, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM memories ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]

    # --- tasks ---
    def save_task(self, task: str, agent: str, result: str, quality: float = 0.0) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO tasks (task, agent, result, quality, created_at) VALUES (?, ?, ?, ?, ?)",
                (task, agent, result, quality, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    # --- experiences / proposals (usados pela Evolution) ---
    def log_experience(self, kind: str, detail: str) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO experiences (kind, detail, created_at) VALUES (?, ?, ?)",
                (kind, detail, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def create_proposal(self, title: str, description: str, before: str = "", after: str = "") -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO proposals (title, description, before_value, after_value, created_at) VALUES (?, ?, ?, ?, ?)",
                (title, description, before, after, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def list_proposals(self, status: str | None = None) -> list[dict]:
        with _connect(self.db_path) as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM proposals WHERE status=? ORDER BY created_at DESC", (status,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM proposals ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def set_proposal_status(self, proposal_id: int, status: str) -> bool:
        assert status in {"pending", "approved", "rejected", "applied"}
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "UPDATE proposals SET status=? WHERE id=?", (status, proposal_id)
            )
            conn.commit()
            return cur.rowcount > 0

    # --- Fase 3: mensagens entre agentes ---
    def save_message(self, msg) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO messages (task_id, from_agent, to_agent, content, state, round_no, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (msg.task_id, msg.from_agent, msg.to_agent, msg.content, msg.state, msg.round_no, msg.created_at),
            )
            conn.commit()
            return cur.lastrowid

    def set_message_state(self, message_id: int, state: str) -> bool:
        with _connect(self.db_path) as conn:
            cur = conn.execute("UPDATE messages SET state=? WHERE id=?", (state, message_id))
            conn.commit()
            return cur.rowcount > 0

    def list_messages(self, task_id: str | None = None, limit: int = 100) -> list[dict]:
        with _connect(self.db_path) as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT * FROM messages WHERE task_id=? ORDER BY created_at ASC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM messages ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]

    # --- Fase 3: decisões ---
    def save_decision(self, task_id: str, decision: str, rationale: str = "", decided_by: str = "core") -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO decisions (task_id, decision, rationale, decided_by, created_at) VALUES (?, ?, ?, ?, ?)",
                (task_id, decision, rationale, decided_by, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def list_decisions(self, task_id: str | None = None, limit: int = 50) -> list[dict]:
        with _connect(self.db_path) as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT * FROM decisions WHERE task_id=? ORDER BY created_at ASC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM decisions ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]

    # --- Fase 3: memória de trabalho (efêmera, por tarefa) ---
    def save_working(self, task_id: str, key: str, value: str) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT INTO working_memory (task_id, key, value, created_at) VALUES (?, ?, ?, ?)",
                (task_id, key, value, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def get_working(self, task_id: str) -> list[dict]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM working_memory WHERE task_id=? ORDER BY created_at ASC",
                (task_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def clear_working(self, task_id: str) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute("DELETE FROM working_memory WHERE task_id=?", (task_id,))
            conn.commit()
            return cur.rowcount

    # --- Fase 3: erros (usa experiences kind=failure) ---
    def list_errors(self, limit: int = 50) -> list[dict]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM experiences WHERE kind='failure' ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Fase 3: colaborações consolidadas ---
    def save_collaboration(self, task_id: str, task: str, final_output: str, quality: float, mode: str) -> int:
        with _connect(self.db_path) as conn:
            cur = conn.execute(
                "INSERT OR REPLACE INTO collaborations (task_id, task, final_output, quality, mode, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, task, final_output, quality, mode, time.time()),
            )
            conn.commit()
            return cur.lastrowid

    def get_collaboration(self, task_id: str) -> dict | None:
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM collaborations WHERE task_id=?", (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_collaborations(self, limit: int = 20) -> list[dict]:
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM collaborations ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]
