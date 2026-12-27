# Your own VPS: an alternative to Tailscale

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/vps.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

[Tailscale](tailscale.md) is still the default and the easiest path. Use this guide if you would rather not depend on it and have, or want, a server of your own.

| | Tailscale | Your own VPS |
|---|---|---|
| Cost | Free for personal use | The VPS and the domain |
| Setup | A few minutes | Longer, once |
| Who runs the server | The Tailscale company | You, including updates |
| Phone notifications (ntfy) | With a separate ntfy | Included |

## How it works

```text
phone ──WireGuard──► VPS ──WireGuard──► PC
                     ├── Caddy      HTTPS, only for devices on the VPN
                     └── ntfy       phone notifications, with a password
```

- The PC and the phone connect to the VPS. **No port is opened on the router**, and it works on mobile data and behind CGNAT.
- Paradgma keeps listening on `127.0.0.1`. In `vps` mode it also answers on the PC's VPN address, and only accepts requests coming from the VPS.
- Only Paradgma goes through the VPN. The rest of the phone's internet takes its normal path, but website names are looked up through the VPS while WireGuard is on.

## What you need

- A Linux VPS with a public IP and [Docker with Compose](https://docs.docker.com/engine/install/). The smallest one from any provider is enough.
- A domain with two DNS **A** records pointing to the VPS address, such as `paradgma.example.com` and `ntfy.example.com`. If you use Cloudflare's proxy, turn it off for both.
- These ports open in the provider's firewall: `80/tcp`, `443/tcp` and `51820/udp`.

## Step by step

### 1. Start the VPS

Download `Paradgma-<version>-vps.zip` from the [releases page](https://github.com/Aspael/ParadgmaControll/releases/latest) and extract it. It creates the `paradgma` folder, the same as `vps/` in the source code. Copy it to the server and log in:

```bash
scp -r paradgma user@203.0.113.10:~/paradgma
ssh user@203.0.113.10
```

On the VPS:

```bash
cd ~/paradgma
cp .env.example .env
nano .env                 # IP, the two domains and a name for each phone (CELULARES)
docker compose up -d
```

The WireGuard keys are created on the VPS itself, in the `wireguard/` folder. Anyone with that folder can join your VPN: do not share it.

### 2. Connect the PC

Install WireGuard on Windows:

```powershell
winget install --id WireGuard.WireGuard
```

On the VPS, show the PC's configuration:

```bash
docker compose exec wireguard cat /config/peer_pc/peer_pc.conf
```

In WireGuard for Windows, use **Add Tunnel › Add empty tunnel**, delete what is there, paste the configuration, name it `paradgma` and click **Activate**. It turns on again by itself with Windows.

Allow the VPS through the Windows firewall, in PowerShell **as administrator**:

```powershell
New-NetFirewallRule -DisplayName "Paradgma (VPS)" -Direction Inbound -Action Allow -Protocol TCP -LocalAddress 10.13.13.2 -LocalPort 8000 -RemoteAddress 10.13.13.1
```

### 3. Change Paradgma's mode

In the PC panel, under **Servidor › Conexão** (server › connection), choose **VPS própria** (your own VPS), fill in the address, such as `https://paradgma.example.com`, save and click **Reiniciar agora** (restart now).

<p align="center"><img src="../assets/telas/20-conexao.webp" width="700" alt="PC panel with your own VPS chosen"></p>

If you prefer the file, in `config.toml` ([where it is](configuration.md)):

```toml
[network]
mode = "vps"
public_url = "https://paradgma.example.com"
```

Restart Paradgma. To check, look at the address under **Servidor** or use the command:

```powershell
paradgma vps status
```

The command takes the same path as the phone and says what is missing.

### 4. Connect the phone

1. Install the **WireGuard** app (Google Play or App Store).
2. On the VPS, show the QR code: `docker compose exec wireguard /app/show-peer celular`
3. In the app, tap **+**, choose to scan the QR code and turn the tunnel on.
4. Open `https://paradgma.example.com` and pair the device.

A phone keeps only one VPN at a time: with WireGuard on, its Tailscale is off.

## Notifications with ntfy

Paradgma notifies you when an Ant mode task is waiting for approval, when a plan finishes or stops, and when a new device is paired. Notifications arrive even with the VPN off, and also work for Tailscale users.

On the VPS, create the phone's user (read only) and the PC's user (write only). Each `user add` asks for a password:

```bash
docker compose exec ntfy ntfy user add celular
docker compose exec ntfy ntfy access celular paradgma read-only
docker compose exec ntfy ntfy user add pc
docker compose exec ntfy ntfy access pc paradgma write-only
docker compose exec ntfy ntfy token add pc
```

In the PC panel, under **Servidor › Avisos no celular** (phone alerts), fill in the address `https://ntfy.example.com/paradgma`, paste the token shown by the last command and save.

If you prefer doing it by hand, in the terminal and in `config.toml`:

```powershell
setx PARADGMA_NTFY_TOKEN "tk_..."
```

```toml
[ntfy]
url = "https://ntfy.example.com/paradgma"
```

On the phone, install the **ntfy** app, add the server `https://ntfy.example.com` with the user `celular` and subscribe to the topic `paradgma`. Restart Paradgma and test with the **Enviar aviso de teste** (send a test alert) button or, in a new terminal, with `paradgma ntfy test`.

A notification carries the plan or device name, never the content of the tasks.

## Day to day

In the VPS folder:

| What to do | How |
|---|---|
| Add a phone | Add its name to `CELULARES` in `.env` and run `docker compose up -d --force-recreate` |
| Remove a lost phone | Remove its name from `CELULARES`, run the same command and remove the device in the PC panel |
| Update | Change the versions in `docker-compose.yml` and run `docker compose up -d` |
| See the logs | `docker compose logs --tail 50` |
| Turn off | `docker compose down` |

To go back to Tailscale, choose it under **Servidor › Conexão** or set `mode = "tailscale"` and `public_url = ""` in `config.toml` and restart Paradgma. Nothing of Tailscale is removed, so it comes back as it was.

## Common problems

| Symptom | What to check |
|---|---|
| `paradgma vps status` says the VPS did not answer | `docker compose ps` on the VPS and port `51820/udp` in the provider's firewall |
| It says a valid certificate is missing | The DNS A records and ports `80` and `443`. See `docker compose logs caddy` |
| It says the VPS cannot reach Paradgma | Is the server running? Was the firewall rule created? If Windows asked before and you refused, delete the blocking rule for Paradgma or Python under **Windows Firewall › Inbound rules** |
| The status is fine but the phone does not open it | Is the tunnel on? On Android, turn off **Private DNS**: it ignores the VPN's DNS |
| The WireGuard container does not start | The VPS's Linux needs WireGuard in the kernel (Ubuntu 20.04, Debian 11 or newer have it). Some OpenVZ or LXC servers do not allow it |

## Security

- Only the WireGuard port, which does not answer anyone without a key, Caddy and ntfy are on the internet. For the Paradgma address, Caddy drops the connection of anyone outside the VPN.
- VPN devices cannot see each other: a stolen phone cannot reach other ports on the PC. Pairing with Paradgma is still required.
- **The VPS can see the traffic**, because HTTPS ends at Caddy. This does not happen with Tailscale. Someone who breaks into the VPS could reach the pairing screen and capture a device's session: use an SSH key instead of a password and keep Linux up to date.
- The name `paradgma.example.com` is public in certificate logs, but it does not open outside the VPN.
- On iPhone, for instant delivery, ntfy sends a signal through `ntfy.sh`, without the notification's text.
