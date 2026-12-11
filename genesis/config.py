"""Configuração do Genesis — tudo por variáveis de ambiente, sem segredos no código."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass  # dotenv é opcional; env vars continuam funcionando


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("GENESIS_DB_PATH", "data/genesis.db")
    llm_provider: str = os.getenv("GENESIS_LLM_PROVIDER", "auto")  # auto | ollama | fallback
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    host: str = os.getenv("GENESIS_HOST", "127.0.0.1")
    port: int = int(os.getenv("GENESIS_PORT", "8000"))

    def __post_init__(self):
        # Garante que o diretório do banco exista
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
