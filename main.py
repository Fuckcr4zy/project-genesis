"""Entry point: python main.py → sobe a API FastAPI."""
import uvicorn

from genesis.api import app
from genesis.config import settings

if __name__ == "__main__":
    print("PROJECT GENESIS — Fase 1: Fundação")
    print(f"API: http://{settings.host}:{settings.port}  |  Docs: http://{settings.host}:{settings.port}/docs")
    uvicorn.run(app, host=settings.host, port=settings.port)
