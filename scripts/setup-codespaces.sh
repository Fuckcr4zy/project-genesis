#!/bin/bash
# PROJECT GENESIS — setup real para GitHub Codespaces (e qualquer Linux)
# CORREÇÃO FASE 2: a versão anterior era só comentários, sem nenhum comando.
# Uso no Codespaces: este script roda sozinho via .devcontainer/devcontainer.json
# Uso manual: bash scripts/setup-codespaces.sh
set -e
cd "$(dirname "$0")/.."
echo "== Genesis: setup =="
python3 -m venv .venv 2>/dev/null || true
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
cp -n .env.example .env 2>/dev/null || true
echo "== Genesis: testes =="
.venv/bin/python -m pytest -q
echo "== Genesis: pronto. Suba a API com: bash scripts/run.sh =="
echo "== (Opcional) Ollama local: curl -fsSL https://ollama.com/install.sh | sh && ollama pull llama3.2:3b && ollama serve & =="
