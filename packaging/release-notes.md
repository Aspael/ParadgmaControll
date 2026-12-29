## Novidades da 0.5.1

- **Entrar com endereço da VPS:** opção na tela inicial do app Android para quem usa a VPS própria.
- **Idioma no app Android:** português, inglês e espanhol, com bandeiras, no fim da tela inicial. Vale também para o Paradgma que abre depois de conectar.

A [0.5.0](https://github.com/Aspael/ParadgmaControll/releases/tag/v0.5.0) trouxe o app Android, Aprovar e Negar na notificação, Compartilhar › Paradgma e o quadro de parede. O app ainda foi pouco testado em celulares: se algo falhar, abra uma [issue](https://github.com/Aspael/ParadgmaControll/issues).

Veja a [lista completa](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/CHANGELOG.md).

Instale por cima: aparelhos e configurações continuam salvos. Quem está na 0.1.0 ou na 0.2.0 não recebe aviso e precisa baixar manualmente.

## Arquivos

- **Paradgma-0.5.1-setup.exe**: instalador (recomendado). Instala só para o seu usuário, sem pedir administrador.
- **Paradgma-0.5.1-portable.zip**: versão portátil. Extraia e abra `Paradgma.exe`.
- **Paradgma-0.5.1.apk**: app para Android 8 ou mais novo, com o Chrome ([guia](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/docs/pt/app-android.md)). Precisa do Paradgma no PC.
- **Paradgma-0.5.1-vps.zip**: só para quem vai usar a VPS própria. Vai para o servidor, não para o PC ([guia](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/docs/pt/vps.md)).

### Como usar

1. Abra o Paradgma. Ele fica no ícone da bandeja, perto do relógio, com o servidor rodando.
2. Instale o [Tailscale](https://tailscale.com/download) no PC e no celular (mesma conta), ou siga o [guia da VPS própria](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/docs/pt/vps.md).
3. No painel, clique em **Conectar celular** e aponte a câmera do celular para o QR Code.

Requisitos: Windows 10 ou 11 (64 bits) com o WebView2, que já vem no Windows 11. O instalador não é assinado, então o Windows pode mostrar um aviso ao abrir. Confira os arquivos com o `SHA256SUMS.txt`.

---

**English:** new in 0.5.1: the [Android app](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/docs/en/android-app.md) has an option to use your own VPS address and a language picker with flags (Portuguese, English and Spanish) on its first screen. The Android app has had little testing on phones. See the [full changelog](https://github.com/Aspael/ParadgmaControll/blob/v0.5.1/CHANGELOG.en.md). Download the setup (recommended) or the portable zip and install over the old version. The `.apk` file is for the phone, and the `vps.zip` file is only for the VPS.
