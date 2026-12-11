# PROJECT GENESIS — Execução pelo celular

Você não precisa de computador. Existem 2 caminhos pelo celular.
O recomendado é o **Caminho A (GitHub Codespaces)** — nada é instalado no celular.

---

## Caminho A — GitHub Codespaces (recomendado)

### 1. Criar o repositório (uma única vez, pelo navegador do celular)

1. Abra https://github.com/new no navegador do celular (Chrome).
2. Nome do repositório: `project-genesis`
3. Marque **Public** (o projeto é open source).
4. Toque em **Create repository**.
5. Na página do repositório vazio, copie a URL — ex.: `https://github.com/SEU-USUARIO/project-genesis.git`

> Se o projeto já estiver no seu computador/VM, suba com estes comandos no terminal:
> ```bash
> cd project-genesis
> git init
> git add .
> git commit -m "feat: Fase 1 - Fundação do PROJECT GENESIS"
> git branch -M main
> git remote add origin https://github.com/SEU-USUARIO/project-genesis.git
> git push -u origin main
> ```

### 2. Abrir o Codespace (toda vez que for usar)

1. No navegador do celular, abra o repositório no GitHub.
2. Toque em **Code** (botão verde) → aba **Codespaces** → **Create codespace on main**.
3. Aguarde 1 a 3 minutos. O Codespace abre o VS Code no navegador.
   O setup roda sozinho (`scripts/setup-codespaces.sh`): cria a venv,
   instala as dependências e roda `pytest -q`. Se aparecer `26 passed`, a fundação está ok.

### 3. Rodar a API dentro do Codespace

No terminal do VS Code (menu → Terminal → New Terminal):

```bash
bash scripts/run.sh
```

Saída esperada:

```
Subindo a API — http://127.0.0.1:8000  |  docs: http://127.0.0.1:8000/docs
```

O VS Code mostra um aviso **“Your application running on port 8000 is available”** — toque em **Open in Browser**.
Vai abrir a UI simples do Genesis. Para a documentação interativa, troque o final da URL para `/docs`.

### 4. Testar pelo celular (na UI ou no terminal)

Na UI, digite por exemplo:

```
analise os números: 10, 20, 30, 100
```

Ou no terminal do Codespace:

```bash
.venv/bin/python -m genesis "analise os números: 10, 20, 30"
.venv/bin/python -m genesis "pesquise sobre energia solar no Brasil"
.venv/bin/python -m pytest -q
```

### 5. Ligar o modelo local (Ollama) — opcional, dentro do Codespace

Sem Ollama, o Genesis funciona em **modo offline**: análise numérica, roteamento,
memória e avaliação funcionam; só não há texto gerado por modelo — e ele avisa isso,
não inventa resposta.

Para ligar o modelo (grátis, ~2 GB de download):

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b
ollama serve &
```

Depois reinicie a API (`bash scripts/run.sh`) — o `/health` deve mostrar `"llm_provider": "ollama"`.

### 6. Fechar sem perder nada

O código fica salvo no GitHub. O banco `data/genesis.db` **não** vai para o GitHub
(está no `.gitignore`) — a memória do Codespace é local a ele.
Para não perder memórias importantes, exporte antes de apagar o Codespace
(na Fase 2 ainda não há exportação automática — ver `AUDITORIA_FASE2.md`).

Para parar: no GitHub → Code → Codespaces → **Stop codespace**.
Para apagar: **Delete codespace**.

---

## Caminho B — Termux no Android (avançado, sem GitHub)

1. Instale o **Termux** (F-Droid, não a Play Store desatualizada).
2. No Termux:
   ```bash
   pkg update && pkg install python git -y
   git clone https://github.com/SEU-USUARIO/project-genesis.git
   cd project-genesis
   bash scripts/run.sh
   ```
3. Abra no navegador do celular: `http://127.0.0.1:8000`

Limitação: o Ollama não roda bem no Termux — use o modo offline ou o Caminho A.

---

## Problemas comuns no celular

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `externally-managed-environment` | `pip install` no Python do sistema | Use `bash scripts/run.sh` (ele usa `.venv`) |
| `No module named genesis.__main__` | Versão antiga da Fase 1 | Atualize o repo — corrigido na Fase 2 |
| Resposta “modo offline” | Ollama não está rodando | Normal sem modelo; siga o passo 5 ou use só análise/memória |
| Codespace demorando | Primeira criação baixa a imagem | Aguarde; nas próximas vezes é mais rápido |
| Porta 8000 não abre | API não subiu | Veja o terminal: deve mostrar o endereço `http://127.0.0.1:8000` |
