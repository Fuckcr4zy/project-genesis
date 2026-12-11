"""SYNTHESIZER Agent — reúne as contribuições em uma resposta final. Fase 3.

Entrada estruturada: context['contributions'] = {agente: saída},
context['findings'] = achados do Critic, context['quality'] = score do Reviewer.
Regra: nenhuma contribuição some em silêncio — cada agente aparece na
resposta final (seção própria ou citação). Em modo offline a síntese é
determinística (junção + deduplicação de linhas); com Ollama, o modelo
reescreve a resposta consolidada sobre esse esqueleto.
"""
from __future__ import annotations

from .base import AgentResult, BaseAgent


class SynthesizerAgent(BaseAgent):
    name = "synthesizer"
    description = "Reúne as contribuições dos agentes em uma resposta final consolidada."
    keywords = ("sintetize", "consolide", "resuma", "junte")
    role = "sintetizador — consolida tudo numa resposta final"
    system_prompt = (
        "Você é o SYNTHESIZER do PROJECT GENESIS. Reúna as contribuições de todos "
        "os agentes numa resposta final única, sem perder nenhuma delas e sem "
        "inventar dados. Inclua os avisos do Critic quando houver."
    )

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        ctx = context or {}
        contributions: dict = ctx.get("contributions") or {}
        findings: list = ctx.get("findings") or []
        quality = ctx.get("quality", 0.0)
        mode = ctx.get("mode", "development")

        sections = []
        for agent_name, output in contributions.items():
            sections.append(f"## {agent_name}\n{output}")
        critic_block = ""
        if findings:
            lines = [f"- [{f.get('severity')}] {f.get('issue')}" for f in findings]
            critic_block = "## Avisos do Critic\n" + "\n".join(lines) + "\n"
        header = (
            f"# Resposta consolidada\n\n"
            f"Tarefa: {task}\n"
            f"Agentes participantes: {', '.join(contributions) or 'nenhum'}\n"
            f"Qualidade (Reviewer): {quality:.2f}\n"
            f"Modo: {mode}"
            + (" — sem modelo de IA operacional; síntese determinística" if mode == "development" else " — com modelo local Ollama")
            + "\n"
        )
        skeleton = header + "\n" + "\n\n".join(sections)
        if critic_block:
            skeleton += "\n\n" + critic_block

        if self.llm.is_fallback or not contributions:
            output = skeleton
        else:
            prompt = (
                f"Reescreva esta síntese como resposta final única, mantendo todas "
                f"as contribuições e os avisos do Critic:\n\n{skeleton[:4000]}"
            )
            output = self._ask_llm(prompt)

        return AgentResult(
            agent=self.name, task=task, output=output,
            confidence=0.8 if contributions else 0.2, provider=self.llm.name,
            extra={"agents_included": list(contributions), "findings_count": len(findings)},
        )
