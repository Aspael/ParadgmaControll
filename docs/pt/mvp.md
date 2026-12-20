# MVP — Paradgma v0.1

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/mvp.md)</sub>

> **Status:** escopo aprovado em 19/12/2026.

Este documento define o escopo da primeira versão utilizável do Paradgma. A visão completa do produto está em [ideia.md](ideia.md); a arquitetura técnica em [arquitetura.md](arquitetura.md); o modelo de segurança em [seguranca.md](seguranca.md).

## Objetivo do MVP

Validar o fluxo principal do produto com o menor escopo possível:

> **O usuário abre o navegador do smartphone, envia um pedido em linguagem natural e o computador executa a tarefa com segurança, mostrando o progresso e o resultado.**

O MVP é uma **versão lite**: consultas e controles básicos do computador, pedidos simples e diretos. Tarefas complexas (análise de código, automação de navegador, organização de arquivos, tarefas longas com vários agentes) ficam para versões posteriores.

O MVP não busca cobrir todas as funcionalidades previstas. Ele busca provar que:

1. A conexão smartphone → PC funciona de forma simples e segura.
2. Um modelo de linguagem consegue escolher e executar ferramentas locais corretamente.
3. O usuário mantém controle sobre ações sensíveis por meio de confirmações.

## Público-alvo inicial

- Usuário técnico (desenvolvedor, estudante de TI, entusiasta).
- Um único usuário por instalação (o dono do computador).
- Sistema operacional: **Windows 10/11** como alvo principal. Linux e macOS ficam para versões posteriores.

## Escopo — o que entra

### 1. Servidor local

- Aplicação Python executada no computador (`paradgma start`).
- Interface web mobile-first servida pelo próprio servidor.
- Configuração via arquivo `api/config.toml` (provedor de IA, porta, modo de rede, agentes). A chave de API fica em variável de ambiente do Windows, nunca no arquivo.

### 2. Conexão

- **Tailscale** como método principal, com HTTPS via `tailscale serve`.
- **Rede local** disponível apenas quando habilitada explicitamente na configuração, com aviso de segurança.
- Por padrão o servidor escuta somente em `127.0.0.1`.

### 3. Autenticação

- Pareamento por **código** (sem QR code):
  1. O aparelho entra na tailnet e abre o endereço do PC. Como ainda não está pareado, aparece a **tela de pareamento**.
  2. No PC, `paradgma generate` gera um código de **8 caracteres**, com letras maiúsculas e números (ex.: `K7QM2XWP`). Ele vale 5 minutos e só pode ser usado uma vez.
  3. O usuário digita o código no aparelho e fica **logado**: já pode usar o computador.
- Após o pareamento, o aparelho recebe um token de sessão em cookie seguro e continua logado (a sessão expira após 30 dias sem uso).
- Possibilidade de revogar dispositivos pareados.

### 4. Agente

- **Um único agente** com chamada de ferramentas (tool calling), executando um ciclo: interpretar → planejar → executar ferramenta → observar → responder.
- O plano é exibido ao usuário antes da execução quando a tarefa envolver mais de uma etapa.
- **Dois provedores de IA** no MVP: **OpenAI** e **Anthropic**, ambos com tool calling confiável. O usuário escolhe o provedor e o modelo no `api/config.toml` (`[ai] provider = "openai" | "anthropic"`) e define a chave de API na variável de ambiente correspondente (`PARADGMA_OPENAI_API_KEY` ou `PARADGMA_ANTHROPIC_API_KEY`). A camada de provedor é abstraída para facilitar a inclusão de outros depois.

### 5. Ferramentas (19)

#### Consultas, aplicativos, navegador e arquivos

| # | Ferramenta | Descrição | Risco |
|---|---|---|---|
| 1 | `system_info` | SO, CPU, RAM total, GPU, hostname | Leitura |
| 2 | `resource_usage` | Uso atual de CPU, RAM e disco | Leitura |
| 3 | `disk_space` | Espaço livre/usado por unidade | Leitura |
| 4 | `battery_status` | Nível e estado da bateria | Leitura |
| 5 | `network_status` | Conectividade, IP local, latência | Leitura |
| 6 | `list_processes` | Processos ativos ordenados por consumo | Leitura |
| 7 | `list_apps` | Aplicativos instalados conhecidos | Leitura |
| 8 | `open_app` | Abre um aplicativo da lista permitida | Baixo |
| 9 | `close_app` | Fecha um aplicativo | Médio — confirmação |
| 10 | `open_url` | Abre uma URL no navegador padrão | Baixo |
| 11 | `web_search` | Abre uma pesquisa no navegador padrão | Baixo |
| 12 | `search_files` | Busca arquivos por nome/extensão em pastas permitidas | Leitura |
| 13 | `largest_files` | Lista os maiores arquivos de uma pasta permitida | Leitura |
| 14 | `screenshot` | Captura a tela e envia a imagem ao smartphone | Médio — confirmação |
| 15 | `find_project` | Localiza pastas de projeto (com `.git`, `package.json`, etc.) | Leitura |

#### Controles básicos do PC

| # | Ferramenta | Descrição | Risco |
|---|---|---|---|
| 16 | `set_volume` | Aumenta, diminui, define o nível (0–100) ou alterna o mudo | Baixo |
| 17 | `lock_pc` | Bloqueia a sessão do Windows (tela de bloqueio) | Baixo |
| 18 | `suspend_pc` | Coloca o PC em suspensão | Alto — confirmação |
| 19 | `shutdown_pc` | Desliga o PC | Alto — confirmação |

Regras dos controles de energia:

- `suspend_pc` e `shutdown_pc` **encerram o acesso remoto**. O cartão de confirmação avisa isso explicitamente. Depois de suspenso ou desligado, o PC só volta a ser acessível quando alguém o ligar ou acordar localmente (Wake-on-LAN fica para depois).
- `shutdown_pc` agenda o desligamento com **60 segundos de atraso**, para dar tempo de salvar o que está aberto e de cancelar no próprio PC (`shutdown /a`). O pedido de desligamento é registrado no histórico antes de executar.
- Antes de executar, o servidor grava o resultado da tarefa e envia o evento final ao smartphone, para que o usuário veja a confirmação antes da conexão cair.
- `lock_pc` não interrompe o Paradgma: o servidor continua respondendo, mas `screenshot` passa a capturar a tela de bloqueio.

O MVP **não** inclui ferramentas que modificam ou excluem arquivos, enviam arquivos ao smartphone, nem execução de comandos de shell **pela IA**. O [terminal remoto](seguranca.md#terminal-remoto), usado pela pessoa, é opcional e vem desligado.

### 6. Confirmações

- Ferramentas marcadas como "confirmação" pausam a execução e exibem no smartphone um cartão com: ação, parâmetros e botões **Aprovar** / **Negar**.
- Sem resposta em 2 minutos, a ação é negada automaticamente.

### 7. Progresso em tempo real

- O smartphone acompanha cada etapa (pensando → chamando ferramenta → resultado) via **Server-Sent Events (SSE)**.

### 8. Histórico

- Cada tarefa é registrada em SQLite: pedido, plano, ferramentas chamadas, parâmetros, resultados, confirmações e erros.
- Tela de histórico na interface com as últimas tarefas.

### 9. Tela inicial

Uma única tela com três blocos (detalhes em [arquitetura.md](arquitetura.md#frontend)):

- **Métricas do PC** — CPU, RAM, disco, bateria e temperatura (quando disponível). Alertas calculados pelo código (ex.: "o PC está esquentando muito") e uma explicação curta escrita pela IA. Atualização ao abrir a tela ou manual — sem streaming contínuo.
- **Programas instalados** — lista lida do Windows, **sem terminais** (`cmd`, PowerShell, Windows Terminal, WSL etc.). Cada programa recebe uma categoria; por categoria aparecem sugestões fixas (navegador → "Pesquisar algo?", "Abrir um site?").
- **Mini conversa** — campo para pedidos em linguagem natural, com progresso e confirmações.

As proteções contra prompt injection dessa tela estão em [seguranca.md](seguranca.md#6-prompt-injection).

## Fora do escopo do MVP

| Funcionalidade | Versão prevista |
|---|---|
| Modificar, mover ou organizar arquivos | v0.2 |
| Enviar arquivos do PC para o smartphone | v0.2 |
| Reiniciar o PC | v0.2 |
| Tarefas complexas (análise de código, automações longas) | v0.3+ |
| Múltiplos provedores (Gemini, OpenRouter, Ollama) | v0.2 |
| RAZIEL (Browser Agent) com automação (Playwright) | v0.3 |
| Arquitetura multiagente | v0.3 |
| Monitoramento ao vivo contínuo | v0.3 |
| Execução de comandos de shell pela IA (lista permitida) | v0.3 |
| PC Memory (memória contextual) | v0.4 |
| Workspaces | v0.4 |
| Integração com Claude Code / OpenCode / MCP | v0.4 |
| Reversão de operações | v0.4 |
| Suporte a Linux e macOS | v0.5 |
| Múltiplos usuários | Não planejado |

## Critérios de aceite

O MVP está pronto quando:

- [ ] Instalação e primeira execução levam menos de 10 minutos seguindo o README.
- [ ] Pareamento do smartphone por código (gerado com `paradgma generate`) funciona pelo Tailscale com HTTPS.
- [ ] As 19 ferramentas funcionam no Windows 11.
- [ ] O agente funciona com os dois provedores (OpenAI e Anthropic); os pedidos de teste passam em ambos.
- [ ] Os exemplos de pedidos abaixo são concluídos corretamente em pelo menos 9 de 10 tentativas (nos testes repetidos de desligar e suspender, a chamada ao sistema é simulada; a execução real é testada uma vez manualmente).
- [ ] Nenhuma ferramenta de risco médio ou alto executa sem confirmação.
- [ ] Um dispositivo não pareado não consegue acessar nenhuma rota da API.
- [ ] Toda tarefa aparece no histórico com plano e resultado.

### Pedidos de teste

1. "Quanto de memória RAM estou usando?"
2. "Qual é o modelo do meu processador?"
3. "Quanto espaço tenho no disco C?"
4. "Mostre os 5 processos que mais consomem CPU."
5. "Abra o Visual Studio Code."
6. "Feche o Discord." (deve pedir confirmação)
7. "Acesse o YouTube."
8. "Pesquise sobre FastAPI."
9. "Procure arquivos PDF na pasta Downloads."
10. "Encontre meu projeto Steam Agent."
11. "Quais são os maiores arquivos da pasta Downloads?"
12. "Tire uma captura de tela." (deve pedir confirmação)
13. "Encontre meu projeto Steam Agent e abra no VS Code." (tarefa com duas etapas)
14. "Aumente o volume." / "Coloque o volume em 30%." / "Deixe no mudo."
15. "Bloqueie o PC."
16. "Suspenda o PC." (deve pedir confirmação e avisar que o acesso remoto cai)
17. "Desligue o PC." (deve pedir confirmação, avisar que o acesso remoto cai e agendar com 60 s de atraso)

## Plano de entrega

| Etapa | Entregas |
|---|---|
| 1. Fundação | Estrutura do projeto, configuração, servidor FastAPI, SQLite |
| 2. Ferramentas | Registro de ferramentas, implementação das 19 ferramentas, testes |
| 3. Agente | Camada de provedor (OpenAI e Anthropic), ciclo do agente, sistema de permissões |
| 4. Interface | Chat mobile-first, SSE, cartões de confirmação, painel, histórico |
| 5. Segurança | Pareamento por código, sessões, rate limiting, configuração de rede |
| 6. Polimento | README, instalação, testes com os pedidos de referência |

## Riscos do MVP

| Risco | Mitigação |
|---|---|
| O modelo escolhe a ferramenta errada | Descrições de ferramentas claras e testadas; poucas ferramentas no MVP |
| Custo de API elevado | Exibir tokens/custo por tarefa no histórico |
| PC entra em suspensão | Documentar a configuração de energia; Wake-on-LAN fica para depois |
| Tailscale difícil para iniciantes | Guia passo a passo com capturas de tela |
