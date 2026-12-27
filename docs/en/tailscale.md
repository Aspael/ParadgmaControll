# Tailscale — access from your smartphone

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/tailscale.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

A guide to making Paradgma reachable from your phone, from anywhere, over HTTPS and **without opening ports** on your router.

## How it works

```text
  SMARTPHONE (client)
  browser + Tailscale app turned on
  opens https://meu-pc.tailXXXX.ts.net
          │
          │  tailnet: encrypted private network (WireGuard)
          │  only devices on YOUR account can join
          ▼
  PC (server)
  ├── Tailscale   port 443, HTTPS (tailscale serve)
  │       │  forwards to
  │       ▼
  └── Paradgma   127.0.0.1:8000  (API + app)
                         listens only on the PC itself
```

- The **PC is the server**: Paradgma runs on it and listens only on `127.0.0.1:8000`. No other device can reach that port directly.
- **Tailscale** creates a private network (tailnet) between your devices. `tailscale serve` receives the HTTPS connections that arrive through the tailnet and forwards them to `127.0.0.1:8000`.
- The **smartphone is the client**: with Tailscale turned on, it opens `https://<pc-name>.<tailnet>.ts.net` in the browser. Only devices on **your** tailnet can get there.
- The HTTPS certificate is issued automatically by Tailscale (Let's Encrypt). It is required because the session cookie is `Secure`.

## Step by step

### 1. Install Tailscale on the PC

```powershell
winget install --id Tailscale.Tailscale
```

Or download it from https://tailscale.com/download. Then log in (opens the browser):

```powershell
tailscale up
```

> This is **Tailscale's own** `tailscale up` (it connects the PC to the tailnet). Don't confuse it with `paradgma tailscale up` from step 5.

### 2. Install Tailscale on the smartphone

- Android: Google Play → **Tailscale**
- iPhone: App Store → **Tailscale**

Sign in with the **same account** used on the PC and turn on the app's VPN.

### 3. Enable MagicDNS and HTTPS on the tailnet (once)

In the admin console at https://login.tailscale.com/admin/dns:

1. **MagicDNS** → *Enable* (gives the PC a name, such as `meu-pc.tailXXXX.ts.net`).
2. **HTTPS Certificates** → *Enable*.

Without step 2, `tailscale serve` cannot offer HTTPS.

### 4. Start Paradgma on the PC

```powershell
paradgma start
```

It builds the app (the first time) and brings everything up at `http://127.0.0.1:8000`. The `paradgma` command is installed once with `uv tool install --editable .` in the `api/` folder ([commands](commands.md)). On startup, it shows whether Tailscale is ready and what is missing.

### 5. Publish on the tailnet (once)

In another terminal:

```powershell
paradgma tailscale up
```

Under the hood, this runs `tailscale serve --bg --yes http://127.0.0.1:8000`. The publication **stays in effect** after the PC restarts; you don't need to repeat it.

### 6. Open it on the smartphone

With Tailscale turned on on the phone, open the address shown in step 5:

```text
https://meu-pc.tailXXXX.ts.net
```

Tip: in the phone's browser, use **Add to Home Screen** to open it like an app.

### Addresses that work

`meu-pc` and `tailXXXX` are examples: `paradgma tailscale status` shows the address of **your** PC. It comes from Tailscale and differs from person to person; there is nothing to set in any file.

| Address typed | What happens |
|---|---|
| `https://meu-pc.tailXXXX.ts.net` | Opens the app (main address, with a valid HTTPS certificate) |
| `http://meu-pc.tailXXXX.ts.net` | Redirects to the `https://` address above |
| `http://meu-pc` (MagicDNS short name) | Redirects to the full `https://` address |

The app needs HTTPS: without it the browser does not keep the paired device's session. That is why `http://` only redirects and never serves the app.

The redirect uses the PC's **port 80**. If another program already holds that port on every network (Windows IIS, XAMPP, Apache, nginx…), that program answers on `http://` and Paradgma cannot take the port. `paradgma tailscale status` and `paradgma start` warn when this happens and show the server's name. Pick one option:

- **Always use `https://`.** Works without changing anything on the PC.
- **Free port 80** by turning the other server off, if you don't use it, and run `paradgma tailscale up` again. For IIS, in PowerShell **as administrator**:

  ```powershell
  Stop-Service W3SVC; Set-Service W3SVC -StartupType Disabled
  ```

  To turn it back on later: `Set-Service W3SVC -StartupType Automatic; Start-Service W3SVC`.

## Commands

### Paradgma

| Command | What it does |
|---|---|
| `paradgma tailscale status` | Says whether it is ready and, if not, what is missing |
| `paradgma tailscale up` | Publishes `127.0.0.1:8000` over HTTPS on the tailnet (plus `http://`, which redirects to `https://`) |
| `paradgma tailscale down` | Removes the publication (only if it is Paradgma's) |

### Tailscale

| Command | What it does |
|---|---|
| `tailscale up` | Connects the PC to the tailnet (login) |
| `tailscale down` | Disconnects the PC from the tailnet |
| `tailscale status` | Lists the tailnet's devices and whether they are online |
| `tailscale ip -4` | The PC's IP on the tailnet (100.x.x.x) |
| `tailscale serve status` | Shows what is published |
| `tailscale serve --bg 8000` | Publishes port 8000 (part of what `paradgma tailscale up` does) |
| `tailscale serve --https=443 off` | Removes the publication on port 443 |
| `tailscale ping <device>` | Tests the connection to the phone |
| `tailscale netcheck` | Network diagnostics |

## Common problems

| Symptom | Likely cause | Fix |
|---|---|---|
| "Certificados HTTPS desativados na tailnet" (HTTPS certificates disabled on the tailnet) | HTTPS Certificates turned off in the admin console | Step 3 |
| The page doesn't open on the phone | Tailscale turned off on the phone, or a different account | Turn on the VPN in the Tailscale app, with the same account as the PC |
| First access takes a few seconds | The certificate is being issued | Wait and reload |
| "A porta 443 do Tailscale já publica …" (Tailscale port 443 already publishes …) | Another service is already using `tailscale serve` | Remove it with `tailscale serve --https=443 off` if you don't need it |
| Error 400 "Invalid host header" | Access through an address that is not allowed | Use the `*.ts.net` address or `127.0.0.1` |
| Error **502** or blank page at the `*.ts.net` address | Tailscale is ready, but Paradgma is not running on the PC (nothing on port 8000) | Run `paradgma start` and leave the terminal open |
| With `http://` another site shows up (IIS, XAMPP, Apache… page) instead of the app | Another server on the PC holds port 80 on every network | Use `https://` or free port 80: see [Addresses that work](#addresses-that-work) |
| Error 400 when opening `http://meu-pc` (short name) | The server runs an older version or port 80 was not published | Update, restart `paradgma start` and run `paradgma tailscale up` |
| You land on the pairing screen | Device not paired yet or session expired | Run `paradgma generate` on the PC and enter the code |
| The PC disappears from the tailnet | PC asleep or turned off | Turn on/wake the PC (Wake-on-LAN comes later) |

## FAQ

### Why Tailscale? Comparison with the alternatives

The number of computers is **not** what decides it: Tailscale also connects several computers (the free personal plan allows 6 users and unlimited devices), and Cloudflare Tunnel also works for a single PC. What decides it, for a program that **controls the computer**, are these criteria:

| Criterion | Why it matters for Paradgma |
|---|---|
| **1. Nothing exposed on the internet** | A public address becomes a target for scans and login attempts. Ideally, only your devices can even reach the PC. |
| **2. Nobody in the middle can read the traffic** | Requests, screenshots and the session cookie go through it. |
| **3. Valid HTTPS without your own domain** | The session cookie is `Secure`: without a certificate the phone accepts, login doesn't work. A self-signed certificate causes a browser error. |
| **4. Works on mobile data and behind CGNAT** | Most mobile carriers and many home ISPs don't give you a public IP. |
| **5. Free for personal use and easy for beginners** | The project is open source and meant for home use. |

| Tool | 1. Private | 2. End-to-end | 3. HTTPS without a domain | 4. CGNAT | 5. Free / easy | Verdict |
|---|---|---|---|---|---|---|
| **Tailscale** (`tailscale serve`) | ✅ only your tailnet | ✅ WireGuard | ✅ automatic `*.ts.net` certificate | ✅ | ✅ 6 users, unlimited devices (non-commercial use) / phone app | **Chosen** |
| **NetBird** | ✅ | ✅ WireGuard | ❌ private IP only; HTTPS is up to you | ✅ | ✅ 5 users and 100 machines in the cloud; can be self-hosted | Good open source alternative |
| **Headscale** + Tailscale apps | ✅ | ✅ WireGuard | ❌ no `serve` with automatic certificate | ✅ | ⚠️ free, but requires your own public, always-on server | For those who don't want to depend on the Tailscale company |
| **ZeroTier** | ✅ | ✅ | ❌ private IP only | ✅ | ⚠️ free only up to 10 devices | Works, but no ready-made HTTPS |
| **Plain WireGuard** | ✅ | ✅ | ❌ | ❌ requires a public IP or an open port on the router | ⚠️ manual key setup | Hard for beginners |
| **[Your own VPS](vps.md)** (WireGuard + Caddy) | ✅ | ⚠️ HTTPS ends at your VPS | ❌ needs your own domain | ✅ | ❌ you pay for the VPS and the domain / more steps | **Ready-made alternative** in the project |
| **Cloudflare Tunnel** (public address) | ❌ public address; restricting it requires setting up Cloudflare Access | ❌ HTTPS terminates at Cloudflare, which sees the traffic | ⚠️ automatic HTTPS, but **requires your own domain** on Cloudflare | ✅ | ✅ Access free up to 50 users / more steps (domain, DNS, `cloudflared`, rules) | Built to **publish** services |
| **Cloudflare Tunnel + WARP** (private network) | ✅ | ❌ goes through Cloudflare | ❌ | ✅ | ⚠️ Zero Trust, more complex to set up | Possible, but complex |
| **ngrok** | ❌ public | ❌ goes through ngrok | ✅ `ngrok-free.app` domain | ✅ | ⚠️ warning page before the site and traffic limits on the free plan | Built for demos |
| **Open port on the router** | ❌ | — | ❌ | ❌ | — | **Forbidden** by the project |
| **Local network only** (`lan` mode) | ✅ only your Wi-Fi | ✅ | ❌ needs your own certificate | — | ✅ | Only at home |

**Conclusion:** Tailscale is the only option that meets all five criteria at once. The deciding factor is `tailscale serve`, which provides **valid HTTPS without a domain**, inside a network **that only your devices can reach**. Cloudflare Tunnel is great for **publishing** a website or service on the internet (for customers, a team or the public), but here that would be a risk: the PC would get a public address, and Cloudflare would see the traffic.

The server code does not depend on Tailscale. It only listens on `127.0.0.1`, so other options work without changing the architecture. One is ready to use: [your own VPS](vps.md).

<sub>Plan limits checked in December 2026; they may change. Sources: [Tailscale](https://tailscale.com/pricing), [NetBird](https://docs.netbird.io/manage/settings/plans-and-billing), [ZeroTier](https://www.zerotier.com/pricing), [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/setup), [ngrok](https://ngrok.com/docs/pricing-limits/free-plan-limits).</sub>

### Do I need to keep Tailscale on on my phone all the time?

Only while you are using Paradgma. Without the Tailscale VPN turned on, the `*.ts.net` address won't open.

### Does it work away from home, on mobile data?

Yes. The tailnet works on any network; the PC just needs to be on, connected to the internet and running Paradgma.

### Can I use it on my laptop too?

Yes. Install Tailscale on the laptop with the same account and open the same address in the browser. Each device does its own pairing.

## Security

- **Never use `tailscale funnel`**: it publishes the service on the **open internet**. Paradgma must stay on the tailnet only (`tailscale serve`).
- Don't set up port forwarding on the router.
- The server still listens only on `127.0.0.1`; Tailscale is what handles the network.
- Even inside the tailnet, access requires **pairing** the device (see [security.md](security.md#2-authentication-and-sessions)).
- To restrict it further, Tailscale ACLs (https://login.tailscale.com/admin/acls) can open the PC's port 443 to your phone only.

More details about the network: [security.md](security.md#1-network). Alternative without Tailscale (local network only): [idea.md](idea.md#2-local-network--without-tailscale).
