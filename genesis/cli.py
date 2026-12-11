"""CLI do Genesis: python -m genesis.cli "sua tarefa" [--agent analyst]"""
from __future__ import annotations

import argparse
import sys

from .core import GenesisCore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="genesis", description="PROJECT GENESIS — CLI")
    parser.add_argument("task", help="Solicitação em linguagem natural")
    parser.add_argument("--agent", default="auto",
                        choices=["auto", "research", "developer", "analyst", "reviewer"])
    parser.add_argument("--db", default=None, help="Caminho do SQLite (padrão: data/genesis.db)")
    args = parser.parse_args(argv)

    core = GenesisCore(db_path=args.db)
    print(f"Genesis Core · agente: {args.agent} · LLM: {core.llm.name}")
    result = core.run_task(args.task, args.agent)
    print(f"\n[agente: {result.agent} | qualidade: {result.quality:.2f} | provedor: {result.provider}]")
    print(result.output)
    if result.issues:
        print(f"\n⚠ Problemas detectados pelo Reviewer: {result.issues}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
