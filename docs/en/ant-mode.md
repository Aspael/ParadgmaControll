# Ant mode

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/modo-ant.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

In **Integrações › Ant** you describe a goal, choose the agents and the PC runs the tasks, one at a time. The agents work around a shared **board** (*blackboard* architecture). The device must be unlocked with the PC code, as in the chat.

<table>
<tr>
  <td align="center"><img src="../assets/telas/15-ant-formulario.webp" width="220" alt="The form"><br><sub>The form</sub></td>
  <td align="center"><img src="../assets/telas/16-ant-painel.webp" width="220" alt="Live panel"><br><sub>Live panel</sub></td>
  <td align="center"><img src="../assets/telas/17-mcp.webp" width="220" alt="MCPs"><br><sub>MCPs</sub></td>
</tr>
</table>

## The form

| Field | What it is for |
|---|---|
| Plan name | If empty, uses the start of the goal |
| Goal | What should be ready at the end. Goes into every worker's prompt |
| Libraries | Go into the prompt. Paradgma does not install anything: if one is missing, the worker can only install it with **Arquivos e comandos** (files and commands) or **Acesso completo** (full access) |
| References | Links and notes, one per line. They start out published on the board |
| Orchestrator | Splits the goal into tasks, with the **Pedir ao orquestrador** button. You review the list, or write the tasks yourself |
| Workers | Name, role, agent, model, lane (the folder it works in) and **Só começa depois que encerrar** (only starts after): the other workers that must finish first |
| Tasks | What to do, which worker, and which earlier tasks it depends on |
| Folder and permission | A new folder just for the plan, or one from `[permissions]`. Read only, edit files or commands |
| Spending limit | Per session, in US$. A session is each tap on **Iniciar** (start) or **Continuar** (continue) |
| Repetir (repeat) | 1 to 100. How many times the whole plan runs. See [Repetition, end time and order](#repetition-end-time-and-order) |
| Terminar até (finish by) | The time, on the PC clock, when the session stops |

### Import a Markdown file

The **Importar Markdown** button, next to **Novo plano** (new plan), shows the template, reads the `.md` file you choose and fills in the form:

```markdown
# Site da loja

## Objetivo
Criar uma página simples com os produtos.

## Workers
- dev: programa em Python
- revisor: confere o resultado (depois de: dev)

## Execução
- Repetir: 2
- Terminar até: 18:00

## Tarefas
- [ ] T1 @dev: Criar a página
- [ ] T2 @revisor: Testar no navegador (depende: T1)
```

Only the objective text is required. English headings (`Goal`, `Tasks`, `Workers`...) work too. In any other `.md`, the text becomes the objective and the `- [ ]` checkboxes become tasks. The `plan.md` of an older plan also works.

## Repetition, end time and order

- **Repetir** (repeat): each pass through all the tasks is a round. When all of them are done, they go back to the queue and the next round starts. The board stays the same, so a round builds on what the previous one found. Tasks that need approval ask again. If a task fails or gets blocked, the plan stops in that round.
- **Terminar até** (finish by): at that time the PC stops the session, even in the middle of a task, which goes back to the queue. If the time has already passed when you start, it means the next day. **Continuar** resumes from there.
- **Só começa depois que encerrar** (only starts after): the worker waits until the others finish all their tasks in the round. This differs from **Depois de** (after) on a task, which waits for just one. Paradgma does not accept a plan where two workers wait for each other.

You can change the repetition and the end time of a stopped plan. The spending limit covers the session, adding up its rounds, and the budget already multiplies by the rounds left.

## The board

The agents do not talk to each other. Each one reads what has been published, does its task and publishes what it found:

```
collector ──► dado ──► analyst ──► padrao ──► reporter ──► conclusao
                     (all of them read and publish on the same board)
```

The kinds are `dado` (data), `padrao` (pattern), `conclusao` (conclusion), `decisao` (decision) and `referencia` (reference). Each entry has a number, an author and the entries it is based on. At the end of each task, Paradgma publishes the worker's summary as `resultado` (result).

All agents, Ollama included, get the same tools:

| Tool | What it does |
|---|---|
| `consultar_quadro` | Reads the board, filtered by kind, text or number |
| `publicar_no_quadro` | Publishes a finding and cites what it is based on |
| `ler_documento` | Reads `rule.md`, `plan.md`, `board.md` and the files in `references/` |
| `bloquear_tarefa` | Stops the task and says what is missing. It goes to **Bloqueado** (blocked) with the reason |
| `abrir_programa` · `abrir_site` | Opens a Start Menu program, or a website, on the PC screen. Only from **Arquivos e comandos** up |

File tools and the terminal differ: the PC programs use their own, and LangChain gets list, read, write and `executar_comando` (run command). An Ollama model that cannot use tools writes its findings in the answer (`DADO: ...`), and Paradgma publishes them.

### Native memory is a cache

Claude Code, Codex and OpenCode have their own memory. Here it is only a cache: within the same plan session, the worker resumes its previous conversation to spend less, but the prompt always carries the rules, the plan and the board. If the conversation is gone, the task starts again without it. When that memory disagrees with the board, the rule is that the board wins.

## Agents

Each worker uses **one** agent, so a task never has two loops competing for it:

- **LangChain (`create_agent`)**: Ollama, Anthropic or OpenAI. The key for the last two goes in `PARADGMA_ANTHROPIC_API_KEY` or `PARADGMA_OPENAI_API_KEY` on Windows.
- **Programs on the PC**: Claude Code, Codex or OpenCode, with the login they already have.

## Permissions

| Level | What the workers do without asking |
|---|---|
| Só leitura (read only) | Read the files in the folder |
| Editar arquivos (edit files) | Create and change files in the folder |
| **Arquivos e comandos** (files and commands, already selected) | Also use the terminal, open programs and websites and, in Claude Code, Codex and OpenCode, use the internet |
| Acesso completo (full access) | All of that in any folder. Only shown if turned on in the PC panel, under **Configuração › Integrações** |

You can change the permission of a stopped plan. If a task stopped because it had no terminal, switch to **Arquivos e comandos** and tap **Continuar** (continue). To turn this level off, set `allow_commands = false` in `[ant]`.

## MCPs

MCP is a standard way to give tools to an AI. The **Integrações › MCP** tab shows the ones available, what they are for, the tools in each one and a switch. The ones turned on work for every agent, Ollama included.

| MCP | What it is for | Default | Needs commands |
|---|---|---|---|
| Memória (memory) | Reads and records decisions and lessons in `lessons.md`, shared by all plans | On | No |
| Páginas da web (fetch) | Downloads public pages and APIs (GET only) and returns the text | On | Yes |
| Tailscale | Lists the tailnet devices and tests whether they answer. Read only | Off | No |
| Playwright | Drives the PC's Edge with no window: opens sites, clicks, fills in forms. Needs Node.js 20 or newer and uses a lot of memory | Off | Yes |

The ones that need commands only work in plans with **Arquivos e comandos** or **Acesso completo**. In the plan form, under the worker's **Mais opções** (more options), you can choose which MCPs it uses.

`lessons.md` is in `Documents\Paradgma Ant` (or the `[ant] folder` folder), outside the plan folders. You can edit it by hand: each item starts with `## date · kind · title`, and the kind is `decisao` (decision) or `licao` (lesson).

### Add another one

Tap **Adicionar MCP** (add MCP) and give the name, what it is for and:

- **Programa no PC** (program on the PC): the command the MCP's site tells you to use, such as `npx -y @upstash/context7-mcp`; or
- **Endereço** (address): the `https://` URL of an MCP over HTTP (streamable). `http://` is only accepted on the PC itself. MCPs that need a browser login (OAuth) do not work.

If it needs a key, create an environment variable on Windows, reopen Paradgma and type only its **name**. For an address, the variable is sent as `Authorization: Bearer`.

Paradgma opens the MCP, reads its tools and turns it on. If that fails, it stays off and shows the reason. If the MCP gains tools later, turn it off and on to refresh the list.

## Ask the orchestrator for more

In a saved plan, **Pedir ao orquestrador** (ask the orchestrator) reads the plan, the board and the stuck tasks and suggests what is missing. You can write what you want. The tasks are only added if you tap **Acrescentar** (add).

## Live panel

While a session runs, an icon with the progress appears at the top of the app. It opens the panel, which is also behind the **Abrir painel ao vivo** button of each plan:

| Tab | What it shows |
|---|---|
| Kanban | **Livre** (free), **Em execução** (running), **Aguardando aprovação** (waiting for approval), **Bloqueado** (blocked, with the reason) and **Feito** (done), with the attempts and cost of each task |
| Agentes | What each agent is doing, the cost per model and the Neurix estimate for what is left |
| Eventos | Everything that happened, as it happens |
| Runs | Each attempt: who did it, tokens, cost, status and answer |

Check **Pedir minha aprovação antes de executar** on a task to make it wait for your tap. The others keep going meanwhile. If you refuse, it stays blocked until the next session, which asks again.

| Route | Response |
|---|---|
| `GET /api/sessions/{id}/painel` | Summary added up by the database (`COUNT` and `SUM`). `{id}` is the plan's |
| `GET /api/sessions/{id}/events` | SSE: `task.update`, `approval.request`, `session.update`, `log` and `progress` (only the spending changed). Reconnects from where it stopped |
| `GET /api/sessions/{id}/runs` | The attempts, newest first |
| `POST /api/sessions/{id}/tasks/{n}/approval` | `{"approved": true}` or `false` |
| `GET /api/sessions/active` | The panel of the running session, or `null` |

## Budget

The **Calcular orçamento** (calculate budget) button shows the total and, for each task, the agent, model, tokens and price used. Neurix calculates from each task's prompt, assuming 5 calls with 800 answer tokens. Once a worker finishes a task, the estimate uses the average of what it actually spent.

Under **Personalizar a conta** (customize) you change the calls and tokens, or simulate the whole plan on another model. The simulation does not change the workers' model. Tasks that read many files cost more than the estimate.

When the limit is reached, the session stops. LangChain agents are checked after every answer. The programs on the PC only report spending at the end of a task, so the last one can go over the limit. Models without a known price (and Codex, which does not report cost) are not counted, and the screen says so.

## The plan folder

It lives in `Documents\Paradgma Ant\<name>-<id>` ([`[ant] folder`](configuration.md) changes the location). Plans from when the mode was called Aspael stay in `Documents\Paradgma Aspael`:

| File | Content |
|---|---|
| `rule.md` | The rules for all agents. Edit freely: it applies from the next task |
| `references/` | Put text files here for the agents to consult |
| `plan.md` | Goal, libraries, workers, execution and tasks |
| `claims.md` | Who took each task and when |
| `lanes.md` | Each worker's lane |
| `board.md` | The board: plan state and everything published |
| `results/T1.md` | The result of each task |
| `trabalho/` | The files produced, if you did not choose another folder |

You can edit `plan.md` by hand. Before each task Paradgma reads it and accepts: changing a queued task, marking `[x]` to skip it, and adding a line `- [ ] @worker: what to do (depende: T1)`. `rule.md` and the `references/` folder are yours: Paradgma only reads them. The other files are only copies: your changes to them are overwritten. Deleting the plan in the app keeps the folder.

## How it works

```
sincronizar_board ──► executar_agente (create_agent) ──┐
      ▲          └──► executar_cli    (program)    ────┤
      └────────────────────────────────────────────────┘
```

1. `sincronizar_board` reads `plan.md`, updates the database, claims the next task and builds the `despachar` prompt, with the rules, plan, lanes and the board.
2. The adapter for that AI runs, publishes on the board and saves the result to the database. The programs on the PC get the tools of the board and of the active MCPs from a local MCP server that only exists during the task.
3. The graph goes back to the start until the queue and the repetitions, the budget or the time run out, or you stop it.

The source of truth is the database: SQLite, or [Postgres](database.md) if you switch. `ant_tasks` keeps each task and its status; `ant_runs` keeps each attempt, with who did it, the round (`round`), the cost and how it ended. Repetition and end time are in `ant_projects` (`repeat_times`, `round` and `end_time`), and the order between workers in `ant_workers.after`. MCPs are in `mcp_servers`, and the ones chosen per worker in `ant_workers.mcps` (`null` = all that are on). The LangGraph state only mirrors the task number and the prompt, and there is no checkpointer. If the PC shuts down midway, **Continuar** releases the open claim and redoes that task. A unique index in the database prevents two open claims on the same task.

Code in `api/app/ant/`. To plug in another AI, add an adapter in `adapters.py`.
