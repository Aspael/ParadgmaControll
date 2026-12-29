# Commands

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/comandos.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

All Paradgma commands, in one place.

## Installation (once)

```bash
cd api
uv tool install --editable .   # installs the "paradgma" command (works from any folder)
paradgma build                 # builds the phone app (requires Node.js)
paradgma tailscale up          # publishes the server on the tailnet with HTTPS
```

For the PC panel (`paradgma desktop`), install with the extra: `uv tool install --editable ".[desktop]"`.

Uninstall the command: `uv tool uninstall paradgma-api`.

> [!TIP]
> With the **installer** ([releases](https://github.com/Aspael/ParadgmaControll/releases/latest)) none of this is needed: the panel does the same with clicks. `Paradgma.exe` also accepts these commands in a terminal, e.g. `Paradgma.exe pair`.
Without installing: `uv run paradgma ...` inside the `api/` folder.

## `paradgma`

| Command | What it does |
|---|---|
| `paradgma start` | Starts the server at `http://127.0.0.1:8000`. On the first run it creates `api/config.toml` and builds the app. **Restarts automatically** if the API crashes or hangs ([details](#automatic-restart)). Ctrl+C stops it |
| `paradgma start --no-restart` | Starts without automatic restart |
| `paradgma desktop` | Opens the **PC panel** with a tray icon: server, pairing code with QR code, devices, terminal password and settings. It is what Paradgma.exe opens. `--minimized` starts in the tray only |
| `paradgma build` | Rebuilds the phone app. Use it after updating the project (`git pull`) |
| `paradgma generate` | Generates the **pairing code**: 8 characters, valid for 5 minutes, single use (like a 2FA code) |
| `paradgma pair` | Same as `generate` |
| `paradgma db` · `db to-postgres` · `db to-sqlite` | Tests the database · copies the data to Postgres · brings it back ([guide](database.md)) |
| `paradgma devices` | Lists the paired devices (ID, name, last access) |
| `paradgma devices revoke <id>` | Removes a device; it goes back to the pairing screen |
| `paradgma remote terminal` | Remote terminal: tells whether it is enabled and which devices asked for access |
| `paradgma remote terminal authorize` | Generates the **password** that unlocks the terminal on the device that asked: 8 characters, 5 minutes, single use. With more than one request, give the ID: `authorize <id>` |
| `paradgma remote terminal close` | Ends every open remote terminal and cancels pending requests and passwords |
| `paradgma tailscale status` | Tells you whether access from the phone is ready and, if not, what is missing |
| `paradgma tailscale up` | Publishes the server on the tailnet with HTTPS (`tailscale serve`); `http://` redirects to `https://`. Persists after restarting the PC |
| `paradgma tailscale down` | Stops publishing (only removes the Paradgma publication) |
| `paradgma vps status` | Tells you whether access through [your VPS](vps.md) is ready and, if not, what is missing |
| `paradgma ntfy test` | Sends a test notification to the phone |
| `paradgma config check` | Validates `api/config.toml` and shows a summary |
| `paradgma config path` | Shows where `config.toml` is |
| `paradgma config init --force` | Recreates `api/config.toml` from the template |
| `paradgma --version` | Version |
| `paradgma --help` | Help |

### Example: first use

```text
> paradgma start
Paradgma 0.5.0
  Config:     C:\...\Paradgma\api\config.toml
  Mode:       tailscale
  Local:      http://127.0.0.1:8000
  App:        served at /
  Tailscale:  ready → https://meu-pc.tailXXXX.ts.net
  Server:     running

> paradgma generate
  Pairing code:  K7QM 2XWP
  Valid for 5 minutes and can only be used once.
  On the device, open https://meu-pc.tailXXXX.ts.net/pair/ and type the code.
```

## Unlock screen, screenshot and shutdown

```text
paradgma remote access                 unlocked devices and requests
paradgma remote access authorize [ID]  generates the code for the device that asked
paradgma remote access revoke [ID]     removes the unlock (no ID: from all)
```

## Remote terminal

Disabled by default. To enable it, in `api/config.toml`:

```toml
[terminal]
enabled = true
```

Restart `paradgma start`. Then, every time:

```text
(phone)  Ferramentas > Terminal > Pedir acesso ao terminal   (Tools > Terminal > Request access)

(PC)     > paradgma remote terminal authorize

           Senha do terminal remoto para "Smartphone (Chrome Android)":  ABCD 1234
           Vale por 5 minutos, só uma vez e só nesse aparelho.

(phone)  type the password > Abrir terminal (Open terminal)
```

Security and limits in [security.md](security.md#remote-terminal).

## Automatic restart

`paradgma start` (and also `npm start` / `npm run dev`) runs the API under a **supervisor**:

| Situation | What happens |
|---|---|
| The API **crashed** (error, closed out of nowhere, force-killed) | It starts again |
| The API **hung** (process alive, but `/api/health` does not answer 3 times in a row, ~30 s) | It stops the API and its windows, then starts again |
| No answer within 45 s of starting | It stops and starts again |
| **Ctrl+C** | Really stops, no restart |

Between attempts the wait doubles (1 s, 2 s, 4 s… up to 30 s) and goes back to 1 s after 1 minute of stable running. Restarts are logged to `%APPDATA%\Paradgma\logs\supervisor.log`. With `[dev] debug = true` the supervisor is off (the uvicorn reloader already watches the process).

## Development (project root)

| Command | What it does | Address |
|---|---|---|
| `npm run dev` | API + app with automatic reload. The app forwards `/api/*` to the API | http://localhost:3000 |
| `npm start` | Builds the app and starts the server (`paradgma build` + `paradgma start`) | http://127.0.0.1:8000 |
| `npm test` | API tests (pytest) | — |
| `npm run pair` · `npm run devices` · `npm run tailscale -- status` | Shortcuts for the `paradgma` commands | — |

The ports come from `api/config.toml` (`[network] port` and `[dev] app_port`). If the API port is taken, for example by the installed Paradgma, `npm run dev` uses the next free one and `npm start` warns and stops.

## Tailscale (Tailscale's own commands)

| Command | What it does |
|---|---|
| `winget install --id Tailscale.Tailscale` | Installs Tailscale on Windows |
| `tailscale up` | Connects the PC to the tailnet (login in the browser) |
| `tailscale status` | Lists the devices on the tailnet |
| `tailscale serve status` | Shows what is published |

Don't confuse `tailscale up` (connects the PC) with `paradgma tailscale up` (publishes Paradgma). Full guide: [tailscale.md](tailscale.md).

## AI key

The key never goes in `config.toml`. Set it as a Windows environment variable and open a new terminal:

```bash
setx PARADGMA_ANTHROPIC_API_KEY "your-key"     # or PARADGMA_OPENAI_API_KEY
```
