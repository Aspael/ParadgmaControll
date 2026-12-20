# MVP — Paradgma v0.1

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/mvp.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

> **Status:** scope approved on December 19, 2026.

This document defines the scope of the first usable version of Paradgma. The full product vision is in [idea.md](idea.md); the technical architecture in [architecture.md](architecture.md); the security model in [security.md](security.md).

## MVP goal

Validate the product's main flow with the smallest possible scope:

> **The user opens the smartphone's browser, sends a request in natural language and the computer carries out the task safely, showing the progress and the result.**

The MVP is a **lite version**: basic computer queries and controls, simple and direct requests. Complex tasks (code analysis, browser automation, file organization, long tasks with several agents) are left for later versions.

The MVP does not try to cover every planned feature. It tries to prove that:

1. The smartphone → PC connection works simply and securely.
2. A language model can choose and run local tools correctly.
3. The user stays in control of sensitive actions through confirmations.

## Initial target audience

- Technical user (developer, IT student, enthusiast).
- A single user per installation (the owner of the computer).
- Operating system: **Windows 10/11** as the main target. Linux and macOS are left for later versions.

## Scope — what is in

### 1. Local server

- Python application running on the computer (`paradgma start`).
- Mobile-first web interface served by the server itself.
- Configuration through the `api/config.toml` file (AI provider, port, network mode, agents). The API key lives in a Windows environment variable, never in the file.

### 2. Connection

- **Tailscale** as the main method, with HTTPS through `tailscale serve`.
- **Local network** available only when explicitly enabled in the configuration, with a security warning.
- By default the server listens only on `127.0.0.1`.

### 3. Authentication

- Pairing by **code** (no QR code):
  1. The device joins the tailnet and opens the PC address. Since it is not paired yet, the **pairing screen** appears.
  2. On the PC, `paradgma generate` creates an **8-character** code with uppercase letters and digits (e.g. `K7QM2XWP`). It is valid for 5 minutes and can be used only once.
  3. The user types the code on the device and is **logged in**: they can now use the computer.
- After pairing, the device gets a session token in a secure cookie and stays logged in (the session expires after 30 days without use).
- Paired devices can be revoked.

### 4. Agent

- **A single agent** with tool calling, running a loop: interpret → plan → run tool → observe → respond.
- The plan is shown to the user before execution when the task involves more than one step.
- **Two AI providers** in the MVP: **OpenAI** and **Anthropic**, both with reliable tool calling. The user chooses the provider and model in `api/config.toml` (`[ai] provider = "openai" | "anthropic"`) and sets the API key in the matching environment variable (`PARADGMA_OPENAI_API_KEY` or `PARADGMA_ANTHROPIC_API_KEY`). The provider layer is abstracted to make it easy to add others later.

### 5. Tools (19)

#### Queries, applications, browser and files

| # | Tool | Description | Risk |
|---|---|---|---|
| 1 | `system_info` | OS, CPU, total RAM, GPU, hostname | Read |
| 2 | `resource_usage` | Current CPU, RAM and disk usage | Read |
| 3 | `disk_space` | Free/used space per drive | Read |
| 4 | `battery_status` | Battery level and state | Read |
| 5 | `network_status` | Connectivity, local IP, latency | Read |
| 6 | `list_processes` | Active processes sorted by usage | Read |
| 7 | `list_apps` | Known installed applications | Read |
| 8 | `open_app` | Opens an application from the allowlist | Low |
| 9 | `close_app` | Closes an application | Medium — confirmation |
| 10 | `open_url` | Opens a URL in the default browser | Low |
| 11 | `web_search` | Opens a search in the default browser | Low |
| 12 | `search_files` | Searches files by name/extension in allowed folders | Read |
| 13 | `largest_files` | Lists the largest files in an allowed folder | Read |
| 14 | `screenshot` | Captures the screen and sends the image to the smartphone | Medium — confirmation |
| 15 | `find_project` | Locates project folders (with `.git`, `package.json`, etc.) | Read |

#### Basic PC controls

| # | Tool | Description | Risk |
|---|---|---|---|
| 16 | `set_volume` | Raises, lowers, sets the level (0–100) or toggles mute | Low |
| 17 | `lock_pc` | Locks the Windows session (lock screen) | Low |
| 18 | `suspend_pc` | Puts the PC to sleep | High — confirmation |
| 19 | `shutdown_pc` | Shuts down the PC | High — confirmation |

Rules for the power controls:

- `suspend_pc` and `shutdown_pc` **end remote access**. The confirmation card says this explicitly. Once suspended or shut down, the PC only becomes reachable again when someone turns it on or wakes it locally (Wake-on-LAN is left for later).
- `shutdown_pc` schedules the shutdown with a **60-second delay**, to give time to save what is open and to cancel on the PC itself (`shutdown /a`). The shutdown request is recorded in the history before running.
- Before running, the server saves the task result and sends the final event to the smartphone, so the user sees the confirmation before the connection drops.
- `lock_pc` does not interrupt Paradgma: the server keeps responding, but `screenshot` starts capturing the lock screen.

The MVP does **not** include tools that modify or delete files, send files to the smartphone, or run shell commands **by the AI**. The [remote terminal](security.md#remote-terminal), used by the person, is optional and disabled by default.

### 6. Confirmations

- Tools marked as "confirmation" pause execution and show a card on the smartphone with: action, parameters and **Aprovar** (Approve) / **Negar** (Deny) buttons.
- With no answer within 2 minutes, the action is denied automatically.

### 7. Real-time progress

- The smartphone follows each step (thinking → calling tool → result) through **Server-Sent Events (SSE)**.

### 8. History

- Each task is recorded in SQLite: request, plan, tools called, parameters, results, confirmations and errors.
- History screen in the interface with the latest tasks.

### 9. Home screen

A single screen with three blocks (details in [architecture.md](architecture.md#frontend)):

- **Métricas do PC** (PC metrics) — CPU, RAM, disk, battery and temperature (when available). Alerts calculated by the code (e.g. "the PC is getting very hot") and a short explanation written by the AI. Refreshed when the screen opens or manually — no continuous streaming.
- **Programas instalados** (Installed programs) — list read from Windows, **without terminals** (`cmd`, PowerShell, Windows Terminal, WSL etc.). Each program gets a category; each category shows fixed suggestions (browser → "Pesquisar algo?" (Search for something?), "Abrir um site?" (Open a site?)).
- **Mini conversa** (Mini chat) — field for natural language requests, with progress and confirmations.

The prompt injection protections for this screen are in [security.md](security.md#6-prompt-injection).

## Out of scope for the MVP

| Feature | Planned version |
|---|---|
| Modify, move or organize files | v0.2 |
| Send files from the PC to the smartphone | v0.2 |
| Restart the PC | v0.2 |
| Complex tasks (code analysis, long automations) | v0.3+ |
| Multiple providers (Gemini, OpenRouter, Ollama) | v0.2 |
| RAZIEL (Browser Agent) with automation (Playwright) | v0.3 |
| Multi-agent architecture | v0.3 |
| Continuous live monitoring | v0.3 |
| Running shell commands by the AI (allowlist) | v0.3 |
| PC Memory (contextual memory) | v0.4 |
| Workspaces | v0.4 |
| Integration with Claude Code / OpenCode / MCP | v0.4 |
| Operation rollback | v0.4 |
| Linux and macOS support | v0.5 |
| Multiple users | Not planned |

## Acceptance criteria

The MVP is done when:

- [ ] Installation and first run take less than 10 minutes following the README.
- [ ] Smartphone pairing by code (generated with `paradgma generate`) works over Tailscale with HTTPS.
- [ ] All 19 tools work on Windows 11.
- [ ] The agent works with both providers (OpenAI and Anthropic); the test requests pass on both.
- [ ] The example requests below are completed correctly in at least 9 out of 10 attempts (in the repeated shutdown and suspend tests, the system call is simulated; the real execution is tested once manually).
- [ ] No medium- or high-risk tool runs without confirmation.
- [ ] An unpaired device cannot reach any API route.
- [ ] Every task appears in the history with its plan and result.

### Test requests

1. "How much RAM am I using?"
2. "What is my processor model?"
3. "How much space do I have on drive C?"
4. "Show the 5 processes using the most CPU."
5. "Open Visual Studio Code."
6. "Close Discord." (must ask for confirmation)
7. "Go to YouTube."
8. "Search for FastAPI."
9. "Look for PDF files in the Downloads folder."
10. "Find my Steam Agent project."
11. "What are the largest files in the Downloads folder?"
12. "Take a screenshot." (must ask for confirmation)
13. "Find my Steam Agent project and open it in VS Code." (two-step task)
14. "Turn the volume up." / "Set the volume to 30%." / "Mute it."
15. "Lock the PC."
16. "Put the PC to sleep." (must ask for confirmation and warn that remote access will drop)
17. "Shut down the PC." (must ask for confirmation, warn that remote access will drop and schedule it with a 60 s delay)

## Delivery plan

| Stage | Deliverables |
|---|---|
| 1. Foundation | Project structure, configuration, FastAPI server, SQLite |
| 2. Tools | Tool registry, implementation of the 19 tools, tests |
| 3. Agent | Provider layer (OpenAI and Anthropic), agent loop, permission system |
| 4. Interface | Mobile-first chat, SSE, confirmation cards, dashboard, history |
| 5. Security | Code pairing, sessions, rate limiting, network configuration |
| 6. Polish | README, installation, tests with the reference requests |

## MVP risks

| Risk | Mitigation |
|---|---|
| The model picks the wrong tool | Clear, tested tool descriptions; few tools in the MVP |
| High API cost | Show tokens/cost per task in the history |
| PC goes to sleep | Document the power settings; Wake-on-LAN is left for later |
| Tailscale is hard for beginners | Step-by-step guide with screenshots |
