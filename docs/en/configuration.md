# Configuration (`api/config.toml`)

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/configuracao.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

The API is a Python project managed by **uv**, so the configuration uses **TOML**, the same format as `pyproject.toml`.

| File | What it is | Goes into Git? |
|---|---|---|
| `api/config.example.toml` | Template with every option commented | Yes |
| `api/config.toml` | **Your configuration.** Created from the template the first time the server starts | No (`.gitignore`) |

- Validate it with `paradgma config check`. A misspelled option is an **error**, it is not ignored.
- Recreate it from the template with `paradgma config init --force`.
- The data (device database, history, icons) lives in `%APPDATA%\Paradgma\`.
- With **Paradgma.exe**, the file is `%APPDATA%\Paradgma\config.toml`, created from the template the first time. A `config.toml` in the same folder as the `.exe` (portable mode) takes priority. The panel (**Configuração**) changes `ai.provider`, `terminal.enabled` and `terminal.shell` without losing comments and validates the file before saving; the rest is edited in the file (**Abrir config.toml** button). Restart the server from the panel for changes to apply.

## Options

### `[ai]`

| Option | Default | Values |
|---|---|---|
| `provider` | `""` | `"openai"` or `"anthropic"` |
| `model` | `""` | Empty = the provider's default model. E.g. `"claude-sonnet-5-5"` |

The key does **not** go here (the server rejects the file if it finds `key`, `token`, `secret` or `password`). Use the `PARADGMA_OPENAI_API_KEY` or `PARADGMA_ANTHROPIC_API_KEY` environment variable.

### `[network]`

| Option | Default | Description |
|---|---|---|
| `mode` | `"tailscale"` | `"tailscale"` (recommended), `"vps"` ([your own server](vps.md)), `"local"` (PC only) or `"lan"` (local network with HTTPS) |
| `host` | `"127.0.0.1"` | In `tailscale`, `vps` and `local` modes it is always `127.0.0.1`. In `lan`, the PC's IP on the network (never `0.0.0.0`) |
| `port` | `8000` | API port, the one `tailscale serve` publishes |
| `public_url` | `""` | The PC's link on the tailnet, e.g. `"https://meu-pc.tailXXXX.ts.net"`. Empty = detected from Tailscale. Required in `vps` mode: your VPS address |
| `vpn_ip`, `vpn_gateway` | `10.13.13.2`, `10.13.13.1` | `vps` mode only: the PC's and the VPS's addresses inside the VPN. No need to change |
| `tls_cert`, `tls_key` | — | `lan` mode only: HTTPS certificate and key |

### `[agents]`

Servers the API checks for the **Integrações** (Integrations) screen. Only addresses on the PC itself or on the tailnet are accepted. The OpenCode, Codex and Ollama ones can also be filled in from the app, in **Integrações › Conectar**.

| Option | Default | Description |
|---|---|---|
| `allow_start` | `false` | `true` lets the phone start the OpenCode and Ollama servers. It can also be turned on in the PC panel, under **Configuração** (Settings). Applies right away, no restart |
| `allow_commands` | `false` | `true` unlocks the **Arquivos e comandos** level in the chat: the AI runs commands on the PC when asked from the phone, which in practice gives control of the PC. Applies immediately |
| `allow_full` | `false` | `true` unlocks the **Acesso completo ao PC** (full PC access) level in the chat: Claude Code, Codex and OpenCode read, change and delete files in any folder and run commands, without asking. It can also be turned on in the PC panel, under **Configuração** (Settings). Applies immediately |
| `opencode_url` | `""` | The same address used in `opencode --server <URL>` |
| `codex_url` | `""` | Codex server: `codex app-server --listen ws://127.0.0.1:4500` → `"ws://127.0.0.1:4500"` |
| `ollama_url` | `""` | Ollama server. Empty = `http://127.0.0.1:11434` |
| `langgraph_url` | `""` | The `langgraph dev` server, e.g. `"http://127.0.0.1:2024"` |

### `[ntfy]`

| Option | Default | Description |
|---|---|---|
| `url` | `""` | Server and topic for [phone notifications](vps.md#notifications-with-ntfy), e.g. `"https://ntfy.example.com/paradgma"`. Empty = no notifications. The token goes in `PARADGMA_NTFY_TOKEN` |

### `[auth]`

| Option | Default | Description |
|---|---|---|
| `session_days` | `30` | The device session expires after this many days without use |
| `pairing_code_minutes` | `5` | How long the pairing code is valid |

### `[permissions]`

| Option | Default | Description |
|---|---|---|
| `allowed_folders` | Desktop, Documents, Downloads, Pictures | Folders the AI can access |
| `project_folders` | `[]` | Extra project folders |
| `medium_risk` | `"confirm"` | `"confirm"` (asks on the phone) or `"allow"` |
| `critical_risk` | `"deny"` | `"deny"` or `"confirm"` |

### `[limits]` and `[history]`

| Option | Default | Description |
|---|---|---|
| `max_tool_calls` | `15` | Tools per AI request |
| `task_timeout_seconds` | `300` | Maximum time for a request |
| `tasks_per_hour` | `20` | AI requests per hour |
| `retention_days` | `90` | Days of history kept |

### `[terminal]`

Remote terminal: opens the PC's `cmd` on the phone. **Disabled by default**, because it gives full control of the PC. Security details in [security.md](security.md#remote-terminal).

| Option | Default | Description |
|---|---|---|
| `enabled` | `false` | `true` makes the terminal work on the phone (every access still needs the password from `paradgma remote terminal authorize`) |
| `shell` | `"cmd"` | `"cmd"` or `"powershell"` |
| `session_minutes` | `30` | Maximum length of each session (1 to 240) |
| `idle_minutes` | `10` | Ends a session idle for this long (1 to 120) |
| `code_minutes` | `5` | How long the password generated on the PC is valid (1 to 30) |

After changing it, restart `paradgma start`.

### `[access]`

PC code that unlocks view screen, screenshot, shutdown and scheduled shutdown on a paired device.

| Option | Default | Description |
|---|---|---|
| `hours` | `24` | How many hours the code unlocks the device for (1 to 720) |
| `code_minutes` | `5` | How long the code generated on the PC is valid (1 to 30) |

### `[wake]`

Address of the device that turns the PC on, used in **Ferramentas › Ligar computador**. What it must answer is in [power-on.md](power-on.md).

| Option | Default | Description |
|---|---|---|
| `url` | `""` | E.g. `"http://192.168.0.50/ligar?chave=YOUR_KEY"`. Empty = uses the address saved from the app. When set, it replaces that one and the app cannot change it. Only `*.ts.net`, `100.64.0.0/10` and local network IPs. Applies right away |

### `[ant]`

| Option | Default | Description |
|---|---|---|
| `folder` | `""` | Where the [Ant mode](ant-mode.md) plan folders live. Empty = `Documents\Paradgma Ant` |
| `allow_commands` | `true` | Allows the **Arquivos e comandos** (files and commands) level in Ant mode: terminal, programs, websites and outside [MCPs](ant-mode.md#mcps). `false` turns it off. Full access follows `[agents] allow_full` |

### `[database]`

| Option | Default | Description |
|---|---|---|
| `url` | `""` | Empty = SQLite. `postgresql://user@server:5432/database` = [Postgres](database.md). The password goes in `PARADGMA_DB_PASSWORD` |

### `[dev]`

| Option | Default | Description |
|---|---|---|
| `debug` | `false` | `true` = `/api/docs` and automatic reload. Never in real use |
| `app_port` | `3000` | App port in `npm run dev` |

## Environment variables

| Variable | What for |
|---|---|
| `PARADGMA_OPENAI_API_KEY` / `PARADGMA_ANTHROPIC_API_KEY` | AI key |
| `PARADGMA_NTFY_TOKEN` | ntfy token, for phone notifications |
| `PARADGMA_<SECTION>__<OPTION>` | Overrides an option without editing the file, e.g. `PARADGMA_NETWORK__PORT=8001` |
| `PARADGMA_CONFIG` | Uses another configuration file (tests) |
| `PARADGMA_DATA_DIR` | Uses another data folder (tests) |
