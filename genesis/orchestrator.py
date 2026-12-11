"""Orquestrador da colaboração — Fase 3.

Fluxo (o da especificação):
1. usuário envia solicitação
2. GENESIS CORE interpreta
3. divide em subtarefas (plano por regras — Fase 3; classificador por LLM é Fase 4)
4. seleciona os agentes adequados (decisão registrada)
5. agentes trabalham (via MessageBus, com memória de trabalho)
6. CRITIC procura falhas e inconsistências
7. REVIEWER avalia os resultados
8. SYNTHESIZER reúne as respostas
9. CORE entrega o resultado final

Limites reais: max_subtasks (padrão 4), max_rounds (padrão 3, do messaging),
max_messages (50/tarefa). Falha de um agente não derruba a colaboração:
o erro é registrado e os demais agentes continuam.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from .agents.base import AgentResult
from .config import settings
from .llm import system_mode
from .memory import Memory
from .messaging import LimitExceeded, MessageBus


@dataclass
class SubTask:
    description: str
    agent: str
    status: str = "pending"  # pending | done | failed
    result: str = ""


@dataclass
class CollaborationResult:
    task_id: str
    task: str
    mode: str  # operational | development
    subtasks: list[SubTask] = field(default_factory=list)
    contributions: dict = field(default_factory=dict)
    critic_findings: list = field(default_factory=list)
    critic_verdict: str = ""
    quality: float = 0.0
    rounds_used: int = 1
    final_output: str = ""
    messages: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "task": self.task,
            "mode": self.mode,
            "subtasks": [s.__dict__ for s in self.subtasks],
            "contributions": self.contributions,
            "critic_findings": self.critic_findings,
            "critic_verdict": self.critic_verdict,
            "quality": self.quality,
            "rounds_used": self.rounds_used,
            "final_output": self.final_output,
            "messages": self.messages,
            "decisions": self.decisions,
            "errors": self.errors,
        }


class Orchestrator:
    def __init__(self, core):
        self.core = core
        self.memory: Memory = core.memory
        self.agents = core.agents

    def plan(self, task: str) -> list[SubTask]:
        """Decomposição por regras, com decisão registrada para cada escolha."""
        lowered = task.lower()
        subtasks = [SubTask(description=f"Pesquisar e reunir contexto sobre: {task}", agent="research")]
        if any(k in lowered for k in ("código", "code", "program", "função", "python", "bug", "implement", "script")):
            subtasks.append(SubTask(description=f"Propor implementação para: {task}", agent="developer"))
        if any(k in lowered for k in ("analise", "analyse", "analyze", "dados", "números", "estatística", "compare", "avalie", "média")):
            subtasks.append(SubTask(description=f"Analisar os dados de: {task}", agent="analyst"))
        elif len(task) > 80:
            # Tarefa longa sem números nem código: análise/raciocínio como apoio
            subtasks.append(SubTask(description=f"Raciocinar sobre os pontos principais de: {task}", agent="analyst"))
        return subtasks[: settings.max_subtasks]

    def run(self, task: str) -> CollaborationResult:
        if not task or not task.strip():
            raise ValueError("task vazia")
        task_id = uuid.uuid4().hex[:12]
        mode = system_mode()
        bus = MessageBus(self.memory, task_id)
        result = CollaborationResult(task_id=task_id, task=task, mode=mode)
        self.memory.save_working(task_id, "task", task)

        subtasks = self.plan(task)
        result.subtasks = subtasks
        for st in subtasks:
            self.memory.save_decision(
                task_id, f"selecionar agente {st.agent} para subtarefa",
                rationale=f"subtarefa: {st.description[:120]}", decided_by="core",
            )
        result.decisions = self.memory.list_decisions(task_id)

        # 5. Agentes trabalham
        for st in subtasks:
            try:
                msg = bus.send("core", st.agent, st.description, round_no=1)
                agent = self.agents[st.agent]
                agent.log_activity(task_id, "iniciar subtarefa", st.description[:120])
                res: AgentResult = agent.run(st.description, context={"task_id": task_id})
                bus.mark(msg, "processed")
                bus.send(st.agent, "core", res.output[:2000], round_no=1)
                st.status, st.result = "done", res.output
                result.contributions[st.agent] = res.output
                self.memory.save_working(task_id, f"contribution:{st.agent}", res.output[:1000])
            except LimitExceeded as e:
                st.status, st.result = "failed", str(e)
                result.errors.append(f"{st.agent}: limite atingido — {e}")
                self.memory.log_experience("failure", f"colaboração {task_id}: {st.agent}: {e}")
            except Exception as e:  # falha de um agente não derruba a colaboração
                st.status, st.result = "failed", str(e)
                result.errors.append(f"{st.agent}: {e}")
                self.memory.log_experience("failure", f"colaboração {task_id}: {st.agent} falhou — {e}")

        # 6. Critic (+ no máximo 1 rodada de revisão, dentro do limite de 3)
        rounds_used = 1
        critic = self.agents["critic"]
        critic_res = critic.run(task, context={"contributions": result.contributions, "task_id": task_id})
        result.critic_findings = critic_res.extra.get("findings", [])
        result.critic_verdict = critic_res.extra.get("verdict", "pass")
        if result.critic_verdict == "needs_revision" and rounds_used < settings.max_rounds:
            rounds_used += 1
            # Revisão: reexecuta só os agentes citados nos achados graves, com o feedback
            flagged = {f["evidence"].replace("agente ", "") for f in result.critic_findings if f.get("severity") == "high"}
            for agent_name in sorted(flagged):
                if agent_name in self.agents and agent_name in result.contributions:
                    try:
                        feedback = "; ".join(
                            f["issue"] for f in result.critic_findings
                            if f.get("severity") == "high"
                        )
                        res = self.agents[agent_name].run(
                            f"{task} — revise considerando: {feedback}",
                            context={"task_id": task_id},
                        )
                        result.contributions[agent_name] = res.output
                        bus.send(agent_name, "core", f"revisão (rodada {rounds_used}): {res.output[:1000]}", round_no=rounds_used)
                    except Exception as e:
                        result.errors.append(f"revisão {agent_name}: {e}")
            critic_res = critic.run(task, context={"contributions": result.contributions, "task_id": task_id})
            result.critic_findings = critic_res.extra.get("findings", [])
            result.critic_verdict = critic_res.extra.get("verdict", "pass")
        result.rounds_used = rounds_used

        # 7. Reviewer avalia
        qualities = []
        for agent_name, output in result.contributions.items():
            q, _issues = self.core.reviewer.evaluate(output)
            qualities.append(q)
        result.quality = sum(qualities) / len(qualities) if qualities else 0.0

        # 8. Synthesizer reúne
        synth = self.agents["synthesizer"]
        synth_res = synth.run(task, context={
            "contributions": result.contributions,
            "findings": result.critic_findings,
            "quality": result.quality,
            "mode": mode,
            "task_id": task_id,
        })
        result.final_output = synth_res.output

        # 9. Persistir + limpar memória de trabalho (a persistente fica)
        self.memory.save_collaboration(task_id, task, result.final_output, result.quality, mode)
        self.memory.save_task(task, "collaboration", result.final_output, result.quality)
        self.memory.clear_working(task_id)
        result.messages = bus.history()
        result.decisions = self.memory.list_decisions(task_id)
        return result
