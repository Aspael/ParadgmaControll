# Turning the computer on

When the PC is off, Paradgma is off too. The PC is turned on by **a device of yours** that is always on (Wi-Fi Arduino, ESP32, Raspberry Pi, mini PC) and that the phone reaches over Tailscale. Paradgma stores its address and shows the **Ligar agora** (turn on now) button. The hardware and the device's program are up to you.

## What the device must do

1. **Answer an HTTP address** opened by the browser (`GET`), such as `http://192.168.0.50/ligar`, and then turn the PC on: by Wake-on-LAN or by triggering the power button.
2. **Be reachable over Tailscale**, in one of these ways:
   - Tailscale installed on the device itself (Raspberry Pi, mini PC): `https://ligador.tailXXXX.ts.net/ligar`.
   - Boards that cannot run the official Tailscale (Arduino, ESP32): another device at home running Tailscale advertises the network as a [subnet router](https://tailscale.com/docs/features/subnet-routers), and the phone uses the board's local IP.
3. **Ask for a key**, such as `/ligar?chave=...`. Without one, any device that reaches the address can turn the PC on.

If the device triggers the power button, check first whether the PC is already on, because the press may put it to sleep or shut it down. `GET https://my-pc.tailXXXX.ts.net/api/health` answers without login while Paradgma is open. No answer does not guarantee that the PC is off (Paradgma may be closed).

## In Paradgma

With the PC on, open **Ferramentas › Ligar computador**, enter the address and save. `*.ts.net`, `100.64.0.0/10` and local network IPs are accepted. The **(i)** next to the tool shows these steps with pictures.

You can also set `[wake] url` in [`config.toml`](configuration.md#wake): it replaces the address saved from the app.

Also save the address to the phone's home screen: with the PC off, Paradgma only works if it is already open.

**Wi-Fi:** a PC that is off normally does not wake by Wake-on-LAN without a network cable. In that case, trigger the power button.
