# API — ParadgmaControll

Back-end local em **FastAPI**. Roda no PC e serve a API usada pelo front-end (`../app`).

## Estrutura

```text
api/
├── app/
│   ├── main.py                 # cria o FastAPI, middlewares, rotas em /api, serve o app
│   ├── screen_indicator.py     # faixa "sua tela está sendo vista" (processo separado)
│   ├── screen_chat_window.py   # janela de chat no PC (só texto, não é o cmd)
│   ├── __main__.py             # linha de comando: start, config, tailscale, pair, devices
│   ├── core/
│   │   ├── config.py           # lê e valida o config.toml
│   │   ├── db.py               # SQLite (aparelhos, códigos, histórico, categorias)
│   │   └── security.py         # sessão, checagem de Origin, limites de requisição
│   ├── routers/                # rotas HTTP: recebem, validam e chamam um serviço
│   │   ├── health.py           # /api/health
│   │   ├── auth.py             # /api/pair, /api/devices
│   │   ├── system.py           # /api/dashboard, /api/processes, /api/apps
│   │   ├── pc.py               # /api/volume, /api/power/*, /api/screenshot
│   │   ├── screen.py           # /api/screen/* (tela remota só para ver + chat)
│   │   └── tasks.py            # /api/tasks (histórico), /api/integrations
│   └── services/               # lógica da aplicação, sem nada de HTTP
│       ├── auth_service.py     # pareamento e sessões (só hashes no banco)
│       ├── metrics_service.py  # psutil + alertas determinísticos
│       ├── process_service.py  # lista e "Parar" (só processos do usuário)
│       ├── apps_service.py     # Menu Iniciar, bloqueio de terminais, categorias
│       ├── pc_service.py       # volume (pycaw), energia, captura (mss)
│       ├── screen_service.py   # quem está vendo, chat e a faixa de aviso no PC
│       ├── history_service.py  # histórico de ações
│       ├── winfiles.py         # atalhos .lnk e nome original do executável
│       └── tailscale_service.py
├── tests/                      # o Windows é simulado: nenhum teste bloqueia ou desliga o PC
├── config.example.toml
└── pyproject.toml
```

## Rotas

Todas exigem um aparelho pareado, menos `/api/health` e `/api/pair`. Requisições que alteram algo
(`POST`, `PUT`, `PATCH`, `DELETE`) precisam do cabeçalho `Origin` do próprio servidor.

| Rota | O que faz |
|---|---|
| `POST /api/pair` | Troca o código de 8 caracteres por uma sessão (cookie `HttpOnly`, `SameSite=Strict`) |
| `GET /api/devices` · `DELETE /api/devices/{id}` | Lista e remove aparelhos pareados |
| `GET /api/dashboard` | CPU, RAM, disco, bateria e alertas calculados pelo código |
| `GET /api/processes` · `POST /api/processes/{pid}/stop` | Processos por uso de CPU; parar só os do usuário |
| `GET /api/apps` · `POST /api/apps/{id}/open` · `PATCH /api/apps/{id}` | Programas do Menu Iniciar, abrir, corrigir categoria |
| `GET` · `PUT /api/volume` | Volume (`level` 0–100, `muted`) |
| `POST /api/power/lock` · `suspend` · `shutdown` · `shutdown/cancel` | Bloquear, suspender, desligar em 60 s e cancelar |
| `POST /api/screenshot` · `GET /api/screenshots/{id}.png` | Captura de tela (só na memória, 10 min) |
| `GET /api/screen/frame.jpg` · `GET /api/screen/session` · `POST /api/screen/chat` · `POST /api/screen/leave` | Tela remota **só para ver** + chat entre os aparelhos; o PC mostra um aviso enquanto alguém vê |
| `GET /api/apps/{id}/icon` | Ícone real do programa (PNG extraído do .exe, em cache) |
| `GET /api/tasks` | Histórico de ações |
| `POST /api/tasks`, `GET /api/dashboard/insight` | **503** até a IA ser implementada |
| `GET /api/integrations` | Agentes (v0.4): conectar responde **501** |

## Primeira vez

Requer o [uv](https://docs.astral.sh/uv/).

```bash
cd api
uv sync
uv run python -m app config check    # cria o api/config.toml (na 1ª vez) e valida
```

Depois, pareie o celular:

```bash
uv run python -m app pair           # mostra um código de 8 caracteres (vale 5 min, uso único)
```

Abra o app no celular, ele leva à tela de pareamento; digite o código. Para ver ou remover aparelhos:
`uv run python -m app devices` e `uv run python -m app devices revoke <id>`.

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

- **`config.example.toml`**: o modelo, vai para o Git.
- **`config.toml`**: a sua configuração, nesta pasta. O servidor cria a partir do modelo na primeira vez; não vai para o Git.
  `uv run python -m app config init --force` recria a partir do modelo.
- Dados (banco e ícones) ficam em `%APPDATA%\ParadgmaControll\`.
- Chaves de API só em variável de ambiente do Windows: `PARADGMA_OPENAI_API_KEY` ou `PARADGMA_ANTHROPIC_API_KEY`.
- `PARADGMA_CONFIG` usa outro arquivo (testes).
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
