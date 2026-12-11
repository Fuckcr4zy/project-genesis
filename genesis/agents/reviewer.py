"""Reviewer Agent — verifica erros e inconsistências.

Fase 1: checagens determinísticas (sem LLM) + revisão por LLM:
- texto vazio / muito curto
- TODO / FIXME / placeholders
- código Python com erro de sintaxe (ast.parse)
Retorna score 0..1 e lista de problemas — usado pelo Core para avaliar qualidade.
"""
from __future__ import annotations

import ast
import re

from .base import AgentResult, BaseAgent


def check_text(text: str) -> tuple[float, list[str]]:
    issues: list[str] = []
    score = 1.0
    if not text or not text.strip():
        return 0.0, ["texto vazio"]
    if len(text.strip()) < 20:
        issues.append("resposta muito curta (< 20 caracteres)")
        score -= 0.3
    for marker in ("TODO", "FIXME", "XXX", "lorem ipsum", "[...]", "???"):
        if marker.lower() in text.lower():
            issues.append(f"placeholder encontrado: {marker}")
            score -= 0.2
    # Blocos de código Python com sintaxe inválida
    for block in re.findall(r"```python\n(.*?)```", text, re.DOTALL):
        try:
            ast.parse(block)
        except SyntaxError as e:
            issues.append(f"erro de sintaxe Python: {e}")
            score -= 0.4
    return max(0.0, score), issues


class ReviewerAgent(BaseAgent):
    name = "reviewer"
    description = "Verifica erros e inconsistências em textos e código."
    role = "avaliador — rigoroso e específico sobre qualidade"
    system_prompt = "Você é o Reviewer Agent do PROJECT GENESIS. Seja rigoroso e específico."
    keywords = ("revise", "review", "verifique", "corrija", "erro", "inconsistência", "qualidade")

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        # O Reviewer revisa o conteúdo passado em `task` (ou em context['content'])
        content = (context or {}).get("content") or task
        score, issues = check_text(content)
        prompt = (
            f"Revise este conteúdo e liste problemas reais (fatos, lógica, clareza):\n\n{content[:2000]}\n\n"
            f"Checagem automática: score={score:.2f}, problemas={issues or 'nenhum'}."
        )
        llm_text = self._ask_llm(prompt, system="Você é o Reviewer Agent do PROJECT GENESIS. Seja rigoroso e específico.")
        output = f"Score automático: {score:.2f}\nProblemas: {issues if issues else 'nenhum encontrado'}\n\nRevisão:\n{llm_text}"
        return AgentResult(
            agent=self.name, task=task, output=output,
            confidence=score, provider=self.llm.name,
            extra={"score": score, "issues": issues},
        )

    def evaluate(self, text: str) -> tuple[float, list[str]]:
        """Avaliação rápida usada pelo Core — sem chamar LLM."""
        return check_text(text)
