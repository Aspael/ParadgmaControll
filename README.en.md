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
without exposing anything to the internet.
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
- **Follow AI agents** such as Claude Code and OpenCode running on the PC
- **Remote terminal** (optional), unlocked by a password generated on the PC itself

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
| You left an AI agent coding | See whether Claude Code or OpenCode is still working |

All of that **without opening router ports** and **without making the PC visible on the internet**.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Who it is for

- **Students and developers** who leave builds, tests, downloads or training runs going on the PC.
- **People who use AI agents** (Claude Code, OpenCode, LangGraph) and want to follow their work away from the desk.
- **Gamers and content creators** who want to shut the PC down after a download or a render.
- **People who use their PC as a home server** and need a quick view of what is going on.
- **Privacy-minded people** who do not want their computer exposed to the internet.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## How it works

<p align="center">
  <img src="docs/assets/readme/how-it-works-en.svg" width="100%" alt="Phone, private Tailscale network and PC">
</p>

1. **Install it on the PC.** Paradgma runs on your Windows computer.
2. **Connect your phone** to your private Tailscale network and open the PC's address in the browser. Paradgma runs in the browser: on the phone, only the Tailscale app is needed.
3. **Pair once** by typing an 8-letter code shown on the PC, like a two-step verification code.
4. **Done:** at home, at work or on mobile data, the phone becomes the computer's remote control.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Security first

A program that controls your computer has to be trustworthy. That is why Paradgma was designed this way from day one:

- **Nothing exposed to the internet.** Only your devices, on your private network, can reach the PC, always over HTTPS.
- **Paired devices only.** Each phone joins once, with a code that lasts 5 minutes and works only once.
- **The AI does not act on its own.** It only uses predefined actions checked by the code, and sensitive actions ask for your confirmation on the phone.
- **Protected against AI tricks.** Program names and web pages are treated as data, never as orders.
- **Never silent.** When the PC's screen or terminal is being used remotely, the PC shows a warning.
- **Terminal only with authorization.** It is disabled by default and every access needs a password generated on the PC itself.

Want the details? See the [full security model](docs/en/security.md).

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Tech stack

Everything runs on your PC: a Python server serves the phone app and the API at the same address, and Tailscale carries that address, over HTTPS, only to your devices.

<p align="center">
  <img src="docs/assets/readme/stack-en.svg" width="100%" alt="Tech stack: Python, FastAPI, SQLite, pywinpty, uv, Next.js, React, TypeScript, Tailwind CSS, xterm.js, Tailscale, OpenAI and Anthropic">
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
  <td align="center"><img src="docs/assets/telas/10-agentes.webp" width="180" alt="Agents"><br><sub>AI agents on the PC</sub></td>
  <td align="center"><img src="docs/assets/telas/11-ajustes.webp" width="180" alt="Settings"><br><sub>Settings and themes</sub></td>
  <td align="center"><img src="docs/assets/telas/12-tema-carmesim.webp" width="180" alt="Crimson theme"><br><sub>Carmesim (crimson) theme</sub></td>
</tr>
</table>

<sub>Demo-mode screens with simulated data; the interface is in Portuguese. There is also a pure-black AMOLED theme for OLED screens.</sub>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Where we are going

| Version | What is coming |
|---|---|
| **v0.1** (MVP, in development) | PC health, programs, quick controls, screen view, remote terminal and simple AI requests |
| **v0.2** | Organizing files, sending files to the phone, restarting the PC and more AI providers |
| **v0.3** | Several agents working together on long tasks, and live monitoring |
| **v0.4** | PC memory, workspaces and integration with Claude Code, OpenCode and MCP |
| **v0.5** | Linux and macOS |

The full vision is in [Idea](docs/en/idea.md).

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Get started

You need a **Windows 10 or 11 PC**, a **smartphone** and a free **[Tailscale](https://tailscale.com)** account. The AI works with **OpenAI** or **Anthropic**.

<p>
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
| [Tailscale](docs/en/tailscale.md) | Phone access from anywhere, step by step |
| [Commands](docs/en/commands.md) | Every `paradgma` command |
| [Configuration](docs/en/configuration.md) | Every `api/config.toml` option |
| [Security](docs/en/security.md) | Threat model, defenses and checklist |
| [Architecture](docs/en/architecture.md) | How the code is organized |
| [MVP](docs/en/mvp.md) and [Idea](docs/en/idea.md) | The first version and the full product vision |
