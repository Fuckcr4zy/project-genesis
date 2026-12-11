"""Configuração do Genesis — tudo por variáveis de ambiente, sem segredos no código.

Fase 3: cada agente pode usar um modelo Ollama diferente.
Ex.: OLLAMA_MODEL_RESEARCHER=llama3.2:3b, OLLAMA_MODEL_DEVELOPER=qwen2.5-coder:3b
Sem a variável, o agente usa OLLAMA_MODEL. Sem Ollama, o agente usa fallback.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass  # dotenv é opcional; env vars continuam funcionando

# Limites da colaboração (Fase 3) — também ajustáveis por env
MAX_SUBTASKS = int(os.getenv("GENESIS_MAX_SUBTASKS", "4"))
MAX_ROUNDS = int(os.getenv("GENESIS_MAX_ROUNDS", "3"))


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("GENESIS_DB_PATH", "data/genesis.db")
    llm_provider: str = os.getenv("GENESIS_LLM_PROVIDER", "auto")  # auto | ollama | fallback
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    host: str = os.getenv("GENESIS_HOST", "127.0.0.1")
    port: int = int(os.getenv("GENESIS_PORT", "8000"))
    max_subtasks: int = MAX_SUBTASKS
    max_rounds: int = MAX_ROUNDS

    def __post_init__(self):
        # Garante que o diretório do banco exista
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def model_for(self, agent_name: str) -> str:
        """Modelo Ollama do agente — variável própria ou o padrão."""
        return os.getenv(f"OLLAMA_MODEL_{agent_name.upper()}", self.ollama_model)


settings = Settings()
