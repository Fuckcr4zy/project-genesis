"""Agentes do Genesis — Fase 3: inteligência coletiva.

Fase 1: research, developer, analyst, reviewer.
Fase 3: critic (procura falhas e contradições) e synthesizer (consolida).
Aliases em inglês/português: researcher == research.
"""
from .base import AgentResult, BaseAgent
from .research import ResearchAgent
from .developer import DeveloperAgent
from .analyst import AnalystAgent
from .reviewer import ReviewerAgent
from .critic import CriticAgent
from .synthesizer import SynthesizerAgent

# Alias pedido na Fase 3
ResearcherAgent = ResearchAgent

__all__ = [
    "AgentResult",
    "BaseAgent",
    "ResearchAgent",
    "ResearcherAgent",
    "DeveloperAgent",
    "AnalystAgent",
    "ReviewerAgent",
    "CriticAgent",
    "SynthesizerAgent",
]
