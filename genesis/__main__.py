"""Permite `python -m genesis` — abre a CLI.

CORREÇÃO FASE 2: antes, `python -m genesis` falhava com
'No module named genesis.__main__'.
"""
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
