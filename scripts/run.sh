#!/bin/bash
# PROJECT GENESIS — subir a API
# CORREÇÃO FASE 2: a versão anterior usava `python -m pip install` no
# Python do sistema, que falha com PEP 668 (externally-managed-environment)
# no Debian/Ubuntu. Agora cria/usa .venv sempre.
set -e
cd "$(dirname "$0")/.."
if [ ! -d .venv ]; then
  echo "Criando venv (.venv)..."
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
cp -n .env.example .env 2>/dev/null || true
echo "Subindo a API — http://127.0.0.1:8000  |  docs: http://127.0.0.1:8000/docs"
.venv/bin/python main.py
