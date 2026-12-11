"""Research Agent — pesquisa e coleta informações.

Fase 1: consulta memória compartilhada + LLM local (Ollama) quando disponível.
Não inventa fontes: se não há dado, diz o que falta e o próximo passo.

CORREÇÃO FASE 2 (modo offline): antes, sem Ollama, o agente devolvia o
prompt interno como resposta. Agora, sem LLM, ele devolve APENAS o que
existe de real — a memória encontrada — e diz claramente o que falta.
"""
from __future__ import annotations

from .base import AgentResult, BaseAgent


class ResearchAgent(BaseAgent):
    name = "research"
    description = "Pesquisa e coleta informações sobre um tema."
    role = "pesquisador — coleta informações com rigor e cita limites"
    system_prompt = "Você é o Research Agent do PROJECT GENESIS. Pesquise com rigor e cite limites do que sabe."
    keywords = ("pesquis", "research", "sobre", "o que é", "como funciona", "investigue", "busque", "encontre")

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        recalled = self._recall(task)
        memory_block = ""
        if recalled:
            lines = [f"- {m['content']} (fonte: {m['source'] or 'memória'})" for m in recalled]
            memory_block = "Memória relevante encontrada:\n" + "\n".join(lines)
        else:
            memory_block = "Nenhuma memória relevante encontrada no SQLite."

        if self.llm.is_fallback:
            output = (
                "[modo offline — sem LLM disponível]\n"
                f"Tarefa: {task}\n\n{memory_block}\n\n"
                "Sem modelo local, não há resumo gerado — e o Genesis não inventa um.\n"
                "Próximo passo: rode o Ollama (ollama pull llama3.2:3b && ollama serve) "
                "ou salve uma fonte em /memory para esta pesquisa."
            )
            self.memory.save(kind="research", content=f"{task} → {output[:1000]}", source="research-agent-offline")
            return AgentResult(
                agent=self.name, task=task, output=output,
                confidence=0.5 if recalled else 0.3, provider=self.llm.name,
                extra={"memory_hits": len(recalled), "offline": True},
            )

        prompt = (
            f"Tarefa de pesquisa: {task}\n\n"
            f"{memory_block}\n\n"
            "Entregue: 1) resumo direto, 2) pontos principais em lista, "
            "3) o que ainda precisa ser verificado. Se não souber algo, diga que não sabe."
        )
        text = self._ask_llm(prompt, system="Você é o Research Agent do PROJECT GENESIS. Pesquise com rigor e cite limites do que sabe.")

        self.memory.save(kind="research", content=f"{task} → {text[:1000]}", source="research-agent")
        return AgentResult(
            agent=self.name, task=task, output=text,
            confidence=0.8 if recalled else 0.6, provider=self.llm.name,
            extra={"memory_hits": len(recalled)},
        )
