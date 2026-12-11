"""Developer Agent — auxilia na programação: explica, revisa e sugere código.

CORREÇÃO FASE 2 (modo offline): sem LLM, não gera código fingido.
Devolve um plano de implementação estruturado + memória relevante.
"""
from __future__ import annotations

from .base import AgentResult, BaseAgent


class DeveloperAgent(BaseAgent):
    name = "developer"
    description = "Auxilia na programação: explica código, sugere implementação e aponta riscos."
    role = "programador — código limpo, comentado e testável"
    system_prompt = "Você é o Developer Agent do PROJECT GENESIS. Código limpo, comentado e testável."
    keywords = ("código", "code", "program", "função", "python", "bug", "implement", "crie um", "escreva", "script")

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        recalled = self._recall(task)

        if self.llm.is_fallback:
            memory_block = (
                "\n".join(f"- {m['content']}" for m in recalled)
                if recalled else "Nenhuma memória de código relevante encontrada."
            )
            output = (
                "[modo offline — sem LLM disponível]\n"
                f"Tarefa: {task}\n\n"
                "Plano de implementação (sem código gerado — rode o Ollama para gerar):\n"
                "1) Definir entradas e saídas da função/módulo\n"
                "2) Escrever o teste primeiro (pytest) com 2-3 casos\n"
                "3) Implementar o caminho feliz, depois os erros\n"
                "4) Rodar pytest -q e revisar com o Reviewer Agent\n\n"
                f"Memória relevante:\n{memory_block}"
            )
            self.memory.save(kind="code", content=f"{task} → {output[:1000]}", source="developer-agent-offline")
            return AgentResult(
                agent=self.name, task=task, output=output,
                confidence=0.4, provider=self.llm.name,
                extra={"memory_hits": len(recalled), "offline": True},
            )

        prompt = (
            f"Tarefa de desenvolvimento: {task}\n\n"
            "Entregue: 1) explicação curta do problema, 2) código ou pseudocódigo quando aplicável, "
            "3) testes sugeridos, 4) riscos. Código em bloco ```python quando for Python."
        )
        text = self._ask_llm(prompt, system="Você é o Developer Agent do PROJECT GENESIS. Código limpo, comentado e testável.")
        self.memory.save(kind="code", content=f"{task} → {text[:1000]}", source="developer-agent")
        return AgentResult(
            agent=self.name, task=task, output=text,
            confidence=0.7, provider=self.llm.name,
            extra={"memory_hits": len(recalled)},
        )
