# Arquitetura — Paradgma

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/architecture.md)</sub>

Este documento descreve a arquitetura técnica do Paradgma, começando pelo MVP (ver [mvp.md](mvp.md)) e indicando como ela evolui para a visão completa (ver [ideia.md](ideia.md)). O modelo de segurança está detalhado em [seguranca.md](seguranca.md).

## Princípios

1. **Ferramentas primeiro.** Toda capacidade do sistema é uma ferramenta tipada, com esquema de entrada, nível de risco e política de permissão. Agentes não executam nada fora das ferramentas.
2. **Sem shell livre.** O modelo nunca recebe um terminal irrestrito. Operações são expostas por ferramentas específicas.
3. **Permissão aplicada no código, não no prompt.** A decisão de executar ou pedir confirmação é feita pelo Permission Engine, nunca pelo modelo.
4. **Começar simples.** Um agente com ferramentas no MVP; multiagente apenas quando houver ganho comprovado.
5. **Tudo é registrado.** Cada pedido, plano, chamada de ferramenta e confirmação vai para o histórico.
6. **Local por padrão.** Dados, histórico e configurações ficam no computador do usuário. Somente as mensagens ao provedor de IA saem da máquina.

## Visão geral

```text
┌─────────────────────────────────────────────┐
│ SMARTPHONE (navegador)                      │
│ Interface web mobile-first                  │
└──────────────────────┬──────────────────────┘
                       │ HTTPS (Tailscale Serve)
                       │ REST + SSE
┌──────────────────────▼──────────────────────┐
│ COMPUTADOR — processo Paradgma              │
│                                             │
│  ┌───────────────────────────────────────┐  │
│  │ API Layer (FastAPI)                   │  │
│  │ Auth · Rate limit · Validação         │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Task Runner                           │  │
│  │ Cria tarefa · emite eventos (SSE)     │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Agent (ciclo de tool calling)         │◄─┼──► Provedor de IA
│  │ Planejar → chamar → observar → responder│ │    (API externa)
│  └──────────────────┬────────────────────┘  │
│                     │ tool_call             │
│  ┌──────────────────▼────────────────────┐  │
│  │ Permission Engine                     │  │
│  │ permitir · confirmar · negar          │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Tool Registry / Execution Engine      │  │
│  │ system · apps · browser · files       │  │
│  └──────────────────┬────────────────────┘  │
│                     │                       │
│  ┌──────────────────▼────────────────────┐  │
│  │ Storage (SQLite)                      │  │
│  │ tarefas · eventos · dispositivos      │  │
│  └───────────────────────────────────────┘  │
└─────────────────────────────────────────────┘
```

## Stack tecnológica

| Camada | Tecnologia | Motivo |
|---|---|---|
| Linguagem | Python 3.12+ | Ecossistema de IA e automação de sistema |
| Servidor | FastAPI + Uvicorn | Assíncrono, tipado, suporte simples a SSE |
| Validação | Pydantic v2 | Esquemas de ferramentas e da API |
| Banco | SQLite (via SQLModel ou `sqlite3`) | Sem instalação extra, arquivo local |
| Sistema | `psutil` | CPU, RAM, disco, processos, bateria, rede |
| Volume (Windows) | `pycaw` | Controle do volume mestre via Core Audio |
| Energia (Windows) | `ctypes` (`LockWorkStation`, `SetSuspendState`) e `shutdown /s /t 60` | Bloquear, suspender e desligar sem dependências extras |
| Captura de tela | `mss` | Rápido e multiplataforma |
| Apps (Windows) | `os.startfile`, registro do Windows, atalhos do Menu Iniciar | Sem dependências pesadas |
| Navegador (MVP) | `webbrowser` | Abre URLs no navegador padrão |
| Navegador (v0.3) | Playwright | Automação com perfil isolado |
| Frontend | Next.js (export estático) + Tailwind CSS | Componentes React, estilização mobile-first rápida; o build gera arquivos estáticos servidos pelo FastAPI |
| Provedores IA | SDKs oficiais atrás de uma interface própria | Trocar provedor sem mudar o agente |
| Empacotamento | `pipx` / `uv tool install` | Instalação simples via linha de comando |

## Estrutura de pastas proposta

```text
paradgma/
├── pyproject.toml
├── api/config.example.toml   # modelo do api/config.toml (criado na 1ª execução, fora do Git)
├── README.md
├── docs/                    # Documentação do projeto
├── app/                     # Frontend Next.js + Tailwind CSS
│   ├── package.json
│   ├── next.config.ts       # output: "export" (a configurar)
│   └── src/
│       ├── app/             # Rotas: /pair, /, /dashboard, /history, /settings
│       ├── components/
│       └── lib/api.ts       # Cliente da API + SSE (EventSource)
├── src/paradgma/
│   ├── __main__.py          # CLI: start, pair, devices, config
│   ├── config.py            # Carregamento e validação do config.toml
│   ├── server/
│   │   ├── app.py           # FastAPI app
│   │   ├── routes/          # tasks, devices, dashboard, history
│   │   ├── auth.py          # Pareamento, sessões
│   │   └── sse.py           # Stream de eventos
│   ├── agent/
│   │   ├── loop.py          # Ciclo de tool calling
│   │   ├── prompts.py       # Prompt de sistema
│   │   └── providers/       # base.py, anthropic.py, openai.py
│   ├── tools/
│   │   ├── base.py          # Classe Tool, RiskLevel, registro
│   │   ├── system.py
│   │   ├── apps.py
│   │   ├── browser.py
│   │   ├── files.py
│   │   └── power.py         # volume, bloquear, suspender, desligar
│   ├── permissions/
│   │   ├── engine.py        # Decide permitir/confirmar/negar
│   │   └── policy.py        # Políticas padrão e do usuário
│   ├── catalog/
│   │   ├── inventory.py     # Lista programas instalados (Menu Iniciar, registro, Store)
│   │   ├── blocklist.py     # Terminais e executores bloqueados
│   │   ├── classify.py      # Tabela local + IA sem ferramentas (enum de categorias)
│   │   └── suggestions.py   # Sugestões fixas por categoria
│   ├── insights/
│   │   ├── metrics.py       # Coleta: psutil + sensores de temperatura
│   │   ├── rules.py         # Alertas determinísticos
│   │   └── explain.py       # Explicação em texto pela IA (sem ferramentas)
│   ├── storage/
│   │   ├── db.py
│   │   └── models.py
│   └── static/              # Saída do build do Next.js (app/out), copiada no empacotamento
└── tests/
```

## Componentes

### API Layer

Endpoints do MVP:

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/api/pair` | Troca o código de pareamento por uma sessão |
| `POST` | `/api/tasks` | Cria uma tarefa a partir de um pedido em texto |
| `GET` | `/api/tasks/{id}/events` | Stream SSE dos eventos da tarefa |
| `POST` | `/api/tasks/{id}/confirmations/{cid}` | Aprova ou nega uma ação pendente |
| `POST` | `/api/tasks/{id}/cancel` | Cancela a tarefa em execução |
| `GET` | `/api/tasks` | Histórico paginado |
| `GET` | `/api/tasks/{id}` | Detalhe de uma tarefa |
| `GET` | `/api/dashboard` | CPU, RAM, disco, bateria, temperatura e alertas |
| `GET` | `/api/dashboard/insight` | Explicação em linguagem simples dos alertas atuais (IA sem ferramentas) |
| `GET` | `/api/processes` | Processos ativos ordenados por uso de CPU (com campo `protected`) |
| `POST` | `/api/processes/{pid}/stop` | Para um processo — botão direto do usuário, após o pop-up "Deseja realmente parar?" |
| `GET` | `/api/apps` | Programas instalados com categoria e sugestões |
| `GET` | `/api/apps/{id}/icon` | Ícone extraído do executável (PNG, em cache) |
| `POST` | `/api/apps/{id}/open` | Abre um programa diretamente (sem IA) |
| `PATCH` | `/api/apps/{id}` | Corrige a categoria de um programa manualmente |
| `GET` · `PUT` | `/api/volume` | Lê ou define o volume (`level` 0–100, `muted`) — botão direto da ferramenta `set_volume` |
| `POST` | `/api/power/lock` · `/suspend` · `/shutdown` · `/shutdown/cancel` | Bloquear, suspender, desligar (60 s) e cancelar — suspender/desligar só após confirmação no pop-up |
| `GET` · `PUT` · `DELETE` | `/api/power/schedule` | Desligamento agendado: lê, marca (`at` com fuso, de 2 minutos a 1 ano à frente) e cancela |
| `GET` · `POST` | `/api/access` · `/request` · `/redeem` | Liberação por tempo: sem ela, tela remota, captura, `/power/shutdown` e `PUT /power/schedule` respondem **403** |
| `POST` | `/api/screenshot` | Captura a tela e devolve a URL da imagem (confirmação antes) |
| `GET` | `/api/integrations?refresh=` | Integrações **detectadas** no PC (só leitura, cache de 15 s): Claude Code (`claude --version`, sessões de `claude agents --json`), Codex, OpenCode e Ollama (`--version` e o servidor guardado em `[agents]`) |
| `GET` | `/api/integrations/{id}/session?session=` | Handshake e banner da sessão (só leitura): estado, modelo, permissão, sandbox, contexto, custo e os recursos negociados. Um adaptador por programa em `session_adapters.py`; se a conexão cai, devolve o último banner como `reconnecting` por 60 s e depois `offline` |
| `GET` | `/api/integrations/{id}/chat` | Opções do chat: modelos, níveis de permissão, pastas e a conversa atual |
| `POST` | `/api/integrations/{id}/chat/messages` · `/stop` | Envia uma mensagem (`text`, `chat`, `model`, `level`, `folder`) · interrompe a resposta |
| `POST` | `/api/integrations/{id}/chat/revert` | Reverte os arquivos de uma resposta: `chat`, `turn` e, se quiser, `files` (posições na lista do evento `changes`) |
| `GET` | `/api/integrations/{id}/chat/events?chat=&after=` | Eventos por long-polling, iguais para todos: `session.start`, `message.delta`, `message.end`, `tool.call`, `tool.result`, `tool.denied`, `usage`, `changes`, `changes.reverted`, `error`, `turn.end` (`chat_service.py` traduz `claude -p --output-format stream-json`, `codex exec --json`, `opencode run --format json` e `/api/chat` do Ollama) |
| `GET` · `PUT` · `DELETE` | `/api/wake` | Endereço do equipamento que liga o PC ([guia](ligar-computador.md)). O celular o abre direto; o PC não o acessa |
| `POST` | `/api/integrations/{id}/connect` · `/disconnect` | Conecta Codex, OpenCode ou Ollama pelo endereço: `{"url": "..."}`. A API testa o servidor e guarda em `[agents]` no `config.toml`; `disconnect` apaga. Endereço recusado ou sem resposta → **409** |
| `POST` | `/api/integrations/{id}/start` · `/stop` | Inicia o servidor do OpenCode ou do Ollama (exige `[agents] allow_start`, senão **403**) · para, só se foi iniciado pelo Paradgma |
| `GET` · `POST` | `/api/neurix` · `/cost` · `/optimize` · `/hardware` | Aba Neurix: a API roda o servidor MCP do `aspael-neurix` com o Node.js do PC, por entrada/saída padrão, e o encerra ao fim de cada consulta |
| `GET` · `POST` | `/api/ant/options` · `/suggest` · `/estimate` | [Modo Ant](modo-ant.md): agentes e pastas disponíveis · tarefas sugeridas pelo orquestrador · orçamento do formulário |
| `GET` · `POST` · `PATCH` · `DELETE` | `/api/ant/plans` · `/{id}` · `/{id}/estimate` · `/start` · `/stop` · `/suggest` · `/tasks` | Planos: listar, criar, ler, orçar, executar, parar e apagar |
| `GET` · `POST` | `/api/sessions/{id}/painel` · `/events` · `/runs` · `/tasks/{n}/approval` | [Painel ao vivo](modo-ant.md#painel-ao-vivo): resumo, eventos (SSE), tentativas e aprovação |
| `GET` · `POST` · `PATCH` · `DELETE` | `/api/mcps` · `/{id}` · `/lessons` | [MCPs](modo-ant.md#mcps): listar, adicionar, ligar ou desligar (`{"on": true}`), apagar e ler o `lessons.md` |
| `GET` | `/api/devices` | Dispositivos pareados |
| `DELETE` | `/api/devices/{id}` | Revoga um dispositivo |
| `GET` | `/api/screenshots/{id}.png` | Baixa uma captura de tela gerada (fica só na memória, 10 min, últimas 3); o app tem o botão **Baixar** |
| `GET` | `/api/screen/frame.jpg` | Tela remota **somente visualização**: um quadro JPEG do monitor principal (até 1280 px) |
| `GET` | `/api/screen/session?after={id}` | Quem está vendo a tela e as mensagens novas do chat |
| `POST` | `/api/screen/chat` | Envia mensagem (texto puro, até 500 caracteres) aos aparelhos que estão vendo |
| `POST` | `/api/screen/leave` | Sai da tela remota (o aviso no PC some quando ninguém mais está vendo) |

Todas as rotas, exceto `/api/pair` e os arquivos estáticos, exigem sessão válida.

### App Catalog — programas instalados

Responsável por montar a lista de programas exibida na tela inicial.

```text
1. Inventário   → atalhos do Menu Iniciar + registro (Uninstall) + apps da Microsoft Store
2. Resolução    → caminho real do executável (seguindo o atalho) + OriginalFilename do PE
3. Bloqueio     → remove terminais e executores (lista abaixo), verificando o executável real
4. Higienização → nome ≤ 80 caracteres, sem caracteres de controle
5. Classificação
     a. tabela local conhecida (chrome.exe → navegador, code.exe → editor ...)
     b. desconhecidos → IA SEM ferramentas, saída restrita ao enum de categorias
     c. saída inválida → "outro"
6. Sugestões    → modelos fixos no código, por categoria
7. Cache        → tabela apps; reclassifica só programas novos
```

**Programas bloqueados** (não aparecem, não podem ser abertos, nem por `open_app`):

| Grupo | Executáveis |
|---|---|
| Terminais e shells | `cmd.exe`, `powershell.exe`, `powershell_ise.exe`, `pwsh.exe`, `WindowsTerminal.exe`, `wt.exe`, `conhost.exe`, `bash.exe`, `wsl.exe`, `git-bash.exe`, `git-cmd.exe`, `mintty.exe`, distros WSL (`ubuntu.exe`...) |
| Executores de script e interpretadores | `wscript.exe`, `cscript.exe`, `mshta.exe`, `rundll32.exe`, `python.exe`, `pythonw.exe`, `py.exe`, `node.exe`, `deno.exe`, `bun.exe`, `perl.exe`, `ruby.exe`, `php.exe`; arquivos `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.wsf`, `.hta`, `.cpl`, `.com`, `.reg`, `.msi` |
| Administração do sistema | `regedit.exe`, `mmc.exe` e todos os `.msc`, `msconfig.exe`, `control.exe`, `taskmgr.exe`, `mdsched.exe`, `recoverydrive.exe`, `rstrui.exe`, `cleanmgr.exe`, `diskpart.exe`, `bcdedit.exe`, `msiexec.exe`, `psr.exe` e outros |
| Binários do Windows usados em ataques | `regsvr32.exe`, `certutil.exe`, `bitsadmin.exe`, `msbuild.exe`, `wmic.exe`, `schtasks.exe`, `netsh.exe`, `reg.exe` e outros |

Lista completa no código: `api/app/services/apps_service.py` (`BLOCKED_EXES`, `BLOCKED_EXTENSIONS`). Atalhos de desinstalação, ajuda e leia-me também ficam de fora.

A lista só pode ser **ampliada**, e apenas no `config.toml` do próprio PC.

**Categorias e sugestões** (fixas no código):

| Categoria | Exemplos | Sugestões |
|---|---|---|
| `browser` | Chrome, Firefox, Edge | "Pesquisar algo?", "Abrir um site?", "Abrir o YouTube?" |
| `code_editor` | VS Code, PyCharm | "Abrir um projeto?" |
| `music` | Spotify | "Abrir o Spotify?" |
| `video` | VLC | "Abrir o VLC?" |
| `communication` | Discord, Teams, WhatsApp | "Abrir?", "Fechar?" |
| `game` | Steam, Epic Games | "Abrir a biblioteca?" |
| `office` | Word, Excel, LibreOffice | "Abrir?" |
| `other` | qualquer outro | "Abrir?" |

Tocar em uma sugestão **preenche** a mini conversa; o envio exige toque do usuário. Tocar em "Abrir" no cartão chama `/api/apps/{id}/open` diretamente, sem IA.

### PC Insights — análise das métricas

```text
Coleta (psutil + sensores) → Regras no código → Alertas → (opcional) IA explica
```

- **Alertas são determinísticos**, calculados pelo código:

  | Alerta | Atenção | Crítico |
  |---|---|---|
  | CPU | > 85% por 5 min | > 95% por 5 min |
  | RAM | > 85% | > 95% |
  | Disco | < 15% livre | < 5% livre |
  | Temperatura da CPU | > 80 °C | > 90 °C |
  | Bateria | < 20% sem carregador | < 10% sem carregador |

- **Temperatura no Windows:** o `psutil` não lê sensores no Windows. Usar o LibreHardwareMonitor (biblioteca, pode exigir administrador) quando disponível; sem sensor, a interface mostra "temperatura indisponível" e usa a queda de frequência da CPU (`psutil.cpu_freq`) como sinal indireto de aquecimento.
- **A IA só explica.** Recebe os números e os nomes dos processos que mais consomem (higienizados, marcados como dados) e devolve um texto curto. A chamada é feita **sem ferramentas**, então não pode executar nada.
- Ações sugeridas são botões gerados pelo código ("Ver processos", "Fechar <processo>") e seguem o Permission Engine normalmente.

### Task Runner

- Recebe o pedido, cria o registro da tarefa e inicia o agente em uma `asyncio.Task`.
- Uma tarefa por vez no MVP. Pedidos novos enquanto outra roda ficam na fila ou são recusados.
- Publica eventos em uma fila por tarefa, consumida pelo endpoint SSE e gravada no banco.

Tipos de evento:

```text
task.started        { request }
plan.created        { steps[] }
tool.requested      { tool, args, risk }
confirmation.needed { confirmation_id, tool, args, summary, expires_at }
confirmation.result { confirmation_id, approved }
tool.completed      { tool, result_summary, attachments[] }
tool.failed         { tool, error }
message             { text }            # resposta parcial/final do agente
task.completed      { result, tokens, cost }
task.failed         { error }
task.cancelled      {}
```

### Agent

Ciclo de execução:

```text
1. Monta mensagens: prompt de sistema + histórico da conversa + pedido
2. Envia ao provedor com a lista de ferramentas (esquemas JSON)
3. Se a resposta tem tool_call:
     a. Permission Engine avalia
     b. Se precisa confirmação → aguarda o usuário
     c. Executa (ou registra a negação)
     d. Devolve o resultado ao modelo e volta ao passo 2
4. Se a resposta é texto final → encerra a tarefa
```

Limites de segurança do ciclo:

- Máximo de 15 chamadas de ferramenta por tarefa.
- Tempo máximo de 5 minutos por tarefa (sem contar a espera por confirmação).
- Tempo máximo por ferramenta (padrão 30 s).

Para tarefas com mais de uma etapa, o prompt de sistema instrui o modelo a primeiro chamar a pseudo-ferramenta `propose_plan(steps)`, cujo resultado é exibido no smartphone. Isso implementa o **Task Planner** sem precisar de um agente separado.

### Abstração de provedor

```python
class Provider(Protocol):
    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema],
    ) -> ProviderResponse: ...   # text | tool_calls, usage
```

Cada provedor converte o formato interno para o formato da sua API. O agente nunca conhece detalhes do provedor.

### Tool Registry

```python
class RiskLevel(Enum):
    READ = "read"          # apenas leitura
    LOW = "low"            # efeito visível, reversível, inofensivo
    MEDIUM = "medium"      # afeta estado ou expõe dados sensíveis
    HIGH = "high"          # modifica/exclui dados, comandos administrativos
    CRITICAL = "critical"  # formatar etc. — negado por padrão (desligar/suspender são HIGH)

class Tool:
    name: str
    description: str           # texto enviado ao modelo
    input_model: type[BaseModel]
    risk: RiskLevel
    timeout_s: int = 30

    async def run(self, args: BaseModel, ctx: ToolContext) -> ToolResult: ...
```

- Os argumentos são validados pelo Pydantic antes de qualquer execução.
- `ToolContext` fornece as pastas permitidas, a lista de apps permitidos e o logger da tarefa.
- `ToolResult` contém um resumo em texto (para o modelo), dados estruturados (para a interface) e anexos opcionais (ex.: imagem).

### Permission Engine

Entrada: ferramenta, argumentos, política do usuário e contexto da tarefa.
Saída: `ALLOW`, `CONFIRM` ou `DENY`.

Regras, em ordem:

1. Ferramenta desabilitada na configuração → `DENY`.
2. Argumento fora das pastas/apps permitidos → `DENY`.
3. Risco `CRITICAL` → `DENY` (a menos que o usuário tenha habilitado explicitamente, e então `CONFIRM`).
4. Risco `HIGH` → `CONFIRM`, sempre.
5. Risco `MEDIUM` → `CONFIRM` (configurável para `ALLOW` por ferramenta).
6. Tarefa "contaminada" (já leu conteúdo externo) e risco ≥ `LOW` → `CONFIRM`. Ver [seguranca.md](seguranca.md#6-prompt-injection).
7. Caso contrário → `ALLOW`.

### Storage

Tabelas do MVP:

```text
devices        (id, name, token_hash, created_at, last_seen_at, revoked_at)
pairing_codes  (code_hash, expires_at, used_at)
tasks          (id, device_id, request, status, result, tokens_in, tokens_out,
                cost, created_at, finished_at)
task_events    (id, task_id, type, payload_json, created_at)
confirmations  (id, task_id, tool, args_json, status, decided_at, expires_at)
apps           (id, display_name, exe_path, original_filename, publisher,
                category, category_source, blocked, first_seen_at, last_seen_at)
                -- category_source: "local" | "ai" | "user"
```

Local dos dados: `%APPDATA%\Paradgma\` no Windows (banco e ícones). A configuração fica em `api/config.toml`.

### Frontend

Tecnologia: **Next.js + Tailwind CSS**, com `output: "export"` (export estático).

- O Next.js é usado só para construir a interface. Não há servidor Node em execução: o build gera HTML/JS/CSS estáticos que o FastAPI serve na mesma origem da API.
- Consequências: sem Server Components com dados, sem API Routes, sem middleware e sem `next/image` otimizado. Toda a lógica fica no cliente, consumindo `/api/*`.
- Mesma origem (FastAPI serve frontend e API) → cookies `SameSite=Strict` funcionam e não é preciso CORS.
- Progresso das tarefas via `EventSource` (SSE), com reconexão usando `Last-Event-ID`.
- O **Node.js é necessário** para compilar o app (`paradgma build`, feito sozinho no primeiro `paradgma start`). Depois de compilado, quem serve o app é o FastAPI; o Node não fica rodando. No desenvolvimento, `npm run dev` usa o Next com proxy para o FastAPI.

Telas do MVP:

1. **Pareamento** — aparece quando o aparelho ainda não está pareado; o usuário digita o código de 8 caracteres gerado com `paradgma generate` e fica logado.
2. **Início** — uso do PC (CPU, RAM, disco, temperatura e bateria), campo para pedir algo à IA e as ferramentas, direto na tela. O resto abre em pop-ups:
   - **Métricas** — CPU, RAM, disco, temperatura, bateria, alertas e a explicação da IA;
   - **Processos** — uso da CPU por processo, com botão **Parar** e pop-up "Deseja realmente parar? Sim / Não";
   - **Programas** — lista com o ícone de cada programa (extraído do executável; sem ele, o símbolo da categoria), categoria e sugestões;
   - **Ferramentas** — botões diretos dos controles do MVP: **Volume** (pop-up com controle deslizante 0–100%, ±10, atalhos 0/25/50/100% e mudo), **Bloquear**, **Captura**, **Suspender** e **Desligar** (estes três com pop-up de confirmação; desligar mostra contagem de 60 s com Cancelar);
   - **Mini conversa** — pop-up aberto pelo ícone central da barra de navegação; abre sozinho quando há confirmação pendente.
   - Tocar em um programa abre um pop-up com "Abrir no PC" e as sugestões da categoria.
   - Barra de navegação com ícone e nome: Início, **Integrações**, Conversa (centro), Histórico, Ajustes.
   - **Integrações** abre um pop-up com Claude Code, Codex e Ollama.
   - **Ajustes** abre uma gaveta lateral (direita): tema, idioma (português, inglês ou espanhol), modo demonstração, dispositivos pareados.
   - **Temas:** Claro (padrão), Grafite (cinza-escuro), Carmesim (fundo vinho) e AMOLED (preto puro), aplicados por `data-theme` antes da primeira pintura. Quem usava o antigo Laranja passa para o Claro.
   - **Visual:** base neutra e vermelho em ações, ícones e indicadores, sem degradê, brilho ou sombra. Erro, alerta e perigo sempre levam ícone ou texto, porque ação e erro são vermelhos. As cores ficam em `app/src/app/globals.css` (contraste mínimo de 4,5:1 nas letras) e as peças comuns em `app/src/components/ui/`.
3. **Processos** — lista detalhada, aberta a partir de um alerta.
4. **Histórico** — lista de tarefas e detalhe.
5. **Configurações** — dispositivos pareados.

Requisitos: funcionar bem em telas a partir de 360 px, carregar rápido em 4G e ser utilizável com uma mão.

## Fluxo completo — exemplo

Pedido: *"Encontre meu projeto Steam Agent e abra no VS Code."*

```text
Smartphone                Servidor                   Provedor IA
    │ POST /api/tasks        │                           │
    │───────────────────────►│ task.started              │
    │◄── SSE ────────────────│──────────────────────────►│
    │                        │◄── propose_plan([...])    │
    │◄── plan.created ───────│                           │
    │                        │──────────────────────────►│
    │                        │◄── find_project("Steam    │
    │                        │       Agent")             │
    │                        │ Permission: ALLOW (READ)  │
    │◄── tool.completed ─────│ executa                   │
    │                        │──────────────────────────►│
    │                        │◄── open_app("vscode",     │
    │                        │       path=...)           │
    │                        │ Permission: ALLOW (LOW)   │
    │◄── tool.completed ─────│ executa                   │
    │                        │──────────────────────────►│
    │                        │◄── texto final            │
    │◄── task.completed ─────│                           │
```

## Evolução para multiagente (v0.3+)

Quando o número de ferramentas crescer (mais de 30) ou quando tarefas longas exigirem contexto separado, o agente único evolui para:

```text
ANT (Supervisor)
  ├── recebe o pedido e o plano (gerado por URIEL, o Planner)
  └── delega subtarefas a agentes especialistas,
      cada um com um subconjunto de ferramentas:
        MARIEL  (System)  → system_*, process_*
        GABRIEL (App)     → open_app, close_app, list_apps
        RAZIEL  (Browser) → Playwright (perfil isolado)
        ZADKIEL (File)    → search_*, move_*, delete_* ...
        HANIEL  (Network) → network_*, ping, dns
```

Pontos que se mantêm na evolução:

- Todos os agentes passam pelo **mesmo Permission Engine**.
- A "contaminação" por conteúdo externo é propagada entre agentes: se RAZIEL (Browser) leu uma página, a tarefa inteira fica marcada.
- Os eventos continuam no mesmo formato, com um campo `agent` adicional (ex.: `"agent": "mariel"`).

## Evolução de outros módulos

| Módulo | Como se encaixa |
|---|---|
| **PC Memory** | Tabela `memories` + ferramenta `recall`; o usuário vê e exclui pela interface |
| **Workspaces** | Um perfil de configuração: conjunto de ferramentas habilitadas, pastas permitidas e prompt de sistema adicional |
| **Live Monitoring** | Endpoint SSE separado emitindo métricas a cada N segundos enquanto o painel estiver aberto |
| **MCP / Claude Code / Codex** | Expor o Tool Registry como servidor MCP; o Permission Engine continua sendo aplicado |
| **Reversão** | Ferramentas de modificação registram uma ação inversa (ex.: mover de volta; restaurar da lixeira) |
| **Wake-on-LAN** | Fora do processo: requer outro dispositivo sempre ligado na rede; documentar como opcional |

## Decisões em aberto

- [x] Frontend: Next.js (export estático) + Tailwind CSS.
- [x] Provedores do MVP: OpenAI e Anthropic (o usuário escolhe no `config.toml`).
- [ ] Executar como serviço do Windows ou como processo iniciado pelo usuário?
- [ ] Licença do projeto (MIT, Apache-2.0, GPL-3.0).
