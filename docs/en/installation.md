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

**With the installer (recommended):** just **Windows 10 or 11 (64-bit)** and **[Tailscale](https://tailscale.com/download)**. Paradgma.exe bundles Python, the phone app and the panel; WebView2, which shows the panel, ships with Windows 11 (on Windows 10 Microsoft installs it through Windows Update or the [WebView2 installer](https://developer.microsoft.com/microsoft-edge/webview2/)).

**From source** (for development), **all three are required** on the server PC:

| Program | What for | Without it |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Installs Python and runs the API (FastAPI) and the `paradgma` command | The server does not start |
| [Node.js](https://nodejs.org/) (LTS) | **Builds the phone app** (Next.js) and runs `npm run dev` | The server runs the API only: the phone gets an empty page |
| [Tailscale](https://tailscale.com/download) | Private access from the phone, over HTTPS | It only works on the PC itself |

> [!IMPORTANT]
> Node.js **does not keep running** in daily use (the Python API serves the phone), but it **is required**: without it the phone app is never built. After updating the project (`git pull`), rebuild with `paradgma build`.
>
> The **Neurix** tab also uses Node.js (22.12 or newer). In the project, the package comes with the app's `npm install`; with `Paradgma.exe`, run `npm install -g aspael-neurix` once.

## Installation

### With the installer (recommended)

1. Download **Paradgma-…-setup.exe** from the [releases page](https://github.com/Aspael/ParadgmaControll/releases/latest). Rather not install? Download **Paradgma-…-portable.zip**, extract it and open `Paradgma.exe`.
2. Install it. No administrator rights needed: it goes to `%LOCALAPPDATA%\Programs\Paradgma`, with a Start menu shortcut and an option to **start with Windows**. The installer asks how your phone will connect, through [Tailscale](tailscale.md) or [your own VPS](vps.md), and shows the right steps at the end.
3. Open **Paradgma**. It lives in the **tray icon**, next to the clock, with the server running, and opens the **PC panel** (in Portuguese):
   - **Servidor** (server): start and stop, phone address and what Tailscale is missing, with a **Publish on the tailnet** button, the **connection** choice and the **phone alerts**;
   - **Conectar celular** (connect phone): generates the pairing code with a **QR code**; point the phone camera and tap Pair;
   - **Aparelhos** (devices): who is connected, with a remove button and the **main phone** option, which stops asking for a code;
   - **Terminal remoto** (remote terminal): on/off and the password when the phone asks for access (the tray notifies you);
   - **Configuração** (settings): AI provider and key, terminal, start with Windows, theme and shortcuts to `config.toml` and the logs.

Closing the window only hides the panel: Paradgma stays in the tray. To quit: right-click the icon › **Sair** (Quit).

`Paradgma.exe` also accepts the same `paradgma` commands in a terminal, for example `Paradgma.exe pair` or `Paradgma.exe devices`.

#### Installer screens

The installer follows the Windows light or dark theme and is also available in English (the screenshots are in Portuguese).

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-01-boas-vindas.webp" width="400" alt="Welcome"><br><sub>Welcome</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-02-atalhos.webp" width="400" alt="Shortcuts and Windows startup"><br><sub>Shortcuts and Windows startup</sub></td>
</tr>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-04-instalando-programas.webp" width="400" alt="Installing, with the feature tour"><br><sub>Installing, with the feature tour</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-05-tudo-pronto.webp" width="400" alt="All set"><br><sub>All set</sub></td>
</tr>
</table>

In the dark theme:

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/escuro-01-boas-vindas.webp" width="400" alt="Welcome (dark theme)"><br><sub>Welcome (dark theme)</sub></td>
  <td align="center" width="50%"><img src="../../print/escuro-05-tudo-pronto.webp" width="400" alt="All set (dark theme)"><br><sub>All set (dark theme)</sub></td>
</tr>
</table>

#### Uninstalling

Windows Settings › Apps › Installed apps › Paradgma. The program, its shortcuts and the Windows startup entry are removed; `config.toml` and the paired devices stay in `%APPDATA%\Paradgma`. To erase everything, delete that folder afterwards.

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-06-desinstalar.webp" width="400" alt="Confirmation"><br><sub>Confirmation</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-08-ate-a-proxima.webp" width="400" alt="See you next time!"><br><sub>See you next time!</sub></td>
</tr>
</table>

### From source

Once, on the PC:

```bash
git clone https://github.com/Aspael/ParadgmaControll.git
cd ParadgmaControll/api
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
| `paradgma desktop` | Opens the **PC panel** with the tray icon, like Paradgma.exe (needs `uv sync --extra desktop` in `api/`) |
| `paradgma generate` | Generates the **pairing code**, like a 2FA code: 8 characters, 5 minutes, single use (= `paradgma pair`) |
| `paradgma devices` | Lists paired devices · `devices revoke <id>` removes one |
| `paradgma remote terminal` · `authorize` · `close` | Remote terminal: access requests · generates the password · ends terminals ([how to enable](commands.md#remote-terminal)) |
| `paradgma build` | Rebuilds the phone app |
| `paradgma tailscale status` · `up` · `down` | What is missing · publish · stop publishing on the tailnet |
| `paradgma config check` · `path` | Validates `api/config.toml` · shows where it is |

**Daily use:** with the installer, Paradgma is already in the tray; from source, `paradgma start` (or `paradgma desktop`). New device: **Conectar celular** in the panel or `paradgma generate`.

For development (project root): `npm run dev` (API + app with hot reload, at http://localhost:3000), `npm start` and `npm test`.

Every command, with examples: **[commands.md](commands.md)**.

## Configuration

The API is a Python project managed by **uv**, so the configuration is a **TOML** file (the `pyproject.toml` format), with no `.env`:

| File | What it is | In Git? |
|---|---|---|
| `api/config.example.toml` | Template with every option commented | Yes |
| `api/config.toml` | **Your configuration**, created from the template the first time the server starts | No (`.gitignore`) |

With **Paradgma.exe**, the file lives in `%APPDATA%\Paradgma\config.toml`. In portable mode, a `config.toml` in the same folder as the `.exe` takes priority. The panel changes some options without losing the file's comments, and opens the file in Notepad for the rest.

```toml
[ai]
provider = "anthropic"      # "openai" | "anthropic"

[network]
port = 8000                  # API port (the one tailscale serve publishes)
public_url = ""              # the PC's tailnet link (empty = detected automatically)

[agents]
opencode_url = ""            # address of "opencode --server"
```

**The AI key never goes in `config.toml`** (the server rejects the file if it finds one). In the panel, **Configuração › Chave da API** saves it in your user's environment variable. From a terminal, use `setx` and open a new terminal:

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
├── packaging/      # Paradgma.exe: PyInstaller (paradgma.spec), installer (installer.iss) and its images
├── scripts/
│   ├── run.mjs           # npm run dev / npm start
│   └── build_release.py  # builds the .exe, the portable .zip and the installer
├── .github/workflows/    # release.yml: builds and publishes the release on a v* tag
└── package.json
```

## Building the release (Paradgma.exe)

From the project root, with uv and Node.js:

```bash
uv run --project api --extra desktop --group build python scripts/build_release.py
```

It creates `dist/Paradgma/Paradgma.exe` and, in `release/`, `Paradgma-<version>-portable.zip`, `Paradgma-<version>-vps.zip`, `SHA256SUMS.txt` and the installer `Paradgma-<version>-setup.exe` (the latter only with [Inno Setup](https://jrsoftware.org/isdl.php) 6.7 or newer). `--skip-web` reuses the already built `app/out`.

The images of the install and uninstall screens live in `packaging/installer/`. Only when changing the art, regenerate them with Chrome or Edge installed: `uv run --project api --extra desktop python scripts/build_installer_art.py`.

To publish: bump `__version__` in `api/app/__init__.py`, update `CHANGELOG.md` and `packaging/release-notes.md`, create the tag (`git tag v0.4.0`) and push it (`git push origin v0.4.0`). The **Release** GitHub Actions workflow runs the tests, builds everything on Windows and publishes the release page with the files. Run by hand (Actions › Release › Run workflow), it only builds: the files are under *Artifacts*.
