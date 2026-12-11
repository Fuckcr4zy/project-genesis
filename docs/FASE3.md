# FASE 3 — Inteligência Coletiva

Data: 2026-12-11 · Auditoria da Fase 2 antes de implementar: 26 testes passando,
2 commits, CI presente, Ollama indisponível (modo development) — estado confirmado
antes de qualquer mudança.

## Auditoria da Fase 2 (pré-implementação)

- `pytest -q`: 26 passed
- Git: 2 commits, árvore limpa
- Ollama: `curl http://127.0.0.1:11434/api/tags` sem resposta → modo development
- Nada quebrado herdado; nenhum arquivo funcional apagado.

## Arquitetura nova

```
Usuário → POST /collaborate | CLI --collaborate
  → GENESIS CORE (coordena)
    → plan() divide em subtarefas (regras, máx. 4)
    → MessageBus: core → agente → core (mensagens persistidas no SQLite)
    → agentes trabalham (memória de trabalho por tarefa)
    → CRITIC: acha falhas/contradições (determinístico + LLM se houver)
    → revisão: no máx. 1 rodada extra, só agentes citados em achados graves
    → REVIEWER: avalia qualidade de cada contribuição
    → SYNTHESIZER: consolida tudo (nenhuma contribuição some em silêncio)
    → CORE entrega + limpa memória de trabalho + persiste colaboração
```

## Agentes (7 no total)

| Agente | Função | Entra quando |
|---|---|---|
| research / researcher | pesquisa e coleta informações | sempre (contexto) |
| developer | programação | tarefa menciona código/python/bug |
| analyst | raciocínio e análise (estatística real) | números/dados ou tarefa longa |
| critic | procura erros e contradições | sempre, após as contribuições |
| reviewer | avalia qualidade | sempre, após o critic |
| synthesizer | consolida a resposta final | sempre, por último |
| core | coordena tudo | sempre |

Cada agente tem: identidade (`role`), instruções próprias (`system_prompt`),
modelo Ollama próprio (`OLLAMA_MODEL_<AGENTE>` ou `OLLAMA_MODEL`), entrada e
saída estruturadas (`AgentResult` + `extra`), registro de atividades e acesso
controlado à memória (só via `_recall` / `log_activity`, nunca SQL direto).

## Protocolo de mensagens (`genesis/messaging.py`)

Campos: `task_id`, `from_agent`, `to_agent`, `content`, `state`
(pending/delivered/processed/failed), `round_no`, `created_at`.
Limites: máx. 50 mensagens/tarefa, máx. 3 rodadas, duplicata exata recusada
(anti-loop). Tudo persistido na tabela `messages`.

## Memória coletiva (`genesis/memory.py`, novas tabelas)

- `messages` — histórico de comunicação entre agentes
- `decisions` — por que o Core escolheu cada agente
- `working_memory` — rascunho da tarefa em curso; **apagada ao fim** da colaboração
- `collaborations` — resultado consolidado por `task_id`
- `memories` / `tasks` / `experiences` — conhecimento persistente (inalterado)
- Erros: `experiences` com `kind='failure'` (`GET /errors`)

## Modelos por agente

`genesis/config.py`: `model_for(agent)` lê `OLLAMA_MODEL_<AGENTE>`.
`genesis/llm.py`: `get_provider_for(agent)` + `system_mode()` —
`operational` só com Ollama alcançável, senão `development`, e o sistema diz
isso no `/health`, no painel e na resposta consolidada. Nada é fingido.
Cache de disponibilidade (10 s) — sem ele, cada `GenesisCore` fazia 6
checagens HTTP e a suíte levava 30 s; agora leva ~1,5 s.

## Correção extra encontrada durante a Fase 3

O Research citava o próprio log de atividade como "memória relevante"
(`[research] iniciar subtarefa...`). `_recall()` agora filtra `kind='activity'`.
Teste cobre o comportamento indiretamente (colaboração limpa) e o CLI foi
revalidado ao vivo após a correção.

## Interface (`static/index.html`)

Painel com: lista de agentes (função, modelo, estado), modo do sistema,
formulário de colaboração, resultado consolidado, histórico de colaborações
e registro de erros.

## API nova

| Método | Rota | Descrição |
|---|---|---|
| POST | `/collaborate` | Colaboração completa |
| GET | `/collaboration/{task_id}` | Colaboração + mensagens + decisões |
| GET | `/collaborations` | Histórico de colaborações |
| GET | `/messages?task_id=` | Histórico de mensagens |
| GET | `/decisions?task_id=` | Histórico de decisões |
| GET | `/errors` | Registro de erros |
| GET | `/agents` | Agora com função, modelo, provedor e estado |
| GET | `/health` | Agora com `mode` |

## Testes executados de verdade

```
52 passed, 1 warning in ~1.7s
```

- `tests/test_collaboration.py` (novo, 20 testes): bus (campos, duplicata,
  limite de rodada, limite de mensagens), plano (developer/analyst, máx.
  subtarefas), 7 agentes com identidade, memória de trabalho limpa após
  colaborar, decisões registradas, memória compartilhada, Critic (totais
  divergentes → needs_revision; consistentes → pass), Synthesizer (inclui
  todos os agentes), colaboração fim a fim, tarefa vazia, sobrevivência a
  falha de agente, limite de rodadas, modo development honesto.
- `tests/test_api.py` (+6 testes Fase 3): `/collaborate`, detalhe,
  404, agentes com status, `/health` com modo, `/errors`.
- Validação ao vivo: CLI `--collaborate` (research+analyst e
  research+developer+analyst) e API na porta 8005 (`/health`,
  `/collaborate`, `/collaboration/{id}`, `/agents`) — todos 200.

O único warning é a depreciação do `starlette/testclient` (lib, não nosso código).

## Limitações conhecidas (não escondidas)

1. Decomposição por regras, não por LLM — tarefas ambíguas podem cair no plano genérico.
2. Roteamento por palavra-chave herdado da Fase 1 (empates vão para research).
3. Qualidade do Reviewer mede integridade, não completude (herdado da Fase 2).
4. Ollama ainda não testado com modelo real — caminho validado só por leitura + fallback.
5. Sem autenticação na API (local por padrão).
6. Memória de trabalho é apagada, mas as contribuições offline salvas como
   `kind='research'`/`'analysis'` continuam sendo reencontradas como fonte.

## Próxima etapa recomendada

Fase 4: validar Ollama com modelo real num Codespace; depois LangGraph para
orquestração (substituindo o plano por regras), classificador por LLM e
token de API.
