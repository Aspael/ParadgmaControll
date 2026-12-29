# Architecture — Paradgma

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/arquitetura.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

This document describes the technical architecture of Paradgma, starting with the MVP (see [mvp.md](mvp.md)) and showing how it evolves toward the full vision (see [idea.md](idea.md)). The security model is detailed in [security.md](security.md).

## Principles

1. **Tools first.** Every capability of the system is a typed tool, with an input schema, a risk level and a permission policy. Agents run nothing outside the tools.
2. **No free shell.** The model never gets an unrestricted terminal. Operations are exposed through specific tools.
3. **Permission enforced in code, not in the prompt.** The decision to run an action or ask for confirmation is made by the Permission Engine, never by the model.
4. **Start simple.** One agent with tools in the MVP; multi-agent only when there is a proven gain.
5. **Everything is logged.** Every request, plan, tool call and confirmation goes to the history.
6. **Local by default.** Data, history and settings stay on the user's computer. Only the messages to the AI provider leave the machine.

## Overview

```text
┌─────────────────────────────────────────────┐
│ SMARTPHONE (browser)                        │
│ Mobile-first web interface                  │
└──────────────────────┬──────────────────────┘
                       │ HTTPS (Tailscale Serve)
                       │ REST + SSE
┌──────────────────────▼──────────────────────┐
│ COMPUTER — Paradgma process                 │
│                                             │
│  ┌───────────────────────────────────────┐  │
│  │ API Layer (FastAPI)                   │  │
│  │ Auth · Rate limit · Validation        │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Task Runner                           │  │
│  │ Creates task · emits events (SSE)     │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Agent (tool calling loop)             │◄─┼──► AI provider
│  │ Plan → call → observe → respond       │  │    (external API)
│  └──────────────────┬────────────────────┘  │
│                     │ tool_call             │
│  ┌──────────────────▼────────────────────┐  │
│  │ Permission Engine                     │  │
│  │ allow · confirm · deny                │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Tool Registry / Execution Engine      │  │
│  │ system · apps · browser · files       │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Storage (SQLite)                      │  │
│  │ tasks · events · devices              │  │
│  └───────────────────────────────────────┘  │
└─────────────────────────────────────────────┘
```

## Tech stack

| Layer | Technology | Reason |
|---|---|---|
| Language | Python 3.12+ | AI and system automation ecosystem |
| Server | FastAPI + Uvicorn | Async, typed, simple SSE support |
| Validation | Pydantic v2 | Tool and API schemas |
| Database | SQLite (via SQLModel or `sqlite3`) | No extra install, local file |
| System | `psutil` | CPU, RAM, disk, processes, battery, network |
| Volume (Windows) | `pycaw` | Master volume control via Core Audio |
| Power (Windows) | `ctypes` (`LockWorkStation`, `SetSuspendState`) and `shutdown /s /t 60` | Lock, sleep and shut down with no extra dependencies |
| Screen capture | `mss` | Fast and cross-platform |
| Apps (Windows) | `os.startfile`, Windows registry, Start Menu shortcuts | No heavy dependencies |
| Browser (MVP) | `webbrowser` | Opens URLs in the default browser |
| Browser (v0.3) | Playwright | Automation with an isolated profile |
| Frontend | Next.js (static export) + Tailwind CSS | React components, fast mobile-first styling; the build produces static files served by FastAPI |
| AI providers | Official SDKs behind our own interface | Switch providers without changing the agent |
| Packaging | `pipx` / `uv tool install` | Simple command-line install |

## Proposed folder structure

```text
paradgma/
├── pyproject.toml
├── api/config.example.toml   # template for api/config.toml (created on first run, kept out of Git)
├── README.md
├── docs/                    # Project documentation
├── app/                     # Next.js + Tailwind CSS frontend
│   ├── package.json
│   ├── next.config.ts       # output: "export" (to be configured)
│   └── src/
│       ├── app/             # Routes: /pair, /, /dashboard, /history, /settings
│       ├── components/
│       └── lib/api.ts       # API client + SSE (EventSource)
├── src/paradgma/
│   ├── __main__.py          # CLI: start, pair, devices, config
│   ├── config.py            # Loads and validates config.toml
│   ├── server/
│   │   ├── app.py           # FastAPI app
│   │   ├── routes/          # tasks, devices, dashboard, history
│   │   ├── auth.py          # Pairing, sessions
│   │   └── sse.py           # Event stream
│   ├── agent/
│   │   ├── loop.py          # Tool calling loop
│   │   ├── prompts.py       # System prompt
│   │   └── providers/       # base.py, anthropic.py, openai.py
│   ├── tools/
│   │   ├── base.py          # Tool class, RiskLevel, registry
│   │   ├── system.py
│   │   ├── apps.py
│   │   ├── browser.py
│   │   ├── files.py
│   │   └── power.py         # volume, lock, sleep, shut down
│   ├── permissions/
│   │   ├── engine.py        # Decides allow/confirm/deny
│   │   └── policy.py        # Default and user policies
│   ├── catalog/
│   │   ├── inventory.py     # Lists installed programs (Start Menu, registry, Store)
│   │   ├── blocklist.py     # Blocked terminals and script runners
│   │   ├── classify.py      # Local table + AI without tools (category enum)
│   │   └── suggestions.py   # Fixed suggestions per category
│   ├── insights/
│   │   ├── metrics.py       # Collection: psutil + temperature sensors
│   │   ├── rules.py         # Deterministic alerts
│   │   └── explain.py       # Text explanation by the AI (no tools)
│   ├── storage/
│   │   ├── db.py
│   │   └── models.py
│   └── static/              # Next.js build output (app/out), copied during packaging
└── tests/
```

## Components

### API Layer

MVP endpoints:

| Method | Route | Description |
|---|---|---|
| `POST` | `/api/pair` | Exchanges the pairing code for a session |
| `POST` | `/api/tasks` | Creates a task from a text request |
| `GET` | `/api/tasks/{id}/events` | SSE stream of the task's events |
| `POST` | `/api/tasks/{id}/confirmations/{cid}` | Approves or denies a pending action |
| `POST` | `/api/tasks/{id}/cancel` | Cancels the running task |
| `GET` | `/api/tasks` | Paginated history |
| `GET` | `/api/tasks/{id}` | Details of a task |
| `GET` | `/api/dashboard` | CPU, RAM, disk, battery, temperature and alerts |
| `GET` | `/api/dashboard/insight` | Plain-language explanation of the current alerts (AI without tools) |
| `GET` | `/api/processes` | Active processes sorted by CPU usage (with a `protected` field) |
| `POST` | `/api/processes/{pid}/stop` | Stops a process — a direct user button, after the "Deseja realmente parar?" (Do you really want to stop it?) pop-up |
| `GET` | `/api/apps` | Installed programs with category and suggestions |
| `GET` | `/api/apps/{id}/icon` | Icon extracted from the executable (PNG, cached) |
| `POST` | `/api/apps/{id}/open` | Opens a program directly (no AI) |
| `PATCH` | `/api/apps/{id}` | Manually corrects a program's category |
| `GET` · `PUT` | `/api/volume` | Reads or sets the volume (`level` 0–100, `muted`) — direct button for the `set_volume` tool |
| `POST` | `/api/power/lock` · `/suspend` · `/shutdown` · `/shutdown/cancel` | Lock, sleep, shut down (60 s) and cancel — sleep/shut down only after confirmation in the pop-up |
| `GET` · `PUT` · `DELETE` | `/api/power/schedule` | Scheduled shutdown: reads, sets (`at` with time zone, 2 minutes to 1 year ahead) and cancels |
| `GET` · `POST` | `/api/access` · `/request` · `/redeem` | Timed unlock: without it, remote screen, screenshot, `/power/shutdown` and `PUT /power/schedule` answer **403** |
| `POST` | `/api/screenshot` | Captures the screen and returns the image URL (confirmation first) |
| `GET` | `/api/integrations?refresh=` | Integrations **detected** on the PC (read-only, 15 s cache): Claude Code (`claude --version`, sessions from `claude agents --json`), Codex, OpenCode and Ollama (`--version` and the server saved in `[agents]`) |
| `GET` | `/api/integrations/{id}/session?session=` | Handshake and session banner (read-only): state, model, permission, sandbox, context, cost and the negotiated capabilities. One adapter per program in `session_adapters.py`; if the connection drops, it returns the last banner as `reconnecting` for 60 s, then `offline` |
| `GET` | `/api/integrations/{id}/chat` | Chat options: models, permission levels, folders and the current conversation |
| `POST` | `/api/integrations/{id}/chat/messages` · `/stop` | Sends a message (`text`, `chat`, `model`, `level`, `folder`) · interrupts the answer |
| `POST` | `/api/integrations/{id}/chat/revert` | Reverts the files of one answer: `chat`, `turn` and optionally `files` (positions in the `changes` event list) |
| `GET` | `/api/integrations/{id}/chat/events?chat=&after=` | Long-polling events, the same for every program: `session.start`, `message.delta`, `message.end`, `tool.call`, `tool.result`, `tool.denied`, `usage`, `changes`, `changes.reverted`, `error`, `turn.end` (`chat_service.py` translates `claude -p --output-format stream-json`, `codex exec --json`, `opencode run --format json` and Ollama's `/api/chat`) |
| `GET` · `PUT` · `DELETE` | `/api/wake` | Address of the device that turns the PC on ([guide](power-on.md)). The phone opens it directly; the PC never does |
| `POST` | `/api/integrations/{id}/connect` · `/disconnect` | Connects Codex, OpenCode or Ollama by address: `{"url": "..."}`. The API tests the server and saves it in `[agents]` in `config.toml`; `disconnect` clears it. Refused or unresponsive address → **409** |
| `POST` | `/api/integrations/{id}/start` · `/stop` | Starts the OpenCode or Ollama server (requires `[agents] allow_start`, otherwise **403**) · stops it, only if Paradgma started it |
| `GET` · `POST` | `/api/neurix` · `/cost` · `/optimize` · `/hardware` | Neurix tab: the API runs the `aspael-neurix` MCP server with the PC's Node.js, over standard input/output, and closes it after each query |
| `GET` · `POST` | `/api/ant/options` · `/suggest` · `/estimate` | [Ant mode](ant-mode.md): available agents and folders · tasks suggested by the orchestrator · budget for the form |
| `GET` · `POST` · `PATCH` · `DELETE` | `/api/ant/plans` · `/{id}` · `/{id}/estimate` · `/start` · `/stop` · `/suggest` · `/tasks` | Plans: list, create, read, estimate, run, stop and delete |
| `GET` · `POST` | `/api/sessions/{id}/painel` · `/events` · `/runs` · `/tasks/{n}/approval` | [Live panel](ant-mode.md#live-panel): summary, events (SSE), attempts and approval |
| `GET` · `POST` · `PATCH` · `DELETE` | `/api/mcps` · `/{id}` · `/lessons` | [MCPs](ant-mode.md#mcps): list, add, turn on or off (`{"on": true}`), delete and read `lessons.md` |
| `GET` | `/api/devices` | Paired devices |
| `DELETE` | `/api/devices/{id}` | Revokes a device |
| `GET` | `/api/screenshots/{id}.png` | Downloads a generated screenshot (kept in memory only, 10 min, last 3); the app has a **Baixar** (Download) button |
| `GET` | `/api/screen/frame.jpg` | **View-only** remote screen: one JPEG frame of the main monitor (up to 1280 px) |
| `GET` | `/api/screen/session?after={id}` | Who is viewing the screen and the new chat messages |
| `POST` | `/api/screen/chat` | Sends a message (plain text, up to 500 characters) to the devices that are viewing |
| `POST` | `/api/screen/leave` | Leaves the remote screen (the notice on the PC disappears when no one else is viewing) |

All routes except `/api/pair` and the static files require a valid session.

### App Catalog — installed programs

Builds the list of programs shown on the home screen.

```text
1. Inventory    → Start Menu shortcuts + registry (Uninstall) + Microsoft Store apps
2. Resolution   → real executable path (following the shortcut) + PE OriginalFilename
3. Blocking     → removes terminals and script runners (list below), checking the real executable
4. Sanitization → name ≤ 80 characters, no control characters
5. Classification
     a. known local table (chrome.exe → browser, code.exe → editor ...)
     b. unknown → AI WITHOUT tools, output restricted to the category enum
     c. invalid output → "other"
6. Suggestions  → fixed templates in code, per category
7. Cache        → apps table; only new programs are reclassified
```

**Blocked programs** (not listed, cannot be opened, not even through `open_app`):

| Group | Executables |
|---|---|
| Terminals and shells | `cmd.exe`, `powershell.exe`, `powershell_ise.exe`, `pwsh.exe`, `WindowsTerminal.exe`, `wt.exe`, `conhost.exe`, `bash.exe`, `wsl.exe`, `git-bash.exe`, `git-cmd.exe`, `mintty.exe`, WSL distros (`ubuntu.exe`...) |
| Script runners and interpreters | `wscript.exe`, `cscript.exe`, `mshta.exe`, `rundll32.exe`, `python.exe`, `pythonw.exe`, `py.exe`, `node.exe`, `deno.exe`, `bun.exe`, `perl.exe`, `ruby.exe`, `php.exe`; `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.wsf`, `.hta`, `.cpl`, `.com`, `.reg`, `.msi` files |
| System administration | `regedit.exe`, `mmc.exe` and all `.msc`, `msconfig.exe`, `control.exe`, `taskmgr.exe`, `mdsched.exe`, `recoverydrive.exe`, `rstrui.exe`, `cleanmgr.exe`, `diskpart.exe`, `bcdedit.exe`, `msiexec.exe`, `psr.exe` and others |
| Windows binaries used in attacks | `regsvr32.exe`, `certutil.exe`, `bitsadmin.exe`, `msbuild.exe`, `wmic.exe`, `schtasks.exe`, `netsh.exe`, `reg.exe` and others |

Full list in the code: `api/app/services/apps_service.py` (`BLOCKED_EXES`, `BLOCKED_EXTENSIONS`). Uninstall, help and readme shortcuts are also left out.

The list can only be **extended**, and only in the `config.toml` of the PC itself.

**Categories and suggestions** (fixed in code):

| Category | Examples | Suggestions |
|---|---|---|
| `browser` | Chrome, Firefox, Edge | "Pesquisar algo?" (Search for something?), "Abrir um site?" (Open a website?), "Abrir o YouTube?" (Open YouTube?) |
| `code_editor` | VS Code, PyCharm | "Abrir um projeto?" (Open a project?) |
| `music` | Spotify | "Abrir o Spotify?" (Open Spotify?) |
| `video` | VLC | "Abrir o VLC?" (Open VLC?) |
| `communication` | Discord, Teams, WhatsApp | "Abrir?" (Open?), "Fechar?" (Close?) |
| `game` | Steam, Epic Games | "Abrir a biblioteca?" (Open the library?) |
| `office` | Word, Excel, LibreOffice | "Abrir?" |
| `other` | anything else | "Abrir?" |

Tapping a suggestion **fills in** the mini chat; sending requires a tap from the user. Tapping "Abrir" (Open) on the card calls `/api/apps/{id}/open` directly, with no AI.

### PC Insights — metrics analysis

```text
Collection (psutil + sensors) → Rules in code → Alerts → (optional) AI explains
```

- **Alerts are deterministic**, computed by the code:

  | Alert | Warning | Critical |
  |---|---|---|
  | CPU | > 85% for 5 min | > 95% for 5 min |
  | RAM | > 85% | > 95% |
  | Disk | < 15% free | < 5% free |
  | CPU temperature | > 80 °C | > 90 °C |
  | Battery | < 20% unplugged | < 10% unplugged |

- **Temperature on Windows:** `psutil` does not read sensors on Windows. Use LibreHardwareMonitor (library, may require administrator rights) when available; without a sensor, the interface shows "temperature unavailable" and uses the CPU frequency drop (`psutil.cpu_freq`) as an indirect sign of overheating.
- **The AI only explains.** It receives the numbers and the names of the top-consuming processes (sanitized, marked as data) and returns a short text. The call is made **without tools**, so it cannot run anything.
- Suggested actions are buttons generated by the code ("Ver processos" (View processes), "Fechar <processo>" (Close <process>)) and go through the Permission Engine as usual.

### Task Runner

- Receives the request, creates the task record and starts the agent in an `asyncio.Task`.
- One task at a time in the MVP. New requests while another one is running are queued or rejected.
- Publishes events to a per-task queue, consumed by the SSE endpoint and written to the database.

Event types:

```text
task.started        { request }
plan.created        { steps[] }
tool.requested      { tool, args, risk }
confirmation.needed { confirmation_id, tool, args, summary, expires_at }
confirmation.result { confirmation_id, approved }
tool.completed      { tool, result_summary, attachments[] }
tool.failed         { tool, error }
message             { text }            # partial/final agent response
task.completed      { result, tokens, cost }
task.failed         { error }
task.cancelled      {}
```

### Agent

Execution loop:

```text
1. Build messages: system prompt + conversation history + request
2. Send to the provider with the list of tools (JSON schemas)
3. If the response has a tool_call:
     a. Permission Engine evaluates it
     b. If confirmation is needed → wait for the user
     c. Execute (or log the denial)
     d. Return the result to the model and go back to step 2
4. If the response is final text → end the task
```

Safety limits of the loop:

- At most 15 tool calls per task.
- At most 5 minutes per task (not counting time waiting for confirmation).
- Maximum time per tool (default 30 s).

For tasks with more than one step, the system prompt tells the model to first call the `propose_plan(steps)` pseudo-tool, whose result is shown on the smartphone. This implements the **Task Planner** without needing a separate agent.

### Provider abstraction

```python
class Provider(Protocol):
    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema],
    ) -> ProviderResponse: ...   # text | tool_calls, usage
```

Each provider converts the internal format to its API's format. The agent never knows provider details.

### Tool Registry

```python
class RiskLevel(Enum):
    READ = "read"          # read-only
    LOW = "low"            # visible effect, reversible, harmless
    MEDIUM = "medium"      # changes state or exposes sensitive data
    HIGH = "high"          # modifies/deletes data, administrative commands
    CRITICAL = "critical"  # formatting etc. — denied by default (shut down/sleep are HIGH)

class Tool:
    name: str
    description: str           # text sent to the model
    input_model: type[BaseModel]
    risk: RiskLevel
    timeout_s: int = 30

    async def run(self, args: BaseModel, ctx: ToolContext) -> ToolResult: ...
```

- Arguments are validated by Pydantic before anything runs.
- `ToolContext` provides the allowed folders, the list of allowed apps and the task logger.
- `ToolResult` contains a text summary (for the model), structured data (for the interface) and optional attachments (e.g. an image).

### Permission Engine

Input: tool, arguments, user policy and task context.
Output: `ALLOW`, `CONFIRM` or `DENY`.

Rules, in order:

1. Tool disabled in the configuration → `DENY`.
2. Argument outside the allowed folders/apps → `DENY`.
3. `CRITICAL` risk → `DENY` (unless the user has explicitly enabled it, in which case `CONFIRM`).
4. `HIGH` risk → `CONFIRM`, always.
5. `MEDIUM` risk → `CONFIRM` (configurable to `ALLOW` per tool).
6. "Tainted" task (has already read external content) and risk ≥ `LOW` → `CONFIRM`. See [security.md](security.md#6-prompt-injection).
7. Otherwise → `ALLOW`.

### Storage

MVP tables:

```text
devices        (id, name, token_hash, created_at, last_seen_at, revoked_at)
pairing_codes  (code_hash, expires_at, used_at)
tasks          (id, device_id, request, status, result, tokens_in, tokens_out,
                cost, created_at, finished_at)
task_events    (id, task_id, type, payload_json, created_at)
confirmations  (id, task_id, tool, args_json, status, decided_at, expires_at)
apps           (id, display_name, exe_path, original_filename, publisher,
                category, category_source, blocked, first_seen_at, last_seen_at)
                -- category_source: "local" | "ai" | "user"
```

Data location: `%APPDATA%\Paradgma\` on Windows (database and icons). The configuration lives in `api/config.toml`.

### Frontend

Technology: **Next.js + Tailwind CSS**, with `output: "export"` (static export).

- Next.js is only used to build the interface. No Node server runs: the build produces static HTML/JS/CSS that FastAPI serves from the same origin as the API.
- Consequences: no Server Components with data, no API Routes, no middleware and no optimized `next/image`. All logic lives in the client, consuming `/api/*`.
- Same origin (FastAPI serves both frontend and API) → `SameSite=Strict` cookies work and no CORS is needed.
- Task progress via `EventSource` (SSE), reconnecting with `Last-Event-ID`.
- **Node.js is required** to build the app (`paradgma build`, run automatically on the first `paradgma start`). Once built, FastAPI serves the app; Node does not keep running. In development, `npm run dev` runs Next with a proxy to FastAPI.

MVP screens:

1. **Pareamento** (Pairing) — shown while the device is not paired; the user types the 8-character code generated with `paradgma generate` and is logged in.
2. **Início** (Home) — PC usage (CPU, RAM, disk, temperature and battery), a field to ask the AI for something and the tools, right on the screen. The rest opens in pop-ups:
   - **Métricas** (Metrics) — CPU, RAM, disk, temperature, battery, alerts and the AI explanation;
   - **Processos** (Processes) — CPU usage per process, with a **Parar** (Stop) button and a "Deseja realmente parar? Sim / Não" (Do you really want to stop it? Yes / No) pop-up;
   - **Programas** (Programs) — list with each program's icon (extracted from the executable; without one, the category symbol), category and suggestions;
   - **Ferramentas** (Tools) — direct buttons for the MVP controls: **Volume** (pop-up with a 0–100% slider, ±10, 0/25/50/100% shortcuts and mute), **Bloquear** (Lock), **Captura** (Screenshot), **Suspender** (Sleep) and **Desligar** (Shut down) (the last three with a confirmation pop-up; shutting down shows a 60 s countdown with Cancel);
   - **Mini conversa** (Mini chat) — pop-up opened by the center icon of the navigation bar; opens by itself when a confirmation is pending.
   - Tapping a program opens a pop-up with "Abrir no PC" (Open on PC) and the category's suggestions.
   - Navigation bar with icon and name: Início, **Integrações** (Integrations), Conversa (Chat, center), Histórico (History), Ajustes (Settings).
   - **Integrações** opens a pop-up with Claude Code, Codex and Ollama.
   - **Ajustes** opens a side drawer (right): theme, language (Portuguese, English or Spanish), demo mode, paired devices.
   - **Themes:** Claro (Light, default), Grafite (Graphite, dark gray), Carmesim (Crimson, wine background) and AMOLED (pure black), applied through `data-theme` before the first paint. Anyone on the old Laranja (Orange) theme moves to Claro.
   - **Look:** neutral base with red on actions, icons and indicators, with no gradients, glow or shadows. Errors, warnings and danger always carry an icon or text, because actions and errors are both red. Colors live in `app/src/app/globals.css` (text contrast of at least 4.5:1) and shared pieces in `app/src/components/ui/`.
3. **Processos** — detailed list, opened from an alert.
4. **Histórico** — task list and details.
5. **Configurações** (Settings) — paired devices.

Requirements: work well on screens from 360 px wide, load fast on 4G and be usable with one hand.

## Full flow — example

Request: *"Find my Steam Agent project and open it in VS Code."*

```text
Smartphone                Server                     AI provider
    │ POST /api/tasks        │                           │
    │───────────────────────►│ task.started              │
    │◄── SSE ────────────────│──────────────────────────►│
    │                        │◄── propose_plan([...])    │
    │◄── plan.created ───────│                           │
    │                        │──────────────────────────►│
    │                        │◄── find_project("Steam    │
    │                        │       Agent")             │
    │                        │ Permission: ALLOW (READ)  │
    │◄── tool.completed ─────│ executes                  │
    │                        │──────────────────────────►│
    │                        │◄── open_app("vscode",     │
    │                        │       path=...)           │
    │                        │ Permission: ALLOW (LOW)   │
    │◄── tool.completed ─────│ executes                  │
    │                        │──────────────────────────►│
    │                        │◄── final text             │
    │◄── task.completed ─────│                           │
```

## Evolution to multi-agent (v0.3+)

When the number of tools grows (more than 30) or long tasks need separate context, the single agent evolves into:

```text
ANT (Supervisor)
  ├── receives the request and the plan (generated by URIEL, the Planner)
  └── delegates subtasks to specialist agents,
      each with a subset of the tools:
        MARIEL  (System)  → system_*, process_*
        GABRIEL (App)     → open_app, close_app, list_apps
        RAZIEL  (Browser) → Playwright (isolated profile)
        ZADKIEL (File)    → search_*, move_*, delete_* ...
        HANIEL  (Network) → network_*, ping, dns
```

What stays the same as it evolves:

- All agents go through the **same Permission Engine**.
- "Tainting" from external content propagates between agents: if RAZIEL (Browser) has read a page, the whole task is marked.
- Events keep the same format, with an additional `agent` field (e.g. `"agent": "mariel"`).

## Evolution of other modules

| Module | How it fits in |
|---|---|
| **PC Memory** | `memories` table + `recall` tool; the user views and deletes entries in the interface |
| **Workspaces** | A configuration profile: set of enabled tools, allowed folders and an additional system prompt |
| **Live Monitoring** | Separate SSE endpoint emitting metrics every N seconds while the dashboard is open |
| **MCP / Claude Code / Codex** | Expose the Tool Registry as an MCP server; the Permission Engine still applies |
| **Undo** | Modifying tools record an inverse action (e.g. move back; restore from the recycle bin) |
| **Wake-on-LAN** | Outside the process: requires another always-on device on the network; document as optional |

## Open decisions

- [x] Frontend: Next.js (static export) + Tailwind CSS.
- [x] MVP providers: OpenAI and Anthropic (the user chooses in `config.toml`).
- [ ] Run as a Windows service or as a process started by the user?
- [ ] Project license (MIT, Apache-2.0, GPL-3.0).
