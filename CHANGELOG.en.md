# What's new in Paradgma

What changed in each version. This list also shows up on the phone, in **Settings › What's new**, and in the PC panel, in **Configuration › What's new**. [Em português](CHANGELOG.md).

## 0.5.1 (2026-12-29)

- **Use my VPS address:** the Android app's first screen has an option for people with their own VPS, with the right example and help.
- **Language in the Android app:** Portuguese, English and Spanish, with flags, at the bottom of the first screen. The choice also applies to the Paradgma that opens after connecting.
- **APK with your domain:** if you build the app yourself, you can include your VPS domain, so notifications show under the Paradgma name.

## 0.5.0 (2026-12-29)

- **Android app (APK):** opens Paradgma in full screen, keeps several computers and tests the connection before saving. If it fails, it says why: VPN off, invalid certificate, PC not responding.
- **QR code in the app:** point at the PC panel, and the address and pairing code are filled in.
- **Approve and Deny in the notification:** Ant mode notices on the phone even with the app closed. Turn them on in **Settings › Notifications**. The VPN must be on to answer.
- **Notices with the app open:** they show at the top of the screen right away.
- **Share › Paradgma:** a message, PDF or photo from another app becomes a task in a plan. Nothing starts until you tap **Save and start**.
- **Wall board:** the plan in 5 rows, to leave on a tablet or monitor, in full screen with the screen always on.
- **Updates:** the Android app downloads the new version and opens the installer, and **Settings** tells you when there is a new version for the PC.
- **Look:** the status bar follows the theme, and screens respect the camera cutout and the edges of the phone.

## 0.4.1 (2026-12-29)

- **Three languages:** the app and the PC panel are now available in Portuguese, English and Spanish. Portuguese is still the default.
- **Choose the language:** on the phone, in **Ajustes › Idioma** (Settings › Language); on the PC, in **Configuração › Este PC** (Configuration › This PC). It applies right away, and each device keeps its own.
- **Dates and numbers:** they follow the chosen language.
- **Markdown plan:** the Ant mode template follows the language, and importing understands all three.
- **Still in Portuguese:** messages that come from the server (errors, alerts, confirmations and ntfy notifications), the tray menu and the chat window on the PC. In Spanish, this list is shown in English.

## 0.4.0 (2026-12-27)

### Connection

- **Your own VPS:** an alternative to Tailscale, with a server of yours (WireGuard, Caddy and ntfy). Tailscale is still the default. The VPS files are in `Paradgma-0.4.0-vps.zip`.
- **Choose the connection:** Tailscale or your own VPS, in the installer and in the PC panel, in **Servidor › Conexão**, without editing files.
- **Phone alerts (ntfy):** when a plan waits for approval, finishes or stops, and when a new device is paired. They also work with Tailscale.

### AI agents

- **Ant mode:** a plan with several agents, working around a shared board. The PC runs one task at a time.
- **Planning:** the orchestrator splits the goal into tasks, or you write your own. You can repeat the plan, set an end time, limit spending and make one agent wait for another.
- **Import Markdown:** an `.md` file fills in the plan form.
- **Live panel:** kanban, agents, events and runs, with the session cost.
- **MCPs:** extra tools for the Ant mode agents: memory in `lessons.md`, web pages, Tailscale, Playwright and the ones you add.

### App and panel

- **New look:** red on actions and indicators, simpler screens and icons everywhere. The Orange theme is gone; Claro (light, the new default) and Grafite (graphite) are in.
- **New installer:** with the look of the app and the connection choice.
- **What's new in the app:** this list, on the phone and in the PC panel.

### Data

- **PostgreSQL:** can replace SQLite, which is still the default and needs no setup.

## 0.3.2 (2026-12-24)

- **New install screens:** they present the features while installing and end with the steps to connect the phone.
- **New uninstall screens:** they explain what is removed and what stays saved.

## 0.3.1 (2026-12-24)

- **Revert:** undo all or some of the files the AI changed in the chat.
- **Full PC access:** a new permission level in the chat, off by default and turned on only at the PC.

## 0.3.0 (2026-12-23)

- **New version notice:** on the panel's home, with a **Baixar** (download) button, and once in the tray.

## 0.2.0 (2026-12-23)

- **Integrations:** chat with Claude Code, Codex, OpenCode and Ollama from the phone, and the Neurix tab.
- **Main phone:** no more code to view the screen, take screenshots, shut down and use the chat.
- **Tools:** scheduled shutdown and **Ligar computador** (power on).
- **New panel:** a **Servidor** (server) menu and explanations behind the **i** button.
- **Fixed:** the CMD window no longer flashes while Paradgma is open.

## 0.1.0 (2026-12-20)

- **First version:** the PC from your phone, with metrics, processes, programs, volume, lock, live screen, screenshots, sleep, shutdown, remote terminal and requests to the AI.
- **Paradgma.exe:** tray icon, PC panel, pairing by QR code, installer and portable version.
