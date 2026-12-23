## Novidades da 0.3.0

- **Aviso de versão nova:** quando sair uma versão, o Início mostra um aviso com o botão **Baixar**, e a bandeja avisa uma vez. A consulta ao GitHub é feita uma vez por dia, não envia dados do PC e pode ser desligada em **Configuração › Este PC**.

Quem está na 0.1.0 ou na 0.2.0 precisa baixar esta versão manualmente. Instale por cima: aparelhos e configurações continuam salvos.

### Já na 0.2.0

- **Corrigido:** a janela do CMD não fica mais piscando enquanto o Paradgma está aberto.
- **Painel novo:** PARADGMA no centro, com a versão embaixo, e menu no topo só com texto. Servidor e endereço do celular agora ficam no menu **Servidor**, e as explicações abrem no botão **i**.
- **Celular principal:** em **Aparelhos**, escolha um celular que não precisa mais de código para ver a tela, capturar, desligar e usar o chat com a IA. O terminal remoto continua pedindo a senha.
- **Integrações:** conversa com Claude Code, Codex, OpenCode e Ollama pelo celular, e aba Neurix.
- **Ferramentas:** agendar desligamento e **Ligar computador**, com guia ilustrado.

## Paradgma para Windows

**Paradgma-…-setup.exe**: instalador (recomendado). Instala só para o seu usuário, sem pedir administrador, cria o atalho no menu Iniciar e pode iniciar com o Windows.

**Paradgma-…-portable.zip**: versão portátil. Extraia e abra `Paradgma.exe`.

### Como usar

1. Abra o Paradgma. Ele fica no ícone da bandeja, perto do relógio, com o servidor rodando.
2. Instale o [Tailscale](https://tailscale.com/download) no PC e no celular (mesma conta).
3. No painel, clique em **Conectar celular** e aponte a câmera do celular para o QR Code.

As configurações ficam no `config.toml`, em `%APPDATA%\Paradgma\config.toml` (ou ao lado do `.exe`, no modo portátil).

Requisitos: Windows 10 ou 11 (64 bits) com o WebView2, que já vem no Windows 11. Confira os arquivos com o `SHA256SUMS.txt`.

---

**English:** download the setup (recommended) or the portable zip, open Paradgma, install [Tailscale](https://tailscale.com/download) on the PC and the phone, then click **Conectar celular** (Connect phone) and scan the QR code. New in 0.3.0: the panel tells you when a new version is available. Since 0.2.0: no more flashing CMD window, a new panel layout, and a main phone that needs no code. The interface is in Portuguese.
