# PROJECT GENESIS — Fase 1: Fundação

Infraestrutura de IA coletiva, modular, autônoma e Open Source.

> **Não é um chatbot com aparência futurista.** É a fundação real de um sistema
> que conecta múltiplos modelos, executa agentes especializados, compartilha
> memória, avalia resultados e propõe melhorias — sem depender de API paga.

## Princípios

- Código aberto (MIT)
- Nenhuma API paga obrigatória — Ollama local é o padrão, com fallback offline
- Não depende exclusivamente de OpenAI, Claude ou Gemini
- Arquitetura modular e expansível
- Segurança, versionamento e testes obrigatórios
- Funciona no GitHub Codespaces e no celular (via Codespaces / terminal)

## Arquitetura — Fase 1

```
project-genesis/
├── main.py                 # Entry point: API + CLI
├── genesis/
│   ├── config.py           # Config por env vars (.env)
│   ├── llm.py              # Provedores: Ollama (local) + Fallback offline
│   ├── memory.py           # Memória persistente SQLite
│   ├── core.py             # GENESIS CORE: roteia, coordena, avalia
│   ├── evolution.py        # Autoaperfeiçoamento SEGURO (só propõe, não aplica)
│   ├── api.py              # FastAPI
│   ├── cli.py              # CLI: python -m genesis.cli "sua tarefa"
│   └── agents/
│       ├── base.py         # BaseAgent (contrato de todos os agentes)
│       ├── research.py     # Research Agent
│       ├── developer.py    # Developer Agent
│       ├── analyst.py      # Analyst Agent
│       └── reviewer.py     # Reviewer Agent
├── static/index.html       # UI web simples (sem build)
├── tests/                  # pytest — testes reais, executados na Fase 1
└── .devcontainer/          # GitHub Codespaces pronto
```

### Fluxo de uma tarefa

1. `POST /task` → **Genesis Core** classifica a intenção
2. Core escolhe o agente (`research` / `developer` / `analyst` / `reviewer`)
3. Agente consulta a **Memory** (SQLite) antes de responder
4. Resultado é salvo como memória + experiência
5. **Reviewer** avalia a qualidade (score 0–1 + problemas)
6. **Evolution** registra a experiência e, se houver falha, cria uma
   **proposta** com status `pending` — **nunca aplica em produção sem aprovação**

## Instalação

```bash
git clone <seu-repo>
cd project-genesis
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

### Ollama (opcional, recomendado — modelos locais gratuitos)

```bash
# Instalar: https://ollama.com
ollama pull llama3.2:3b
ollama serve
# Genesis usa OLLAMA_MODEL=llama3.2:3b por padrão.
# Sem Ollama rodando, o sistema usa o FallbackProvider offline
# (respostas estruturadas, sem fingir que é um LLM).
```

## Uso

```bash
# API
python main.py
# → http://127.0.0.1:8000  |  docs: http://127.0.0.1:8000/docs

# CLI
python -m genesis.cli "pesquise sobre energia solar no Brasil"
python -m genesis.cli "analise os números: 10, 20, 30, 100"
python -m genesis.cli "revise este código: def soma(a,b): return a+b"

# Testes
pytest -q
```

## API — Fase 1

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Status, provedor LLM ativo, agentes |
| POST | `/task` | Executa uma tarefa: `{"task": "...", "agent": "auto"}` |
| GET | `/agents` | Lista agentes e capacidades |
| GET | `/memory` | Lista memórias (`?limit=20&kind=...`) |
| POST | `/memory` | Salva memória manualmente |
| GET | `/evolution/history` | Experiências + propostas |
| POST | `/evolution/proposals/{id}/approve` | Aprova proposta (ainda não aplica — Fase 2) |
| POST | `/evolution/proposals/{id}/reject` | Rejeita proposta |

## Evolução autônoma — regra de segurança

O sistema **nunca** altera código de produção sozinho.
Toda melhoria vira uma proposta registrada em SQLite com:

- `status: pending | approved | rejected | applied`
- `before / after` (resultado medido, não promessa)
- `test_command` que valida a mudança

Aplicação automática só existe em ambiente isolado — Fase 2.

## Executar pelo celular

Veja **[docs/CELULAR.md](docs/CELULAR.md)** — passo a passo para GitHub Codespaces
(recomendado, nada instalado no celular) e Termux no Android.

## Fase 3 — Inteligência Coletiva (2026-12-11) ✅

Detalhes em **[docs/FASE3.md](docs/FASE3.md)**. Resumo: colaboração multiagente
real — Core divide em subtarefas, Research/Developer/Analyst trabalham,
Critic procura falhas e contradições, Reviewer avalia, Synthesizer consolida.
Protocolo de mensagens com limites anti-loop (50 mensagens, 3 rodadas),
memória coletiva (mensagens, decisões, erros; trabalho efêmero vs. conhecimento
persistente), um modelo Ollama por agente (`OLLAMA_MODEL_<AGENTE>`), modo
`development` honesto sem Ollama, painel com agentes/estado/histórico/erros.
**52 testes passando** (eram 26). Uso: `POST /collaborate` ou
`.venv/bin/python -m genesis.cli --collaborate "sua tarefa"`.

## Fase 2 — Auditoria (2026-12-11) ✅

Auditoria completa em **[AUDITORIA_FASE2.md](AUDITORIA_FASE2.md)**.
Resumo: **26 testes passando** (eram 12). Corrigidos 8 problemas, o principal:
o modo offline ecoava o prompt interno como se fosse resposta gerada —
agora ele diz claramente o que existe (memória/estatísticas) e o que falta.
Também corrigidos: Analyst poluindo dados com contagens/anos, `python -m genesis`
que falhava, `run.sh` que quebrava com PEP 668, script de Codespaces que era
só comentários, e ausência de testes de API. Problemas ainda abertos (7) listados
na auditoria — nenhum escondido.

## CI — GitHub Actions ✅

Workflow em `.github/workflows/ci.yml`: roda a cada push e PR na `master`,
em Python 3.11 e 3.12 — `pip check`, compilação e `pytest -q`.
Validado localmente: **26 passed**. Repositório já no GitHub
(https://github.com/Fuckcr4zy/project-genesis); o CI passa a rodar
a cada push após este alinhamento de branch.

## Roadmap

- **Fase 1 — Fundação:** Core, 4 agentes, Memory SQLite, Evolution (propostas), API, testes, UI simples
- **Fase 2 — Auditoria (esta):** correções acima, testes de API, Codespaces, instruções para celular
- **Fase 3 — Inteligência Coletiva (esta):** colaboração multiagente, Critic + Synthesizer, protocolo de mensagens, memória coletiva, modelo por agente
- **Fase 4 — Orquestração:** LangGraph, classificador por LLM, sandbox de testes da Evolution, token de API — *só após validar o Ollama com modelo real num Codespace*
- **Fase 4 — Modelos:** roteamento entre Ollama / modelos locais, avaliação comparativa
- **Fase 5 — Colaboração:** múltiplas instâncias Genesis trocando memória

## Licença

MIT — veja `LICENSE`.
