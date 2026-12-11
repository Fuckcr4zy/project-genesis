"""MEMORY — memória persistente em SQLite.

Tabelas:
- memories:   fatos / aprendizados (kind, content, source, score)
- tasks:       tarefas executadas e seu resultado
- experiences: registro de erro/acerto para a Evolution
- proposals:   propostas de melhoria (nunca aplicadas sem aprovação)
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
CREATE INDEX IF NOT EXISTS idx_memories_kind ON memories(kind);
CREATE INDEX IF NOT EXISTS idx_memories_content ON memories(content);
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
