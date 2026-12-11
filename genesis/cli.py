"""CLI do Genesis: python -m genesis.cli "sua tarefa" [--agent analyst] [--collaborate]"""
from __future__ import annotations

import argparse
import sys

from .core import GenesisCore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="genesis", description="PROJECT GENESIS — CLI")
    parser.add_argument("task", help="Solicitação em linguagem natural")
    parser.add_argument("--agent", default="auto",
                        choices=["auto", "research", "developer", "analyst", "reviewer", "critic", "synthesizer"])
    parser.add_argument("--collaborate", action="store_true",
                        help="Fase 3: colaboração multiagente completa (Core → agentes → Critic → Reviewer → Synthesizer)")
    parser.add_argument("--db", default=None, help="Caminho do SQLite (padrão: data/genesis.db)")
    args = parser.parse_args(argv)

    core = GenesisCore(db_path=args.db)
    print(f"Genesis Core · modo: {core.mode} · LLM: {core.llm.name}")

    if args.collaborate:
        r = core.run_collaborative(args.task)
        print(f"\n[collaboração {r.task_id} | modo: {r.mode} | qualidade: {r.quality:.2f} | "
              f"rodadas: {r.rounds_used} | critic: {r.critic_verdict}]")
        print(f"Subtarefas: {[(s.agent, s.status) for s in r.subtasks]}")
        if r.errors:
            print(f"Erros registrados: {r.errors}")
        print("\n" + r.final_output)
        return 0

    print(f"Genesis Core · agente: {args.agent}")
    result = core.run_task(args.task, args.agent)
    print(f"\n[agente: {result.agent} | qualidade: {result.quality:.2f} | provedor: {result.provider}]")
    print(result.output)
    if result.issues:
        print(f"\n⚠ Problemas detectados pelo Reviewer: {result.issues}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
