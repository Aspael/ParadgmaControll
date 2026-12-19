# API — ParadgmaControll

Back-end local em **FastAPI**. Roda no PC e serve a API usada pelo front-end (`../app`).

## Estrutura

```text
api/
├── app/
│   ├── main.py                 # cria o FastAPI, proteção de Host, rotas em /api
│   ├── __main__.py             # linha de comando: start, config, tailscale
│   ├── core/
│   │   └── config.py           # lê e valida o config.toml
│   ├── routers/                # rotas HTTP: recebem, validam e chamam um serviço
│   │   └── health.py           # GET /api/health
│   └── services/               # lógica da aplicação, sem nada de HTTP
│       ├── health_service.py
│       └── tailscale_service.py  # status / publicar / remover via tailscale serve
├── tests/
├── config.example.toml
└── pyproject.toml
```

## Primeira vez

Requer o [uv](https://docs.astral.sh/uv/).

```bash
cd api
uv sync
uv run python -m app config init     # cria %APPDATA%\ParadgmaControll\config.toml
```

Edite o arquivo criado e defina `[ai] provider = "openai"` ou `"anthropic"`.
**Não** coloque a chave de API nele: o servidor recusa o arquivo se encontrar uma.

## Rodando

```bash
uv run python -m app                 # inicia em http://127.0.0.1:8000
```

Ao iniciar, ele mostra o config usado, o modo de rede e se o Tailscale está pronto.

| Comando | O que faz |
|---|---|
| `python -m app config check` | Valida o config.toml e mostra o resumo |
| `python -m app config path` | Mostra onde fica o config.toml |
| `python -m app tailscale status` | Diz o que falta para acessar pelo celular |
| `python -m app tailscale up` | Publica o servidor com HTTPS na tailnet |
| `python -m app tailscale down` | Para de publicar |

(Prefixe com `uv run`.)

## Configuração (config.toml)

Ordem de prioridade: **variáveis de ambiente > config.toml > padrões seguros**.
Sem config.toml, valem os padrões (modo `tailscale`, `127.0.0.1:8000`).

- `PARADGMA_CONFIG` — usa outro arquivo (ex.: em desenvolvimento).
- Seções pelo ambiente com `__`: `PARADGMA_NETWORK__PORT=8001`, `PARADGMA_DEV__DEBUG=true`.
- Opção desconhecida (erro de digitação) é erro, não é ignorada.

Veja todas as opções em [`config.example.toml`](config.example.toml).

## Acesso pelo celular — Tailscale (recomendado)

1. Instale o Tailscale no PC e no celular, com a mesma conta.
2. No painel (https://login.tailscale.com/admin/dns), ative **MagicDNS** e **HTTPS Certificates**.
3. Rode `uv run python -m app tailscale up` (uma vez; a publicação persiste).
4. Abra `https://<nome-do-pc>.<tailnet>.ts.net` no celular.

O servidor continua escutando só em `127.0.0.1`; quem recebe as conexões HTTPS é o Tailscale,
e só de aparelhos da sua tailnet. Nenhuma porta é aberta no roteador.

## Rede local (sem Tailscale)

```toml
[network]
mode = "lan"
host = "192.168.0.10"          # IP do PC na rede — nunca 0.0.0.0
tls_cert = "C:/certs/cert.pem" # HTTPS obrigatório
tls_key = "C:/certs/key.pem"
```

## Testes

```bash
uv run pytest
```

## Segurança

- Escuta só em `127.0.0.1` (modos `tailscale` e `local`); o modo `lan` exige IP específico e HTTPS.
- Cabeçalho Host verificado (bloqueia DNS rebinding de sites abertos no navegador do PC).
- `/api/docs` só com `[dev] debug = true`.
- Chaves de API nunca no config.toml. Detalhes em [`docs/seguranca.md`](../docs/seguranca.md).
