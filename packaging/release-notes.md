## Novidades da 0.4.0

- **Alternativa ao Tailscale:** agora dá para usar uma **VPS própria**, com WireGuard, Caddy e ntfy. Você escolhe no instalador e configura no painel do PC, em **Servidor › Conexão**. O Tailscale continua sendo o padrão.
- **Avisos no celular (ntfy):** quando um plano espera aprovação, termina ou para, e quando um aparelho novo é pareado.
- **Modo Ant:** um plano com vários agentes de IA, tarefas, horário, limite de gasto e painel ao vivo.
- **MCPs:** memória, páginas da web, Tailscale, Playwright e os que você adicionar.
- **Visual novo:** vermelho, mais simples e com ícones, no celular, no painel e no instalador.
- **Novidades no app:** o que mudou em cada versão, em **Ajustes › Novidades** no celular e em **Configuração › Novidades** no painel.
- **PostgreSQL:** pode substituir o SQLite, que continua sendo o padrão.

Veja a [lista completa](https://github.com/Aspael/ParadgmaControll/blob/v0.4.0/CHANGELOG.md).

Instale por cima: aparelhos e configurações continuam salvos. Quem usava o tema Laranja passa para o Claro. Quem está na 0.1.0 ou na 0.2.0 não recebe aviso e precisa baixar manualmente.

## Arquivos

- **Paradgma-0.4.0-setup.exe**: instalador (recomendado). Instala só para o seu usuário, sem pedir administrador.
- **Paradgma-0.4.0-portable.zip**: versão portátil. Extraia e abra `Paradgma.exe`.
- **Paradgma-0.4.0-vps.zip**: só para quem vai usar a VPS própria. Vai para o servidor, não para o PC ([guia](https://github.com/Aspael/ParadgmaControll/blob/v0.4.0/docs/pt/vps.md)).

### Como usar

1. Abra o Paradgma. Ele fica no ícone da bandeja, perto do relógio, com o servidor rodando.
2. Instale o [Tailscale](https://tailscale.com/download) no PC e no celular (mesma conta), ou siga o [guia da VPS própria](https://github.com/Aspael/ParadgmaControll/blob/v0.4.0/docs/pt/vps.md).
3. No painel, clique em **Conectar celular** e aponte a câmera do celular para o QR Code.

Requisitos: Windows 10 ou 11 (64 bits) com o WebView2, que já vem no Windows 11. O instalador não é assinado, então o Windows pode mostrar um aviso ao abrir. Confira os arquivos com o `SHA256SUMS.txt`.

---

**English:** new in 0.4.0: use [your own VPS](https://github.com/Aspael/ParadgmaControll/blob/v0.4.0/docs/en/vps.md) (WireGuard, Caddy, ntfy) instead of Tailscale, chosen in the installer and set up in the panel; phone alerts; Ant mode, a plan run by several AI agents; MCPs; a new red look; and PostgreSQL as an option. See the [full changelog](https://github.com/Aspael/ParadgmaControll/blob/v0.4.0/CHANGELOG.en.md). Download the setup (recommended) or the portable zip and install over the old version. The `vps.zip` file is only for the VPS. The interface is in Portuguese.
