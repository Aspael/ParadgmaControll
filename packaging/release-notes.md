## Novidades da 0.5.0

- **App Android (APK):** o Paradgma em tela cheia no celular, com vários computadores salvos e leitura do **QR Code** do painel.
- **Aprovar e Negar na notificação:** avisos do modo Ant mesmo com o app fechado. Ligue em **Ajustes › Notificações**.
- **Compartilhar › Paradgma:** mensagem, PDF ou foto de outro app vira tarefa em um plano.
- **Quadro de parede:** o plano em 5 linhas para um tablet ou monitor, com a tela sempre acesa.
- **Atualizações:** o app Android baixa a versão nova, e **Ajustes** avisa quando há uma para o PC.

Aprovar pela notificação precisa da VPN ligada. O app Android é novo e ainda foi pouco testado em celulares: se algo falhar, abra uma [issue](https://github.com/Aspael/ParadgmaControll/issues).

Veja a [lista completa](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/CHANGELOG.md).

Instale por cima: aparelhos e configurações continuam salvos. Quem está na 0.1.0 ou na 0.2.0 não recebe aviso e precisa baixar manualmente.

## Arquivos

- **Paradgma-0.5.0-setup.exe**: instalador (recomendado). Instala só para o seu usuário, sem pedir administrador.
- **Paradgma-0.5.0-portable.zip**: versão portátil. Extraia e abra `Paradgma.exe`.
- **Paradgma-0.5.0.apk**: app para Android 8 ou mais novo, com o Chrome ([guia](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/docs/pt/app-android.md)). Precisa do Paradgma no PC.
- **Paradgma-0.5.0-vps.zip**: só para quem vai usar a VPS própria. Vai para o servidor, não para o PC ([guia](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/docs/pt/vps.md)).

### Como usar

1. Abra o Paradgma. Ele fica no ícone da bandeja, perto do relógio, com o servidor rodando.
2. Instale o [Tailscale](https://tailscale.com/download) no PC e no celular (mesma conta), ou siga o [guia da VPS própria](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/docs/pt/vps.md).
3. No painel, clique em **Conectar celular** e aponte a câmera do celular para o QR Code.

Requisitos: Windows 10 ou 11 (64 bits) com o WebView2, que já vem no Windows 11. O instalador não é assinado, então o Windows pode mostrar um aviso ao abrir. Confira os arquivos com o `SHA256SUMS.txt`.

---

**English:** new in 0.5.0: an [Android app](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/docs/en/android-app.md) (APK) with QR code pairing; approve or deny Ant mode tasks from the notification; share from any app to create a task; and a wall board for tablets. The Android app is new and has had little testing on phones. See the [full changelog](https://github.com/Aspael/ParadgmaControll/blob/v0.5.0/CHANGELOG.en.md). Download the setup (recommended) or the portable zip and install over the old version. The `.apk` file is for the phone, and the `vps.zip` file is only for the VPS.
