# Installation and use

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/instalacao.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

How Paradgma works inside, what to install, how to install it and the daily basics. For the project overview, see the [README](../../README.en.md).

## How it works inside

The **PC is the server** and the **smartphone is the remote control**. They talk over **Tailscale**, a private, encrypted network between your own devices.

```text
  SMARTPHONE (client)                           PC (server, Windows)
  ┌─────────────────────┐                       ┌──────────────────────────────────┐
  │ browser             │   tailnet (Tailscale) │ Tailscale  :443  HTTPS           │
  │ https://meu-pc.     │ ────────────────────▶ │   │  tailscale serve             │
  │   tailXXXX.ts.net   │  encrypted, only the  │   ▼                              │
  │                     │  devices in your      │ Paradgma 127.0.0.1:8000          │
  │ metrics, programs,  │  account              │   ├── app (interface)            │
  │ tools, chat         │ ◀──────────────────── │   ├── API (FastAPI)              │
  └─────────────────────┘     responses         │   └── AI + typed tools           │
                                                └──────────────────────────────────┘
```

1. On the **PC**, Paradgma listens **only on `127.0.0.1`**: no device on the network can reach it directly.
2. **Tailscale** publishes it with **HTTPS inside your tailnet** (`tailscale serve`). No router port is opened.
3. On the **smartphone**, with Tailscale on, open `https://meu-pc.tailXXXX.ts.net` and control the PC from anywhere (Wi-Fi or mobile data).
4. Requests to the AI become **typed tool calls** on the PC, always checked by the permission rules; sensitive actions ask for confirmation on the phone.

> **Why Tailscale?** For a program that controls your PC, what matters is: **nothing exposed to the internet**, **nobody in the middle reading the traffic** and **valid HTTPS without owning a domain**. `tailscale serve` does all three. [Comparison with NetBird, Headscale, ZeroTier, WireGuard, Cloudflare Tunnel and ngrok](tailscale.md#why-tailscale-comparison-with-the-alternatives).

## Requirements

**All three are required** on the server PC:

| Program | What for | Without it |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Installs Python and runs the API (FastAPI) and the `paradgma` command | The server does not start |
| [Node.js](https://nodejs.org/) (LTS) | **Builds the phone app** (Next.js) and runs `npm run dev` | The server runs the API only: the phone gets an empty page |
| [Tailscale](https://tailscale.com/download) | Private access from the phone, over HTTPS | It only works on the PC itself |

> [!IMPORTANT]
> Node.js **does not keep running** in daily use (the Python API serves the phone), but it **is required**: without it the phone app is never built. After updating the project (`git pull`), rebuild with `paradgma build`.

## Installation

Once, on the PC:

```bash
git clone https://github.com/Aspael/Paradgma.git
cd Paradgma/api
uv tool install --editable .      # installs the "paradgma" command (works from any folder)
paradgma build                    # builds the phone app (uses Node.js)
paradgma tailscale up             # publishes the server on the tailnet with HTTPS
paradgma start                    # starts the server
```

In another terminal, generate the code and type it on the phone:

```bash
paradgma generate                 # 8-character code, valid for 5 minutes, single use
```

Tailscale step by step (PC and phone): [tailscale.md](tailscale.md).

## Commands

| Command | What it does |
|---|---|
| `paradgma start` | Starts the server at http://127.0.0.1:8000 (builds the app the first time) and **restarts it if the API crashes or hangs**. Ctrl+C stops it |
| `paradgma generate` | Generates the **pairing code**, like a 2FA code: 8 characters, 5 minutes, single use (= `paradgma pair`) |
| `paradgma devices` | Lists paired devices · `devices revoke <id>` removes one |
| `paradgma remote terminal` · `authorize` · `close` | Remote terminal: access requests · generates the password · ends terminals ([how to enable](commands.md#remote-terminal)) |
| `paradgma build` | Rebuilds the phone app |
| `paradgma tailscale status` · `up` · `down` | What is missing · publish · stop publishing on the tailnet |
| `paradgma config check` · `path` | Validates `api/config.toml` · shows where it is |

**Daily use:** `paradgma start` on the PC, then open the tailnet address on the phone. New device: `paradgma generate`.

For development (project root): `npm run dev` (API + app with hot reload, at http://localhost:3000), `npm start` and `npm test`.

Every command, with examples: **[commands.md](commands.md)**.

## Configuration

The API is a Python project managed by **uv**, so the configuration is a **TOML** file (the `pyproject.toml` format), with no `.env`:

| File | What it is | In Git? |
|---|---|---|
| `api/config.example.toml` | Template with every option commented | Yes |
| `api/config.toml` | **Your configuration**, created from the template the first time the server starts | No (`.gitignore`) |

```toml
[ai]
provider = "anthropic"      # "openai" | "anthropic"

[network]
port = 8000                  # API port (the one tailscale serve publishes)
public_url = ""              # the PC's tailnet link (empty = detected automatically)

[agents]
opencode_url = ""            # address of "opencode --server"
```

**The AI key never goes in `config.toml`** (the server rejects the file if it finds one). Use a Windows environment variable and open a new terminal:

```bash
setx PARADGMA_ANTHROPIC_API_KEY "your-key"     # or PARADGMA_OPENAI_API_KEY
```

Every option: **[configuration.md](configuration.md)**.

## Repository layout

```text
Paradgma/
├── api/            # Back end: Python + FastAPI, "paradgma" command, config.toml
├── app/            # Front end: Next.js + Tailwind CSS (the phone app)
├── docs/
│   ├── pt/         # Documentation in Portuguese
│   ├── en/         # Documentation in English
│   └── assets/     # Banner, animation and screenshots
├── scripts/run.mjs # npm run dev / npm start
└── package.json
```
