"""Analyst Agent — analisa dados e soluções.

Fase 1: análise numérica REAL (sem LLM) quando a tarefa traz números:
média, mínimo, máximo, total e outliers. O LLM só complementa a interpretação.

CORREÇÃO FASE 2:
- extract_numbers: antes extraía TODOS os números do texto, incluindo
  contagens e anos ("analise 2 produtos ... em 2026" virava [2, 10, 20, 2026]).
  Agora: se há ':', usa só o trecho depois dele; senão, descarta anos
  1900-2099. Documentado e coberto por teste.
- modo offline: devolve só as estatísticas reais, sem ecoar o prompt interno.
"""
from __future__ import annotations

import re
import statistics

from .base import AgentResult, BaseAgent


def extract_numbers(text: str) -> list[float]:
    """Extrai os números que são DADOS, não contagens/anos do enunciado.

    Ordem de preferência do trecho de dados:
    1) depois de ':' — ex.: 'analise os números: 10, 20'
    2) depois de 'valores' / 'números' / 'dados' — ex.: '2 produtos com valores 10 e 20'
    3) texto inteiro, descartando anos 1900-2099
    """
    if ":" in text:
        segment = text.split(":", 1)[1]
        filter_years = False
    else:
        m = re.search(r"(?:valores|números|numeros|dados)\s*:?\s*(.+)$", text, re.IGNORECASE)
        segment = m.group(1) if m else text
        filter_years = True
    nums = re.findall(r"-?\d+(?:[.,]\d+)?", segment)
    out = []
    for n in nums:
        try:
            value = float(n.replace(",", "."))
        except ValueError:
            continue
        if filter_years and 1900 <= value <= 2099 and value == int(value):
            continue
        out.append(value)
    return out


class AnalystAgent(BaseAgent):
    name = "analyst"
    description = "Analisa dados e soluções, com estatísticas reais quando há números."
    role = "analista — preciso com números, não inventa dados"
    system_prompt = "Você é o Analyst Agent do PROJECT GENESIS. Seja preciso com números; não invente dados."
    keywords = ("analise", "analyse", "analyze", "dados", "números", "estatística", "compare", "avalie", "média")

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        numbers = extract_numbers(task)
        stats_block = ""
        if numbers:
            mean = statistics.mean(numbers)
            stats_block = (
                f"Análise numérica (n={len(numbers)}):\n"
                f"- total: {sum(numbers):.2f}\n"
                f"- média: {mean:.2f}\n"
                f"- mínimo: {min(numbers)}\n"
                f"- máximo: {max(numbers)}\n"
                f"- mediana: {statistics.median(numbers)}\n"
            )
            if len(numbers) > 1:
                stats_block += f"- desvio padrão: {statistics.pstdev(numbers):.2f}\n"
            outliers = [n for n in numbers if abs(n - mean) > 2 * (statistics.pstdev(numbers) or 1)]
            if outliers:
                stats_block += f"- possíveis outliers: {outliers}\n"

        if self.llm.is_fallback:
            output = stats_block.strip() if stats_block else (
                "[modo offline — sem LLM disponível]\n"
                f"Tarefa: {task}\nNenhum número encontrado para analisar. "
                "Envie os dados após ':' — ex.: 'analise os números: 10, 20, 30'."
            )
            if stats_block:
                output += "\n\n[modo offline] Interpretação por modelo indisponível — rode o Ollama para interpretar estes números."
            self.memory.save(kind="analysis", content=f"{task} → {output[:1000]}", source="analyst-agent")
            return AgentResult(
                agent=self.name, task=task, output=output,
                confidence=0.9 if numbers else 0.3, provider=self.llm.name,
                extra={"numbers_found": len(numbers), "offline": True},
            )

        prompt = f"Tarefa de análise: {task}\n\n{stats_block}\nInterprete os dados acima em 3-5 frases e sugira um próximo passo."
        llm_text = self._ask_llm(prompt, system="Você é o Analyst Agent do PROJECT GENESIS. Seja preciso com números; não invente dados.")
        output = (stats_block + "\n" + llm_text).strip() if stats_block else llm_text

        self.memory.save(kind="analysis", content=f"{task} → {output[:1000]}", source="analyst-agent")
        return AgentResult(
            agent=self.name, task=task, output=output,
            confidence=0.9 if numbers else 0.6, provider=self.llm.name,
            extra={"numbers_found": len(numbers)},
        )
