# AUDITORIA — PROJECT GENESIS, FASE 2

Data: 2026-12-11 · Auditor: Lume (engenheira responsável) · Base: Fase 1 (11/12/2026)

## 1. Verificações executadas (com resultado real)

| # | Verificação | Método | Resultado |
|---|---|---|---|
| 1 | Compilação de todo o Python | `python -m compileall genesis main.py tests` | ✅ OK |
| 2 | Dependências | `.venv/bin/pip check` + `pip list` | ✅ OK — fastapi 0.115.6, uvicorn 0.34.0, pydantic 2.10.4, httpx 0.28.1, python-dotenv 1.0.1, pytest 8.3.4; sem conflito |
| 3 | Testes Fase 1 (baseline) | `pytest -q` antes das correções | ✅ 12 passed |
| 4 | API ao vivo | Servidor real na porta 8002/8003 + `urllib` | ✅ `/health`, `/agents`, `/task`, `/memory`, `/evolution/history`, `/` (UI) — todos 200 |
| 5 | Erros da API | `POST /task` vazia e agente inválido | ✅ 422 (tarefa vazia) e 400 (agente `zzz`) |
| 6 | Memória SQLite persiste | Salvar → fechar → reabrir outro processo | ✅ `data/genesis.db` (32 KB) já tinha 1 registro da Fase 1; novo registro reencontrado após reabrir |
| 7 | 1º agente executa | CLI `research` + `analyst` + API | ✅ Roteamento correto; Analyst calcula estatísticas reais |
| 8 | `python -m genesis` | Execução direta | ❌ **FALHAVA** — `No module named genesis.__main__` → corrigido |
| 9 | `scripts/run.sh` fora de venv | `python3 -m pip install` no sistema | ❌ **FALHAVA** — PEP 668 `externally-managed-environment` → corrigido |
| 10 | `scripts/setup-codespaces.sh` | Leitura do arquivo | ❌ **Era só comentários**, nenhum comando → corrigido |
| 11 | `.devcontainer/devcontainer.json` | `json.tool` | ✅ JSON válido; `postCreateCommand` apontava para o script vazio → corrigido para rodar o setup real |
| 12 | Git | `git status` | ❌ **Não era repositório** → `git init` + 1º commit feitos nesta fase (sem remote) |

## 2. Erros encontrados e corrigidos

### E1 — CRÍTICO (honestidade): o fallback “fingia” gerar texto
**Onde:** `genesis/llm.py` (`FallbackProvider`) + `agents/research.py`, `developer.py`, `analyst.py`
**Sintoma:** sem Ollama, a resposta era o prompt interno ecoado (`Contexto recebido: Tarefa de pesquisa: ... Entregue: 1) resumo...`), e o Reviewer dava **qualidade 1.00** para esse eco.
**Correção:**
- `FallbackProvider.generate()` não devolve mais o prompt — só sinaliza modo offline.
- `ResearchAgent` offline: devolve só a memória encontrada (ou “nenhuma memória”) + próximo passo, sem inventar resumo.
- `DeveloperAgent` offline: devolve plano de implementação em 4 passos + memória, sem código fingido.
- `AnalystAgent` offline: devolve só as estatísticas reais + aviso.
- Testes de regressão: `test_fallback_research_does_not_echo_prompt`, `test_fallback_analyst_only_real_stats` (assert `"Contexto recebido" not in output`).

### E2 — Analyst poluía os dados com contagens e anos
**Onde:** `genesis/agents/analyst.py` — `extract_numbers()`
**Sintoma:** `analise 2 produtos com valores 10 e 20 em 2026` → `[2.0, 10.0, 20.0, 2026.0]` (média errada).
**Correção:** prioridade de trecho — depois de `:`; senão depois de `valores/números/dados`; senão texto inteiro sem anos 1900–2099.
**Teste:** `test_analyst_ignores_count_and_year`.

### E3 — `python -m genesis` falhava
**Correção:** criado `genesis/__main__.py` (abre a CLI). Teste `test_python_m_genesis_works` (subprocess real).

### E4 — `scripts/run.sh` quebrava fora de venv (PEP 668)
**Correção:** script agora cria/usa `.venv` sempre.

### E5 — `scripts/setup-codespaces.sh` era só comentários
**Correção:** script real — venv, `pip install`, `cp .env`, `pytest -q`, com mensagens de próximo passo.

### E6 — Sem testes de API
**Correção:** criado `tests/test_api.py` (8 testes, `TestClient` com Core isolado em SQLite temporário): health, agents, task com números reais, 422, 400, memory POST→GET, approve 404, UI `/`.

### E7 — Sem testes de persistência / evolução
**Correção:** `test_memory_persists_across_instances`, `test_evolution_approve_reject`.

### E8 — `.devcontainer` apontava para setup vazio
**Correção:** `postCreateCommand: bash scripts/setup-codespaces.sh`.

## 3. O que NÃO foi removido nem substituído

- Nenhuma funcionalidade da Fase 1 foi removida. Os 12 testes originais continuam passando.
- O modo fallback continua existindo — só deixou de fingir que gera texto.
- `Evolution.approve()` continua **não aplicando** mudanças em produção (por design, até a Fase 2 do sandbox).

## 4. Resultado dos testes após as correções

```
26 passed, 1 warning in 3.08s
```

O único warning é de depreciação do `starlette/testclient.py` (`anyio.abc.BlockingPortal`) — vem da lib, não do nosso código.

Verificação ao vivo pós-correção (porta 8003): `/health` ok, `POST /task` research offline devolve memória + aviso (sem eco), `/memory` lista os registros persistidos.

## 5. Problemas ainda existentes (não escondidos)

1. **Qualidade ≠ completude.** O Reviewer mede integridade do texto (vazio, placeholder, sintaxe) — uma resposta offline honesta, mas incompleta, ainda recebe `quality: 1.00`; a incompletude aparece só em `confidence` (0.3–0.5). Na Fase 3, a qualidade deve ponderar completude.
2. **Memória offline autorreferente.** Uma pesquisa offline salva seu próprio aviso no SQLite; a próxima pesquisa sobre o tema o reencontra como “memória”. Não é erro fatal, mas polui a base. Fase 3: marcar memórias offline e não usá-las como fonte de pesquisa.
3. **Sem autenticação na API.** Por design local (`127.0.0.1`), mas se expor a porta no Codespaces a URL é pública para quem tiver o link. Fase 3: token simples via env var.
4. **Memória do Codespace não vai para o GitHub.** `data/*.db` está no `.gitignore` (correto — não versionar banco). Não há exportação de memória ainda.
5. **Ollama não testado aqui.** Não havia Ollama neste ambiente; o caminho Ollama (`OllamaProvider`) foi revisado por leitura, não executado. Testar no Codespaces com `ollama pull llama3.2:3b` antes de declarar o caminho LLM como validado.
6. **Sem CI.** Não há GitHub Actions rodando `pytest` a cada push. Recomendado na próxima etapa.
7. **Roteamento por palavra-chave.** Empates vão para o primeiro agente da lista (`research`). Funciona, mas é frágil — classificador por LLM/embedding é Fase 3.

## 6. Arquivos corrigidos / criados nesta fase

Corrigidos: `genesis/llm.py`, `genesis/agents/research.py`, `genesis/agents/developer.py`, `genesis/agents/analyst.py`, `genesis/api.py` (+`reset_core()` para testes), `scripts/run.sh`, `scripts/setup-codespaces.sh`, `.devcontainer/devcontainer.json`, `tests/test_core.py` (+6 testes).
Criados: `genesis/__main__.py`, `tests/test_api.py`, `docs/CELULAR.md`, `AUDITORIA_FASE2.md`.
Git: repositório inicializado + 1º commit local (sem remote — ver §7).

## 7. Comandos

```bash
# Instalação (computador ou Codespace)
bash scripts/setup-codespaces.sh
# ou manual:
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env

# Execução
bash scripts/run.sh            # API em http://127.0.0.1:8000 (+ /docs)
.venv/bin/python -m genesis "analise os números: 10, 20, 30"
.venv/bin/python -m genesis.cli "pesquise sobre energia solar no Brasil"

# Testes
.venv/bin/python -m pytest -q  # esperado: 26 passed

# GitHub (uma vez)
git remote add origin https://github.com/SEU-USUARIO/project-genesis.git
git push -u origin main
# Depois: GitHub → Code → Codespaces → Create codespace on main
```

## 8. Próxima etapa recomendada

**Não avançar para a Fase 3 (LangGraph/multi-agente) antes de:**
1. Subir o repo para o GitHub e abrir 1 Codespace para validar o caminho Ollama (item 5 acima).
2. Adicionar GitHub Actions com `pytest -q` a cada push.
3. Depois disso, Fase 3: orquestração LangGraph + sandbox de testes da Evolution + token de API.
