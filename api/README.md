# API — ParadgmaControll

Back-end local em **FastAPI**. Roda no PC e serve a API usada pelo front-end (`../app`).

## Estrutura

```text
api/
├── app/
│   ├── main.py          # cria o FastAPI e registra as rotas (/api/...)
│   ├── __main__.py      # `python -m app` → inicia o uvicorn
│   ├── core/
│   │   └── config.py    # configuração (variáveis PARADGMA_*)
│   ├── routers/         # rotas HTTP: recebem, validam e chamam um serviço
│   │   └── health.py    # GET /api/health
│   └── services/        # lógica da aplicação, sem nada de HTTP
│       └── health_service.py
├── tests/
└── pyproject.toml
```

## Rodando

Requer o [uv](https://docs.astral.sh/uv/).

```bash
cd api
uv sync
uv run python -m app
```

A API sobe em http://127.0.0.1:8000 — teste com http://127.0.0.1:8000/api/health.

Para ativar a documentação interativa em `/api/docs` e o recarregamento automático:

```bash
PARADGMA_DEBUG=true uv run python -m app
```

## Testes

```bash
uv run pytest
```

## Segurança

Por padrão a API escuta só em `127.0.0.1`. O acesso pelo celular é feito pelo `tailscale serve` (HTTPS), conforme [`harness/seguranca.md`](../harness/seguranca.md).
