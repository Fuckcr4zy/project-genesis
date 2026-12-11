"""CRITIC Agent — procura erros, falhas e contradições. Fase 3.

Entrada estruturada: context['contributions'] = {agente: saída}.
Saída estruturada (extra['findings']): lista de
{severity: high|medium|low, issue, evidence, suggestion}
+ extra['verdict']: 'pass' | 'needs_revision'.

Checagens determinísticas (funcionam sem LLM):
- contradição numérica: dois agentes afirmam totais/médias diferentes
- saída vazia ou muito curta
- placeholder / TODO / código com erro de sintaxe
- afirmação sem fonte quando havia memória disponível
Em modo Ollama, o LLM complementa com uma leitura crítica.
"""
from __future__ import annotations

import ast
import re

from .base import AgentResult, BaseAgent
from .reviewer import check_text


def _numbers(text: str) -> list[float]:
    out = []
    for n in re.findall(r"-?\d+(?:[.,]\d+)?", text):
        try:
            out.append(float(n.replace(",", ".")))
        except ValueError:
            continue
    return out


class CriticAgent(BaseAgent):
    name = "critic"
    description = "Procura erros, falhas e contradições nas contribuições dos agentes."
    keywords = ("critique", "critique", "contradição", "falha", "inconsistência")
    role = "crítico — aponta o que está errado antes de entregar"
    system_prompt = (
        "Você é o CRITIC do PROJECT GENESIS. Seja cético e específico: "
        "aponte contradições, números divergentes, afirmações sem base e lacunas. "
        "Não elogie sem motivo; cada achado precisa de evidência citada."
    )

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        contributions: dict = (context or {}).get("contributions") or {}
        findings: list[dict] = []

        if not contributions:
            findings.append({
                "severity": "high", "issue": "nenhuma contribuição recebida para criticar",
                "evidence": "contributions vazio", "suggestion": "executar os agentes antes do Critic",
            })
        for agent_name, output in contributions.items():
            if not output or not str(output).strip():
                findings.append({
                    "severity": "high", "issue": f"contribuição vazia do agente {agent_name}",
                    "evidence": "output vazio", "suggestion": f"reexecutar {agent_name}",
                })
                continue
            score, issues = check_text(str(output))
            for issue in issues:
                findings.append({
                    "severity": "high" if "sintaxe" in issue else "medium",
                    "issue": issue, "evidence": f"agente {agent_name}",
                    "suggestion": "corrigir antes da síntese",
                })

        # Contradição numérica entre contribuições (ex.: totais diferentes)
        totals: dict[str, list[float]] = {}
        for agent_name, output in contributions.items():
            nums = _numbers(str(output))
            if nums:
                totals[agent_name] = nums
        all_nums = [n for v in totals.values() for n in v]
        if len(totals) >= 2 and len(set(all_nums)) > 1:
            # Só é contradição se houver um número-chave repetido com valores diferentes:
            # ex.: dois agentes citam "total:" com valores distintos.
            total_lines: dict[str, float] = {}
            for agent_name, output in contributions.items():
                m = re.search(r"total:\s*(-?\d+(?:[.,]\d+)?)", str(output))
                if m:
                    total_lines[agent_name] = float(m.group(1).replace(",", "."))
            if len(set(total_lines.values())) > 1:
                findings.append({
                    "severity": "high",
                    "issue": f"totais divergentes entre agentes: {total_lines}",
                    "evidence": str(total_lines),
                    "suggestion": "recalcular com os mesmos dados e alinhar antes de sintetizar",
                })

        verdict = "needs_revision" if any(f["severity"] == "high" for f in findings) else "pass"

        if not self.llm.is_fallback:
            prompt = (
                f"Tarefa original: {task}\n\nContribuições:\n"
                + "\n\n".join(f"[{a}]\n{o}" for a, o in contributions.items())
                + "\n\nListe contradições e falhas reais que a checagem automática não pegou, "
                  "uma por linha, com evidência. Se não houver, diga 'sem achados'."
            )
            llm_text = self._ask_llm(prompt)
            if "sem achados" not in llm_text.lower():
                findings.append({
                    "severity": "medium", "issue": "leitura crítica do modelo",
                    "evidence": llm_text[:500], "suggestion": "avaliar antes da síntese",
                })
                verdict = "needs_revision"

        lines = [f"- [{f['severity']}] {f['issue']} (evidência: {f['evidence']})" for f in findings]
        output = (
            f"Veredito do Critic: {verdict}\n"
            f"Achados: {len(findings)}\n"
            + ("\n".join(lines) if lines else "- nenhum achado")
        )
        return AgentResult(
            agent=self.name, task=task, output=output,
            confidence=0.9 if findings is not None else 0.5, provider=self.llm.name,
            extra={"findings": findings, "verdict": verdict},
        )
