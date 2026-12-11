"""Provedores de LLM — nenhum pago é obrigatório.

Ordem: Ollama local (grátis) -> Fallback offline (estruturado, honesto).
O fallback NÃO finge ser um LLM e NÃO devolve o prompt interno:
ele apenas sinaliza o modo offline. Cada agente decide o que entregar
nesse modo, usando dados reais (memória, estatísticas) — ver agents/*.
"""
from __future__ import annotations

from dataclasses import dataclass

import httpx

from .config import settings


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str


class BaseProvider:
    name = "base"

    @property
    def is_fallback(self) -> bool:
        return self.name == "fallback"

    def generate(self, prompt: str, system: str = "") -> LLMResponse:
        raise NotImplementedError


_AVAILABILITY_CACHE: dict[str, tuple[float, bool]] = {}
_AVAILABILITY_TTL = 10.0  # segundos — evita 6 checagens HTTP por Core criado


class OllamaProvider(BaseProvider):
    """Modelo local via Ollama — https://ollama.com — gratuito."""

    name = "ollama"

    def __init__(self, base_url: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model

    def is_available(self) -> bool:
        import time

        now = time.time()
        cached = _AVAILABILITY_CACHE.get(self.base_url)
        if cached and now - cached[0] < _AVAILABILITY_TTL:
            return cached[1]
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=3.0)
            ok = r.status_code == 200
        except Exception:
            ok = False
        _AVAILABILITY_CACHE[self.base_url] = (now, ok)
        return ok

    def generate(self, prompt: str, system: str = "") -> LLMResponse:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system or "Você é um agente do PROJECT GENESIS. Responda em português, de forma direta e estruturada.",
            "stream": False,
        }
        r = httpx.post(f"{self.base_url}/api/generate", json=payload, timeout=120.0)
        r.raise_for_status()
        data = r.json()
        return LLMResponse(text=data.get("response", "").strip(), provider="ollama", model=self.model)


class FallbackProvider(BaseProvider):
    """Modo offline — sem LLM. Não gera texto, apenas sinaliza.

    CORREÇÃO FASE 2: a versão anterior devolvia o prompt interno
    (`Contexto recebido: ...`) como se fosse a resposta, e o Reviewer
    dava qualidade 1.00 para esse eco. Agora o fallback não ecoa nada:
    os agentes tratam esse caso explicitamente.
    """

    name = "fallback"

    def generate(self, prompt: str, system: str = "") -> LLMResponse:
        text = (
            "[modo offline — sem LLM disponível]\n"
            "Nenhum texto foi gerado por modelo. Para respostas geradas, rode o Ollama:\n"
            "  ollama pull llama3.2:3b && ollama serve"
        )
        return LLMResponse(text=text, provider="fallback", model="fallback-offline")


def get_provider(preferred: str | None = None) -> BaseProvider:
    """auto: tenta Ollama, cai para fallback. Nunca quebra por falta de LLM."""
    choice = (preferred or settings.llm_provider).lower()
    if choice == "fallback":
        return FallbackProvider()
    if choice == "ollama":
        return OllamaProvider()
    # auto
    ollama = OllamaProvider()
    if ollama.is_available():
        return ollama
    return FallbackProvider()


def get_provider_for(agent_name: str) -> BaseProvider:
    """Fase 3: provedor do agente, com o modelo próprio dele (OLLAMA_MODEL_<AGENTE>).

    Se o Ollama estiver fora, devolve FallbackProvider — o agente trabalha
    em modo de desenvolvimento e avisa isso, sem fingir que tem IA operacional.
    """
    if settings.llm_provider.lower() == "fallback":
        return FallbackProvider()
    ollama = OllamaProvider(model=settings.model_for(agent_name))
    if ollama.is_available():
        return ollama
    return FallbackProvider()


def system_mode() -> str:
    """'operational' só quando há Ollama alcançável; senão 'development'."""
    if settings.llm_provider.lower() == "fallback":
        return "development"
    return "operational" if OllamaProvider().is_available() else "development"
