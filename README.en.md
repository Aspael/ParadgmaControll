<p align="center">
  <img src="docs/assets/banner-en.svg" alt="Paradgma: control your PC from your phone, with AI, safely" width="100%">
</p>

<p align="center">
  <a href="README.md"><img src="docs/assets/flags/br.svg" height="14" alt=""> Português</a> &nbsp;·&nbsp; <img src="docs/assets/flags/us.svg" height="14" alt=""> <b>English</b>
</p>

<p align="center">
  <img src="docs/assets/readme/badge-windows.svg" alt="Windows 10 e 11" height="30">
  <img src="docs/assets/readme/badge-opensource-en.svg" alt="open source" height="30">
</p>

<p align="center">
  <img src="docs/assets/readme/tagline-en.svg" width="100%" alt="Your computer, in your pocket.">
</p>

<p align="center">
<b>Paradgma</b> turns your smartphone into a smart remote control for your PC.<br>
Keep an eye on the computer, fix problems and ask for tasks in plain language, from anywhere,<br>
without exposing the PC to the internet.
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

<table>
<tr>
<td width="300" align="center"><img src="docs/assets/demo.webp" width="270" alt="Animation of the app screens"></td>
<td>

### What you can do

- **Check the PC's health**: CPU, memory, disk, battery and temperature, with alerts explained in plain language
- **Look after programs**: see what is open, launch programs and close the one that froze
- **Quick controls**: volume, lock, screenshot, sleep and shut down
- **See the PC screen** live, with a chat between the phone and whoever is at the computer
- **Ask the AI**: "open Chrome and search for cake recipes"
- **Chat with AI agents** such as Claude Code, Codex, OpenCode and Ollama running on the PC, and revert what they changed
- **Ant mode**: build a plan with several agents, tasks, an end time and a spending limit, and watch it on a live panel
- **MCPs**: memory, web pages, Tailscale, Playwright and the ones you add
- **Neurix**: how much a text costs in each model and what runs on your PC
- **Remote terminal** (optional), unlocked by a password generated on the PC itself
- **PC panel**: a tray icon to connect the phone with a QR code, see the devices and unlock the terminal in one click

</td>
</tr>
</table>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## What it is for

Your PC stays on doing important things while you are away from it. Paradgma lets you **see and act from your phone**:

| Situation | With Paradgma |
|---|---|
| You left home and forgot the PC on | Lock it, put it to sleep or shut it down from your phone |
| A download, a render or an AI training run is going | Follow CPU, memory and temperature from anywhere |
| The computer got slow or a program froze | See what is heavy and close the program with one tap |
| You need to check something on the PC screen | See the screen live, view-only, with no risk of a wrong click |
| You are on the couch and want to open something on the PC | Ask the AI or open the program from the list |
| You left an AI agent coding | See whether Claude Code is still working and carry on the chat |
| You want several agents to do a job in steps | Build the plan in Ant mode and follow each task |

All of that **without opening router ports** and **without making the PC visible on the internet**.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Who it is for

- **Students and developers** who leave builds, tests, downloads or training runs going on the PC.
- **People who use AI agents** (Claude Code, Codex, Ollama) and want to follow their work away from the desk.
- **Gamers and content creators** who want to shut the PC down after a download or a render.
- **People who use their PC as a home server** and need a quick view of what is going on.
- **Privacy-minded people** who do not want their computer exposed to the internet.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## How it works

<p align="center">
  <img src="docs/assets/readme/how-it-works-en.svg" width="100%" alt="Phone, private network (Tailscale or your own VPS) and PC">
</p>

1. **Install it on the PC.** Download the installer and open Paradgma: it lives in the tray icon, next to the clock.
2. **Connect your phone** to your private Tailscale network and open the PC's address in the browser. Paradgma runs in the browser: on the phone, only the Tailscale app is needed.
3. **Pair once** by pointing the phone camera at the panel's QR code (or typing the 8-letter code), like a two-step verification code.
4. **Done:** at home, at work or on mobile data, the phone becomes the computer's remote control.

Rather not depend on Tailscale? You can use [your own VPS](docs/en/vps.md), with WireGuard, Caddy and phone alerts through ntfy. Tailscale is still the default and the simplest way.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Security first

A program that controls your computer has to be trustworthy. That is why Paradgma was designed this way from day one:

- **The PC is not exposed to the internet.** Only your devices, on your private network, can reach the PC, always over HTTPS.
- **Paired devices only.** Each phone joins once, with a code that lasts 5 minutes and works only once.
- **The AI does not act on its own.** It only uses predefined actions checked by the code, and sensitive actions ask for your confirmation on the phone.
- **Protected against AI tricks.** Program names and web pages are treated as data, never as orders.
- **Never silent.** When the PC's screen or terminal is being used remotely, the PC shows a warning.
- **Screen, shutdown and agents ask for one more code.** It is generated on the PC and lasts 24 hours; only the main phone, chosen by you, skips it.
- **Terminal only with authorization.** It is disabled by default and every access needs a password generated on the PC itself.

Want the details? See the [full security model](docs/en/security.md).

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Tech stack

Everything runs on your PC: a Python server serves the phone app and the API at the same address, and Tailscale carries that address, over HTTPS, only to your devices. A VPS of yours, with WireGuard, Caddy and ntfy, can take its place.

<p align="center">
  <img src="docs/assets/readme/stack-en.svg" width="100%" alt="Tech stack: Python, FastAPI, SQLite or PostgreSQL, pywinpty, uv, Next.js, React, TypeScript, Tailwind CSS, xterm.js, Tailscale, OpenAI, Anthropic, WireGuard, Caddy, ntfy, LangChain, LangGraph and MCP">
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Screens

<table>
<tr>
  <td align="center" width="25%"><img src="docs/assets/telas/01-inicio.webp" width="180" alt="Home"><br><sub>Home</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/02-metricas.webp" width="180" alt="Metrics"><br><sub>PC health and AI analysis</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/03-processos.webp" width="180" alt="Processes"><br><sub>What is running</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/04-parar.webp" width="180" alt="Confirmation"><br><sub>Confirm before closing</sub></td>
</tr>
<tr>
  <td align="center"><img src="docs/assets/telas/05-programas.webp" width="180" alt="Programs"><br><sub>Installed programs</sub></td>
  <td align="center"><img src="docs/assets/telas/06-ferramentas.webp" width="180" alt="Tools"><br><sub>Quick controls</sub></td>
  <td align="center"><img src="docs/assets/telas/08-ver-tela.webp" width="180" alt="View screen"><br><sub>View the screen + chat</sub></td>
  <td align="center"><img src="docs/assets/telas/14-terminal.webp" width="180" alt="Remote terminal"><br><sub>Remote terminal</sub></td>
</tr>
<tr>
  <td align="center"><img src="docs/assets/telas/09-conversa.webp" width="180" alt="Mini chat"><br><sub>Ask the AI</sub></td>
  <td align="center"><img src="docs/assets/telas/10-integracoes.webp" width="180" alt="Integrations"><br><sub>AI integrations</sub></td>
  <td align="center"><img src="docs/assets/telas/19-neurix.webp" width="180" alt="Neurix"><br><sub>Neurix: model costs</sub></td>
  <td align="center"><img src="docs/assets/telas/17-mcp.webp" width="180" alt="MCPs"><br><sub>MCPs for the agents</sub></td>
</tr>
<tr>
  <td align="center"><img src="docs/assets/telas/15-ant-formulario.webp" width="180" alt="Ant mode form"><br><sub>Ant mode: the plan</sub></td>
  <td align="center"><img src="docs/assets/telas/16-ant-painel.webp" width="180" alt="Ant mode live panel"><br><sub>Ant mode: live panel</sub></td>
  <td align="center"><img src="docs/assets/telas/11-ajustes.webp" width="180" alt="Settings"><br><sub>Settings and themes</sub></td>
  <td align="center"><img src="docs/assets/telas/12-tema-grafite.webp" width="180" alt="Graphite theme"><br><sub>Grafite (graphite) theme</sub></td>
</tr>
</table>

**The panel on the PC**, opened from the tray icon:

<p align="center"><img src="docs/assets/telas/18-painel-pc.webp" width="760" alt="Paradgma panel on the PC, with the state of the server, address, devices, AI and terminal"></p>

<sub>Screenshots from demo mode, with sample data. The interface is also available in English and Spanish, in Ajustes › Idioma.</sub>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Get started

You need a **Windows 10 or 11 PC**, a **smartphone** and a free **[Tailscale](https://tailscale.com)** account (or [your own VPS](docs/en/vps.md)). The AI works with **OpenAI** or **Anthropic**.

Download the **installer** (or the portable version) from the **[releases page](https://github.com/Aspael/ParadgmaControll/releases/latest)**, open Paradgma and follow **Conectar celular** (Connect phone) in the panel.

> [!NOTE]
> **New in 0.5:** [Android app](docs/en/android-app.md) in three languages, approving tasks from the notification, sharing with Paradgma and a wall board. See [everything that changed](CHANGELOG.en.md).

<p>
  <a href="https://github.com/Aspael/ParadgmaControll/releases/latest"><b>Download for Windows</b></a> ·
  <a href="docs/en/installation.md"><b>Installation guide</b></a> ·
  <a href="docs/en/features.md"><b>Features in detail</b></a> ·
  <a href="docs/en/README.md"><b>All the documentation</b></a>
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Documentation

| | |
|---|---|
| [Installation and use](docs/en/installation.md) | Requirements, installation, main commands and basic configuration |
| [Features](docs/en/features.md) | What each screen does, in detail |
| [AI chat](docs/en/ai-chat.md) | Edit files from the phone, permissions and revert |
| [Ant mode](docs/en/ant-mode.md) | A plan with an orchestrator, workers, tasks and a budget |
| [Database](docs/en/database.md) | SQLite by default, or Postgres |
| [Power on](docs/en/power-on.md) | What your own device needs to do to turn the PC on |
| [Tailscale](docs/en/tailscale.md) | Phone access from anywhere, step by step |
| [Your own VPS](docs/en/vps.md) | Alternative to Tailscale with WireGuard, Caddy and ntfy |
| [Commands](docs/en/commands.md) | Every `paradgma` command |
| [Configuration](docs/en/configuration.md) | Every `api/config.toml` option |
| [Security](docs/en/security.md) | Threat model, defenses and checklist |
| [Architecture](docs/en/architecture.md) | How the code is organized |
| [What's new](CHANGELOG.en.md) | What changed in each version |
| [MVP](docs/en/mvp.md) and [Idea](docs/en/idea.md) | The first version and the full product vision |
