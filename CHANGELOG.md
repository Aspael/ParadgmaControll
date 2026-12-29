# Novidades do Paradgma

O que mudou em cada versão. Também aparece no celular, em **Ajustes › Novidades**, e no painel do PC, em **Configuração › Novidades**. [In English](CHANGELOG.en.md).

## 0.5.1 (2026-12-29)

- **Entrar com endereço da VPS:** a tela inicial do app Android tem uma opção para quem usa a VPS própria, com o exemplo e a ajuda certos.
- **Idioma no app Android:** português, inglês e espanhol, com bandeiras, no fim da tela inicial. A escolha vale também para o Paradgma que abre depois de conectar.
- **APK com o seu domínio:** quem compila o próprio app pode incluir o domínio da VPS, para os avisos saírem em nome do Paradgma.

## 0.5.0 (2026-12-29)

- **App Android (APK):** abre o Paradgma em tela cheia, guarda vários computadores e testa a conexão antes de salvar. Se falhar, diz o motivo: VPN desligada, certificado inválido, PC sem resposta.
- **QR Code no app:** aponte para o painel do PC, e o endereço e o código de pareamento já vêm preenchidos.
- **Aprovar e Negar na notificação:** avisos do modo Ant no celular mesmo com o app fechado. Ligue em **Ajustes › Notificações**. Para responder, a VPN precisa estar ligada.
- **Avisos com o app aberto:** aparecem no topo da tela, na hora.
- **Compartilhar › Paradgma:** uma mensagem, um PDF ou uma foto de outro app vira tarefa em um plano. Nada começa sem você tocar em **Salvar e iniciar**.
- **Quadro de parede:** o plano em 5 linhas, para deixar num tablet ou monitor, com tela cheia e a tela sempre acesa.
- **Atualizações:** o app Android baixa e abre o instalador da versão nova, e **Ajustes** avisa quando há versão nova para o PC.
- **Visual:** a barra de status acompanha o tema, e as telas respeitam o recorte da câmera e as bordas do celular.

## 0.4.1 (2026-12-29)

- **Três idiomas:** o aplicativo e o painel do PC agora estão em português, inglês e espanhol. O português continua sendo o padrão.
- **Escolha do idioma:** no celular, em **Ajustes › Idioma**; no PC, em **Configuração › Este PC**. Vale na hora, e cada aparelho guarda o seu.
- **Datas e números:** seguem o idioma escolhido.
- **Plano em Markdown:** o modelo do modo Ant acompanha o idioma, e a importação entende os três.
- **Ainda em português:** as mensagens que vêm do servidor (erros, alertas, confirmações e avisos do ntfy), o menu da bandeja e a janela de chat no PC. Em espanhol, esta lista aparece em inglês.

## 0.4.0 (2026-12-27)

### Conexão

- **VPS própria:** alternativa ao Tailscale, com um servidor seu (WireGuard, Caddy e ntfy). O Tailscale continua sendo o padrão. Os arquivos da VPS estão no `Paradgma-0.4.0-vps.zip`.
- **Escolha da conexão:** Tailscale ou VPS própria, no instalador e no painel do PC, em **Servidor › Conexão**, sem editar arquivos.
- **Avisos no celular (ntfy):** quando um plano espera aprovação, termina ou para, e quando um aparelho novo é pareado. Funcionam também com o Tailscale.

### Agentes de IA

- **Modo Ant:** um plano com vários agentes, que trabalham em volta de um quadro compartilhado. O PC executa uma tarefa por vez.
- **Planejamento:** o orquestrador divide o objetivo em tarefas, ou você escreve as suas. Dá para repetir o plano, marcar a hora de terminar, limitar o gasto e fazer um agente esperar outro.
- **Importar Markdown:** um arquivo `.md` preenche o formulário do plano.
- **Painel ao vivo:** kanban, agentes, eventos e execuções, com o custo da sessão.
- **MCPs:** ferramentas a mais para os agentes do modo Ant: memória em `lessons.md`, páginas da web, Tailscale, Playwright e os que você adicionar.

### Aplicativo e painel

- **Visual novo:** vermelho nas ações e nos indicadores, telas mais simples e ícones em tudo. O tema Laranja saiu; entraram o Claro (novo padrão) e o Grafite.
- **Instalador novo:** com o visual do app e a escolha da conexão.
- **Novidades no app:** esta lista, no celular e no painel do PC.

### Dados

- **PostgreSQL:** pode substituir o SQLite, que continua sendo o padrão e não precisa de configuração.

## 0.3.2 (2026-12-24)

- **Instalação nova:** apresenta as funcionalidades enquanto instala e termina com os passos para conectar o celular.
- **Desinstalação nova:** explica o que sai e o que continua salvo.

## 0.3.1 (2026-12-24)

- **Reverter:** desfaz tudo ou só alguns dos arquivos que a IA mudou no chat.
- **Acesso completo ao PC:** novo nível de permissão no chat, desligado por padrão e que só se liga no PC.

## 0.3.0 (2026-12-23)

- **Aviso de versão nova:** no Início do painel, com o botão **Baixar**, e uma vez na bandeja.

## 0.2.0 (2026-12-23)

- **Integrações:** conversa com Claude Code, Codex, OpenCode e Ollama pelo celular, e aba Neurix.
- **Celular principal:** não precisa mais de código para ver a tela, capturar, desligar e usar o chat.
- **Ferramentas:** agendar desligamento e **Ligar computador**.
- **Painel novo:** menu **Servidor** e explicações no botão **i**.
- **Corrigido:** a janela do CMD não pisca mais enquanto o Paradgma está aberto.

## 0.1.0 (2026-12-20)

- **Primeira versão:** o PC pelo celular, com métricas, processos, programas, volume, bloquear, ver a tela, captura, suspender, desligar, terminal remoto e pedidos para a IA.
- **Paradgma.exe:** ícone na bandeja, painel do PC, pareamento por QR Code, instalador e versão portátil.
