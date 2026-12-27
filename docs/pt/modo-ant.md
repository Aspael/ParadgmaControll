# Modo Ant

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/ant-mode.md)</sub>

Em **Integrações › Ant** você descreve um objetivo, escolhe os agentes e o PC executa as tarefas, uma de cada vez. Os agentes trabalham em volta de um **quadro** compartilhado (arquitetura *blackboard*). Exige o aparelho liberado com o código do PC, como o chat.

<table>
<tr>
  <td align="center"><img src="../assets/telas/15-ant-formulario.webp" width="220" alt="O formulário"><br><sub>O formulário</sub></td>
  <td align="center"><img src="../assets/telas/16-ant-painel.webp" width="220" alt="Painel ao vivo"><br><sub>Painel ao vivo</sub></td>
  <td align="center"><img src="../assets/telas/17-mcp.webp" width="220" alt="MCPs"><br><sub>MCPs</sub></td>
</tr>
</table>

## O formulário

| Campo | Para que serve |
|---|---|
| Nome do plano | Em branco, usa o começo do objetivo |
| Objetivo | O que deve ficar pronto. Vai no prompt de todos os workers |
| Bibliotecas | Vão no prompt. O Paradgma não instala nada: se faltar alguma, o worker só consegue instalar com **Arquivos e comandos** ou **Acesso completo** |
| Referências | Links e notas, um por linha. Já entram publicados no quadro |
| Orquestrador | Divide o objetivo em tarefas, no botão **Pedir ao orquestrador**. Você revê a lista, ou escreve as tarefas à mão |
| Workers | Nome, papel, agente, modelo, lane (a pasta onde ele mexe) e **Só começa depois que encerrar**: os outros workers que precisam terminar antes |
| Tarefas | O que fazer, qual worker e de quais tarefas anteriores ela depende |
| Pasta e permissão | Uma pasta nova só do plano, ou uma de `[permissions]`. Veja [Permissões](#permissões) |
| Limite de gasto | Por sessão, em US$. Uma sessão é cada toque em **Iniciar** ou **Continuar** |
| Repetir (vezes) | De 1 a 100. Quantas vezes o plano inteiro roda. Veja [Repetição, horário e ordem](#repetição-horário-e-ordem) |
| Terminar até | A hora, no relógio do PC, em que a sessão para |

### Importar um arquivo Markdown

O botão **Importar Markdown**, ao lado de **Novo plano**, mostra o modelo, lê o `.md` que você escolher e preenche o formulário:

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

Só o texto do objetivo é necessário. As bibliotecas e referências também podem vir em seções. Em qualquer outro `.md`, o texto vira o objetivo e as caixinhas `- [ ]` viram tarefas. O `plan.md` de um plano antigo também serve.

## Repetição, horário e ordem

- **Repetir**: cada passada por todas as tarefas é uma rodada. Quando todas ficam prontas, elas voltam para a fila e a próxima rodada começa. O quadro continua o mesmo, então uma rodada aproveita o que a anterior descobriu. As tarefas com aprovação pedem de novo. Se uma tarefa falhar ou ficar bloqueada, o plano para naquela rodada.
- **Terminar até**: na hora marcada o PC para a sessão, mesmo no meio de uma tarefa, que volta para a fila. Se a hora já passou quando você inicia, vale a do dia seguinte. **Continuar** retoma dali.
- **Só começa depois que encerrar**: o worker espera os outros terminarem todas as tarefas da rodada. É diferente do **Depois de** das tarefas, que espera só uma. O Paradgma não aceita um plano em que dois workers esperem um pelo outro.

A repetição e o horário podem ser mudados num plano parado. O limite de gasto vale para a sessão, somando as rodadas, e o orçamento já multiplica pelas que faltam.

## O quadro

Os agentes não conversam entre si. Cada um lê o que já foi publicado, faz a sua tarefa e publica o que descobriu:

```
coletor ──► dado ──► analista ──► padrao ──► relator ──► conclusao
                     (todos leem e publicam no mesmo quadro)
```

Os tipos são `dado`, `padrao`, `conclusao`, `decisao` e `referencia`. Cada publicação tem número, autor e as publicações em que se baseou. No fim de cada tarefa, o Paradgma publica o resumo do worker como `resultado`.

Todos os agentes, inclusive os do Ollama, recebem as mesmas ferramentas:

| Ferramenta | O que faz |
|---|---|
| `consultar_quadro` | Lê o quadro, com filtro por tipo, texto ou número |
| `publicar_no_quadro` | Publica uma descoberta e cita em quais se baseou |
| `ler_documento` | Lê `rule.md`, `plan.md`, `board.md` e os arquivos de `references/` |
| `bloquear_tarefa` | Para a tarefa e diz o que falta. Ela vai para **Bloqueado** com o motivo |
| `abrir_programa` · `abrir_site` | Abre um programa do Menu Iniciar, ou um site, na tela do PC. Só a partir de **Arquivos e comandos** |

As ferramentas de arquivo e o terminal mudam: os programas do PC usam os próprios, e o LangChain recebe listar, ler, escrever e `executar_comando`. Modelo do Ollama que não usa ferramentas escreve as descobertas na resposta (`DADO: ...`), e o Paradgma as publica.

### Memória nativa é cache

Claude Code, Codex e OpenCode têm memória própria. Aqui ela é só cache: na mesma sessão do plano, o worker retoma a conversa anterior para gastar menos, mas o prompt sempre leva as regras, o plano e o quadro. Se a conversa sumir, a tarefa recomeça sem ela. Quando a memória discorda do quadro, a regra é valer o quadro.

## Agentes

Cada worker usa **um** agente, então uma tarefa nunca tem dois laços disputando:

- **LangChain (`create_agent`)**: Ollama, Anthropic ou OpenAI. A chave das duas últimas fica em `PARADGMA_ANTHROPIC_API_KEY` ou `PARADGMA_OPENAI_API_KEY` no Windows.
- **Programas do PC**: Claude Code, Codex ou OpenCode, com o login que já têm.

## Permissões

| Nível | O que os workers fazem sem perguntar |
|---|---|
| Só leitura | Leem os arquivos da pasta |
| Editar arquivos | Criam e alteram arquivos da pasta |
| **Arquivos e comandos** (já vem escolhido) | Também usam o terminal, abrem programas e sites e, no Claude Code, Codex e OpenCode, usam a internet |
| Acesso completo | Tudo isso em qualquer pasta. Só aparece se estiver ligado no painel do PC, em **Configuração › Integrações** |

Dá para mudar a permissão de um plano parado. Se uma tarefa parou por falta de terminal, mude para **Arquivos e comandos** e toque em **Continuar**. Para desligar esse nível, use `allow_commands = false` em `[ant]`.

## MCPs

MCP é um jeito padrão de dar ferramentas a uma IA. A aba **Integrações › MCP** mostra os disponíveis, para que servem, as ferramentas de cada um e a chave de ligar. Os ligados valem para todos os agentes, inclusive os do Ollama.

| MCP | Para que serve | Vem | Pede comandos |
|---|---|---|---|
| Memória | Lê e registra decisões e lições no `lessons.md`, que vale para todos os planos | Ligado | Não |
| Páginas da web (fetch) | Baixa páginas e APIs públicas (só GET) e entrega o texto | Ligado | Sim |
| Tailscale | Lista os aparelhos da tailnet e testa se respondem. Só consulta | Desligado | Não |
| Playwright | Controla o Edge do PC, sem janela: abre sites, clica, preenche. Precisa do Node.js 20 ou mais novo e usa bastante memória | Desligado | Sim |

Os que pedem comandos só funcionam em planos com **Arquivos e comandos** ou **Acesso completo**. No formulário do plano, em **Mais opções** do worker, dá para escolher quais MCPs ele usa.

O `lessons.md` fica em `Documentos\Paradgma Ant` (ou na pasta de `[ant] folder`), fora das pastas dos planos. Pode ser editado à mão: cada item começa com `## data · tipo · título`, e o tipo é `decisao` ou `licao`.

### Adicionar outro

Toque em **Adicionar MCP** e diga o nome, para que serve e:

- **Programa no PC**: o comando que o site do MCP manda usar, como `npx -y @upstash/context7-mcp`; ou
- **Endereço**: a URL `https://` de um MCP por HTTP (streamable). `http://` só vale no próprio PC. MCPs que pedem login pelo navegador (OAuth) não funcionam.

Se ele pede uma chave, crie uma variável de ambiente no Windows, reabra o Paradgma e escreva só o **nome** dela. Num endereço, a variável é enviada como `Authorization: Bearer`.

O Paradgma abre o MCP, lê as ferramentas e liga. Se falhar, ele fica desligado com o motivo. Se o MCP ganhar ferramentas depois, desligue e ligue para atualizar a lista.

## Pedir mais ao orquestrador

No plano salvo, **Pedir ao orquestrador** lê o plano, o quadro e as tarefas paradas e sugere o que falta. Você pode escrever o que quer. As tarefas só entram se você tocar em **Acrescentar**.

## Painel ao vivo

Com uma sessão em execução, um ícone com o progresso aparece no topo do app. Ele abre o painel, que também está no botão **Abrir painel ao vivo** de cada plano:

| Aba | O que mostra |
|---|---|
| Kanban | **Livre**, **Em execução**, **Aguardando aprovação**, **Bloqueado** (com o motivo) e **Feito**, com tentativas e custo de cada tarefa |
| Agentes | O que cada agente está fazendo, o custo por modelo e a estimativa do Neurix para o que falta |
| Eventos | Tudo o que aconteceu, na hora |
| Runs | Cada tentativa: quem fez, tokens, custo, estado e resposta |

Marque **Pedir minha aprovação antes de executar** numa tarefa para ela esperar o seu toque. Enquanto isso, as outras continuam. Se você recusar, ela fica bloqueada até a próxima sessão, que pergunta de novo.

| Rota | Resposta |
|---|---|
| `GET /api/sessions/{id}/painel` | Resumo somado pelo banco (`COUNT` e `SUM`). O `{id}` é o do plano |
| `GET /api/sessions/{id}/events` | SSE: `task.update`, `approval.request`, `session.update`, `log` e `progress` (só o gasto mudou). Reconecta de onde parou |
| `GET /api/sessions/{id}/runs` | As tentativas, da mais nova para a mais antiga |
| `POST /api/sessions/{id}/tasks/{n}/approval` | `{"approved": true}` ou `false` |
| `GET /api/sessions/active` | O painel da sessão em execução, ou `null` |

## Orçamento

O botão **Calcular orçamento** mostra o total e, em cada tarefa, o agente, o modelo, os tokens e o preço usados na conta. O Neurix calcula pelo prompt de cada tarefa, supondo 5 chamadas de 800 tokens de resposta. Depois que um worker conclui uma tarefa, a conta passa a usar a média do que ele gastou.

Em **Personalizar a conta** você muda as chamadas e os tokens, ou simula o plano inteiro em outro modelo. A simulação não troca o modelo dos workers. Tarefas que leem muitos arquivos custam mais que a estimativa.

Ao chegar no limite, a sessão para. Os agentes do LangChain são conferidos a cada resposta. Os programas do PC só informam o gasto no fim da tarefa, então a última pode passar do limite. Modelos sem preço conhecido (e o Codex, que não informa custo) não entram na conta, e a tela avisa.

## A pasta do plano

Fica em `Documentos\Paradgma Ant\<nome>-<id>` ([`[ant] folder`](configuracao.md) muda o lugar). Planos de quando o modo se chamava Aspael continuam em `Documentos\Paradgma Aspael`:

| Arquivo | Conteúdo |
|---|---|
| `rule.md` | As regras de todos os agentes. Edite à vontade: vale a partir da próxima tarefa |
| `references/` | Coloque aqui arquivos de texto para os agentes consultarem |
| `plan.md` | Objetivo, bibliotecas, workers, execução e tarefas |
| `claims.md` | Quem pegou cada tarefa e quando |
| `lanes.md` | A faixa de cada worker |
| `board.md` | O quadro: estado do plano e tudo o que foi publicado |
| `results/T1.md` | O resultado de cada tarefa |
| `trabalho/` | Os arquivos feitos, se você não escolheu outra pasta |

O `plan.md` pode ser editado à mão. Antes de cada tarefa o Paradgma lê o arquivo e aceita: mudar uma tarefa que está na fila, marcar `[x]` para pular e acrescentar uma linha `- [ ] @worker: o que fazer (depende: T1)`. O `rule.md` e a pasta `references/` são seus: o Paradgma só lê. Os outros arquivos são só cópia: o que você mudar neles é refeito. Apagar o plano no app mantém a pasta.

## Como funciona

```
sincronizar_board ──► executar_agente (create_agent) ──┐
      ▲          └──► executar_cli    (programa)   ────┤
      └────────────────────────────────────────────────┘
```

1. `sincronizar_board` lê o `plan.md`, atualiza o banco, reserva a próxima tarefa (claim) e monta o prompt `despachar`, com regras, plano, lanes e o quadro.
2. O adaptador daquela IA roda, publica no quadro e grava o resultado no banco. Os programas do PC recebem as ferramentas do quadro e dos MCPs ligados por um servidor MCP local, que só existe durante a tarefa.
3. O grafo volta ao início, até acabar a fila e as repetições, o orçamento ou o tempo, ou você parar.

A fonte da verdade é o banco: SQLite, ou [Postgres](banco-de-dados.md) se você trocar. `ant_tasks` guarda cada tarefa e o estado dela; `ant_runs` guarda cada tentativa, com quem fez, a rodada (`round`), o custo e como terminou. A repetição e o horário ficam em `ant_projects` (`repeat_times`, `round` e `end_time`), e a ordem entre os workers em `ant_workers.after`. Os MCPs ficam em `mcp_servers`, e os escolhidos por worker em `ant_workers.mcps` (`null` = todos os ligados). O state do LangGraph só espelha o número da tarefa e o prompt, e não há checkpointer. Se o PC desligar no meio, **Continuar** solta a claim aberta e refaz aquela tarefa. Um índice único no banco impede duas claims abertas na mesma tarefa.

Código em `api/app/ant/`. Para ligar outra IA, acrescente um adaptador em `adapters.py`. Os MCPs ficam em `api/app/mcps/`.
