# Android app (APK)

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/app-android.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

The app opens your PC's Paradgma in full screen, without typing the address every time. It is a **TWA** (*Trusted Web Activity*): the phone's Chrome shows the screens, and everything still comes from your PC. It needs Android 8 or newer, with Chrome.

## Install

On the phone, download the `.apk` file from the [releases page](https://github.com/Aspael/ParadgmaControll/releases/latest) and open it. Android asks you to allow the browser as an install source. Paradgma on the PC must be 0.5.0 or newer to have notifications, sharing and the board.

## Use it

The address can be the Tailscale one or your VPS domain, always with `https`. For the VPS, tap **Use my VPS address**. The VPS IP does not work, because the certificate belongs to the domain. You can save both, but Android only keeps one VPN on at a time.

1. Turn on the VPN on the phone: [Tailscale](tailscale.md) or the WireGuard of [your VPS](vps.md).
2. Open the app and type the address shown in the PC panel, under **Início › Endereço do celular** (Home › Phone address).
3. Tap **Connect**. The app only saves the address if the test passes.
4. On first access, the **Pair this device** screen appears. In the PC panel, click **Conectar celular** (Connect phone) and type the code.

Saved computers stay on the app's first screen, with **Connect** and **Remove**. **+ Add computer** adds another one. Removing only takes it off the list: to cut the phone's access, also remove it under **Aparelhos** (Devices) in the PC panel.

Pairing is kept in Chrome. If the phone's Chrome was already paired, the app goes straight in. Clearing Chrome's data undoes the pairing.

### Language

The flags at the bottom of the first screen switch the app between Portuguese, English and Spanish. If you do not choose, it follows the phone's language.

The choice also applies to the Paradgma that opens after connecting, if the PC has 0.5.1 or newer. If you change the language there, in **Settings › Language**, it stays that way until you pick another flag.

## Scan the QR code

In the PC panel, click **Connect phone**. In the app, tap **Scan the panel's QR code** and point. It fills in the address, tests it, saves it and opens pairing with the code already typed. The scanner belongs to Google Play Services, so the app does not ask for camera access. The first time, it may take a minute to download.

## Notifications with Approve and Deny

1. Open **Settings › Notifications**, turn on **Phone notifications** and accept the permission.
2. Tap **Send a test notification**.

You are notified when an Ant mode task asks for approval, with **Approve** and **Deny** in the notification itself, when a plan ends or stops, and when another device is paired. Plan notifications only go to devices allowed to use Ant mode.

- **App open:** the notice arrives live over the VPN (SSE) and shows at the top of the screen.
- **App closed:** it arrives by push, through Google Play Services. The PC and the phone both need internet.
- **Approve or deny** talks straight to the PC, so the VPN must be on. If it is not, the notification comes back saying it failed, with the buttons.

Notifications may show under the name **Chrome**, with the same buttons. To have them under Paradgma:

- **Tailscale:** open **Android Settings › Apps › Paradgma › Open by default** and add the PC's address. Android does not do this by itself because the address is inside your VPN.
- **Your own VPS:** the published APK does not know your domain, so it is not listed on that screen. [Build an APK with it](#apk-with-your-vps-domain) and follow the same path.

## Share with Paradgma

In any app, tap **Share › Paradgma**: a WhatsApp message, a PDF from Drive, a photo of a whiteboard. With one saved computer the app goes straight there; with more, you choose.

On the **New task** screen, say what to do and choose a new plan or one that is stopped. **Just save** leaves it for later, and **Save and start** begins right away. Files (up to 25 MB each) go to the plan's `recebidos/` folder. Reading photos and PDFs depends on the AI you choose.

## Wall board

The columns button at the top opens the board at `/board`, to leave on a tablet or monitor. It has 5 rows (free, running, waiting for approval, blocked and done), with **Approve** and **Reject** on the card. It follows the running plan and keeps the screen on. Tap the full screen button to hide everything else.

Android's battery saver may turn the screen off anyway. The corner of the board shows whether it is being kept on.

## Update the app

When it opens, the app checks the latest release on GitHub. If there is a newer APK, **Download and install** shows up. The file is only accepted if its SHA-256 matches the one GitHub reports, and Android refuses an APK signed with another key. The first time, it asks you to allow Paradgma as an install source.

The PC is updated separately: **Settings** tells you when there is a new version, and you install it on the computer.

## The connection test

Before saving, and on every **Connect**, the app sends `GET /api/health` to the address and checks the certificate.

| Message | Meaning |
|---|---|
| VPN is off | It could not reach the PC and no VPN is on |
| The computer did not respond | The VPN is on, but the PC is off or offline, or the address is wrong |
| Invalid certificate | HTTPS is not trusted: expired, for another address or not issued |
| Paradgma is stopped on the PC | The address responded, but the Paradgma server is stopped |
| Not Paradgma | Another site or program responded at that address |

## The address bar shows up

Chrome only hides the bar after reading `https://<your address>/.well-known/assetlinks.json`, served by Paradgma on the PC. If it shows up, the PC runs an older Paradgma without that file, or the APK was signed with another key. Everything else works the same.

## Code

Everything in `android/` is Kotlin: the app, the tests and the Gradle scripts (`.kts`). The screens use Jetpack Compose. XML is only used where Android requires it: manifest, strings, colors and icons.

| Package | What it does |
|---|---|
| `data` | Address, saved computers, connection test and update lookup |
| `device` | Whatever depends on the phone: opening the TWA, QR code, sharing, installing and VPN |
| `ui` | The screens, the theme and `MainViewModel`, which decides what happens |

`MainViewModel` exposes a `StateFlow` that the screen draws, and sends `MainActivity` only what it has to do: open the page or the installer. Network access goes through the `Network` interface, which the tests replace with a fake one.

## Build

You need JDK 17, the Android SDK (platform 35) and Gradle 8.9 or newer in the 8 series. In the `android/` folder:

```powershell
$env:PARADGMA_KEYSTORE_PROPERTIES = "C:\path\keystore.properties"
gradle testReleaseUnitTest assembleRelease
```

The APK is written to `android/app/build/outputs/apk/release/`. `keystore.properties` holds `storeFile`, `storePassword`, `keyAlias` and `keyPassword`. Without it, the APK is unsigned and does not install.

### APK with your VPS domain

Only needed to have notifications under the Paradgma name. Connecting, pairing and sharing already work with the published APK. Before building, set just the domain:

```powershell
$env:PARADGMA_APP_HOST = "paradgma.example.com"
```

- **Do not publish this APK:** anyone who opens it can read the domain.
- **Key:** it only installs over the published APK if signed with the same key. With another one, uninstall first. Saved addresses are lost, and Chrome shows the address bar again unless you also change the fingerprint.
- **Updates:** **Download and install** brings the published APK, without your domain. To keep it, build again for each version.

### The key

The key **never** goes into Git. If you use your own key, also change the fingerprint in `ANDROID_ASSET_LINKS`, in `api/app/main.py`. If you lose the key, you can no longer update the installed app: keep a copy.
