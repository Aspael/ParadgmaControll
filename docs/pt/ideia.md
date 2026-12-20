# ParadgmaControll

<sub>[Índice](README.md) · Português · [English](../en/idea.md)</sub>

**Controle seu computador de qualquer lugar. Envie comandos pelo smartphone e deixe a inteligência artificial executar as tarefas e programe aonde quiser**

O ParadgmaControll é um projeto open source de automação e gerenciamento de computadores utilizando inteligência artificial e arquitetura multiagente.

A proposta é transformar o smartphone em uma interface de controle inteligente para o computador. O usuário envia solicitações em linguagem natural, enquanto o ParadgmaControll interpreta os objetivos, planeja as operações e executa as tarefas diretamente na máquina.

Mais do que executar comandos individuais, o ParadgmaControll busca permitir a delegação de tarefas completas, utilizando agentes especializados, ferramentas locais e planejamento autônomo.

## Visão geral

O ParadgmaControll foi pensado para oferecer uma experiência simples:

1. Instale o ParadgmaControll no computador.
2. Configure seu provedor de inteligência artificial.
3. Escolha o método de conexão: Tailscale ou rede local.
4. Inicie o ParadgmaControll no computador.
5. Acesse a interface pelo navegador do smartphone.
6. Envie solicitações em linguagem natural.
7. Acompanhe o planejamento e a execução das tarefas.

**O smartphone funciona como interface de controle. O computador recebe as solicitações e executa as operações.**

## Como utilizar pelo smartphone?

Depois de configurar a conexão, basta abrir o endereço do ParadgmaControll pelo navegador do celular.

Não é necessário instalar uma aplicação mobile dedicada.

O usuário poderá solicitar operações como:

### Informações do computador

- Analise as configurações do meu PC.
- Quanto de memória RAM estou utilizando?
- Quanto espaço tenho disponível no disco?
- Qual é o modelo do meu processador?
- Consulte o consumo atual de CPU.
- Mostre os processos em execução.

### Aplicativos

- Abra o Firefox.
- Abra o Visual Studio Code.
- Feche o Discord.
- Mostre os aplicativos em execução.
- Abra determinado programa.

### Navegador

- Acesse o YouTube.
- Abra meu GitHub.
- Pesquise informações sobre Python.
- Acesse um endereço específico.
- Realize uma pesquisa na internet.

### Arquivos

- Procure arquivos PDF na pasta Downloads.
- Encontre os maiores arquivos do computador.
- Organize os arquivos de determinada pasta.
- Localize um projeto pelo nome.
- Identifique arquivos duplicados.

### Sistema

- Tire uma captura de tela.
- Verifique minha conexão com a internet.
- Consulte o nível da bateria.
- Verifique o espaço disponível nos discos.
- Analise os recursos utilizados pelo sistema.

*As operações disponíveis dependerão das ferramentas implementadas, do sistema operacional e das permissões concedidas.*

## Métodos de conexão

O ParadgmaControll oferece dois métodos de conexão entre o smartphone e o computador.

### 1. Tailscale — Conexão remota

O Tailscale é o método recomendado para quem deseja controlar o computador de qualquer lugar.

Ele cria uma rede privada entre os dispositivos, permitindo acessar o ParadgmaControll mesmo quando o smartphone e o computador estão conectados a redes diferentes.

**Configuração:**

1. Instale o [Tailscale](https://tailscale.com/) no computador.
2. Instale o Tailscale no smartphone.
3. Entre na mesma conta nos dois dispositivos.
4. Inicie o Tailscale em ambos.
5. Ative MagicDNS e certificados HTTPS no painel do Tailscale.
6. Inicie o ParadgmaControll no computador e publique-o na tailnet com `tailscale serve --bg 8000`.
7. Abra o navegador do smartphone e acesse o endereço HTTPS do computador na tailnet.

Exemplo:

```text
https://meu-pc.minha-tailnet.ts.net
```

O ParadgmaControll escuta apenas em `127.0.0.1`; quem o expõe, com HTTPS e somente dentro da tailnet, é o `tailscale serve`. Detalhes em [seguranca.md](seguranca.md#1-rede).

**Exemplo de utilização:**

Você está fora de casa, utilizando os dados móveis do smartphone. Seu computador permanece ligado em casa e conectado à internet.

Você acessa o ParadgmaControll pelo navegador, envia um comando e o computador executa a tarefa remotamente.

Não é necessário que os dispositivos estejam conectados à mesma rede Wi-Fi.

### 2. Rede local — Sem Tailscale

Caso não queira utilizar o Tailscale, também será possível acessar o ParadgmaControll diretamente pela rede local.

Nesse método, o computador e o smartphone precisam estar conectados à mesma rede Wi-Fi ou LAN.

**Configuração:**

1. Conecte o computador e o smartphone à mesma rede.
2. Habilite o modo LAN na configuração (`network.mode = "lan"`) e configure um certificado HTTPS.
3. Inicie o ParadgmaControll no computador.
4. Acesse o endereço HTTPS do computador pelo navegador do smartphone.

Exemplo:

```text
https://192.168.1.100:8000
```

O endereço IP e a porta são exemplos. O HTTPS é obrigatório porque o cookie de sessão é `Secure`: sem certificado, o login não funciona.

**Limitação:** sem Tailscale, a conexão funciona somente dentro da rede local. Se você sair de casa e utilizar dados móveis, não conseguirá acessar o computador por esse método.

### Comparação dos métodos

| Recurso | Tailscale | Rede local |
|---|---|---|
| Acesso pelo smartphone | Sim | Sim |
| Acesso remoto | Sim | Não |
| Mesma rede Wi-Fi | Não | Sim |
| Internet móvel | Sim | Não |
| Instalação adicional | Tailscale | Não |
| Comunicação privada | Sim | Depende da rede |

## Autonomous PC — Delegação inteligente de tarefas

Um dos principais objetivos do ParadgmaControll é permitir que o usuário delegue tarefas completas ao computador.

Em vez de executar comandos individuais, o sistema poderá interpretar objetivos, criar planos e coordenar agentes para realizar operações.

**Exemplo de solicitação:**

> Encontre meu projeto Steam Agent, abra no Visual Studio Code, analise o código e identifique possíveis problemas.

O ParadgmaControll poderá organizar a execução:

1. Localizar o projeto.
2. Analisar a estrutura dos arquivos.
3. Abrir o projeto no editor.
4. Executar verificações disponíveis.
5. Identificar possíveis problemas.
6. Consolidar os resultados.
7. Apresentar um relatório ao usuário.

A execução deve ser acompanhada por mecanismos de validação, permissões e confirmação quando necessário.

## Task Planner — Planejamento de tarefas

O Task Planner transforma solicitações em etapas organizadas antes da execução.

Cada tarefa poderá conter:

- Objetivo principal.
- Etapas de execução.
- Agentes responsáveis.
- Ferramentas necessárias.
- Dependências entre operações.
- Estado de execução.
- Resultado esperado.

Isso permite acompanhar o progresso e identificar em qual etapa ocorreu uma falha.

## Arquitetura Multi-Agent

O ParadgmaControll utiliza uma arquitetura multiagente com agentes especializados em diferentes responsabilidades.

| Agente | Papel | Responsabilidade |
|---|---|---|
| ASPAEL | Supervisor | Interpreta solicitações, distribui tarefas e supervisiona os demais agentes. |
| URIEL | Planner | Organiza objetivos em etapas executáveis. |
| MARIEL | System | Consulta informações e recursos do computador. |
| GABRIEL | App | Gerencia aplicativos. |
| RAZIEL | Browser | Automatiza operações no navegador. |
| ZADKIEL | File | Localiza e gerencia arquivos e pastas. |
| HANIEL | Network | Realiza diagnósticos e consultas de rede. |

Convenção de nomes: cada agente tem um nome próprio terminado em **-el**. O papel funcional (Supervisor, Planner, System...) continua sendo usado no código e na documentação técnica.

Os agentes poderão colaborar, compartilhar resultados e delegar subtarefas conforme a necessidade da operação.

## Workspaces — Ambientes especializados

O ParadgmaControll poderá disponibilizar ambientes organizados por finalidade.

| Workspace | Responsabilidade |
|---|---|
| Developer | Projetos, código, Git e IDEs. |
| System Admin | Processos, recursos e configurações do PC. |
| File Manager | Arquivos, diretórios e organização. |
| Research | Pesquisas, navegador e coleta de informações. |
| Automation | Execução e gerenciamento de automações. |

Cada workspace poderá possuir ferramentas, agentes, contexto e permissões específicos.

## PC Memory — Memória contextual

A proposta de memória contextual permite que o ParadgmaControll mantenha informações relevantes sobre tarefas e projetos anteriores.

Exemplo:

> Continue o trabalho que comecei ontem no projeto Steam Agent.

O sistema poderá recuperar o contexto autorizado, identificar o estado anterior do trabalho e preparar a continuação da tarefa.

A memória deve ser controlável pelo usuário, permitindo consultar e excluir informações armazenadas.

## Live PC Monitoring — Monitoramento do computador

O usuário poderá acompanhar informações do computador diretamente pelo smartphone.

Entre as informações previstas:

- Utilização de CPU.
- Consumo de memória RAM.
- Espaço disponível em disco.
- Processos ativos.
- Aplicativos em execução.
- Estado da conexão.
- Histórico de operações.

O objetivo é oferecer visibilidade sobre o computador mesmo quando o usuário estiver distante da máquina.

## Permission Center — Controle de permissões

Como o ParadgmaControll executa operações diretamente no computador, o controle de permissões é fundamental.

O sistema deverá permitir definir quais operações podem ser executadas automaticamente e quais exigem autorização.

Exemplos:

| Operação | Política sugerida |
|---|---|
| Consultar informações do PC | Permitida |
| Abrir aplicativos | Permitida |
| Consultar arquivos | Permitida conforme permissões |
| Modificar arquivos | Exigir autorização conforme política |
| Excluir arquivos | Exigir confirmação |
| Executar comandos administrativos | Exigir confirmação |
| Desligar o computador | Exigir confirmação |

O usuário deve ter controle sobre as ações executadas pelos agentes.

## Execution History — Histórico de execução

Cada tarefa deverá possuir um registro de execução.

Informações previstas:

- Solicitação original.
- Plano de execução.
- Agentes envolvidos.
- Ferramentas utilizadas.
- Operações realizadas.
- Arquivos modificados.
- Erros encontrados.
- Resultado final.

Também é desejável implementar mecanismos de recuperação e reversão para operações compatíveis.

## Compatibilidade com provedores de IA

O ParadgmaControll foi pensado para permitir integração com diferentes provedores de modelos de linguagem.

**Provedores previstos:**

- OpenAI
- Anthropic
- Google Gemini
- OpenRouter
- Ollama
- APIs compatíveis com OpenAI

A disponibilidade dependerá das integrações implementadas e da configuração utilizada.

## Integração com ambientes de agentes

O projeto também considera a possibilidade de integração com diferentes frameworks e ambientes de desenvolvimento de agentes.

- OpenCode
- Claude Code
- LangGraph
- Agentes personalizados em Python

OpenCode e Claude Code são integrações opcionais, não requisitos para as funcionalidades básicas de controle do computador.

## Arquitetura proposta

A arquitetura do ParadgmaControll é organizada em camadas independentes.

```text
                 SMARTPHONE / BROWSER
                          |
                          v
                 PARADGMACONTROLL INTERFACE (WEB MOBILE-FIRST)
                          |
                          v
                    API LAYER
                          |
                AUTHENTICATION
                PERMISSION SYSTEM
                          |
                          v
                ORCHESTRATOR AGENT
                          |
                    TASK PLANNER
                          |
             +------------+------------+
             |            |            |
             v            v            v
         SYSTEM        BROWSER        FILE
         AGENT          AGENT        AGENT
             |            |            |
             +------------+------------+
                          |
                          v
                 LOCAL EXECUTION ENGINE
                          |
                          v
                    COMPUTER
```

A comunicação entre smartphone e computador poderá ocorrer por Tailscale ou pela rede local.

O mecanismo de execução local será responsável por disponibilizar ferramentas e operações autorizadas aos agentes.

## Segurança

A segurança é um requisito importante porque o ParadgmaControll permite que agentes executem operações diretamente no computador.

Medidas previstas:

- Autenticação de usuários.
- Controle de permissões.
- Validação das solicitações.
- Proteção de credenciais e chaves de API.
- Limitação de requisições.
- Registro de operações.
- Restrições de execução de comandos.
- Proteção contra prompt injection.
- Confirmação para operações sensíveis.
- Isolamento de ferramentas quando aplicável.

O acesso remoto não deve significar acesso irrestrito ao computador.

## Requisitos de funcionamento

Para utilizar o ParadgmaControll:

- Computador com sistema operacional compatível.
- ParadgmaControll instalado e em execução.
- Smartphone ou navegador.
- Conexão de rede entre os dispositivos.
- Tailscale para acesso remoto ou rede local compartilhada.
- Provedor de IA configurado para funcionalidades que dependem de modelos de linguagem.

**Importante:** o computador precisa permanecer ligado, conectado à rede e com o ParadgmaControll em execução para receber solicitações.

## Objetivo do projeto

O ParadgmaControll busca transformar computadores em ambientes de execução controlados por inteligência artificial.

A proposta é permitir que usuários deleguem tarefas, coordenem agentes especializados e acompanhem operações diretamente pelo smartphone, sem precisar interagir fisicamente com o computador.

Mais do que um terminal remoto ou uma ferramenta de automação, o objetivo é construir uma plataforma de gerenciamento inteligente do computador.

**Instale no PC. Conecte pelo smartphone. Envie comandos. O ParadgmaControll planeja e executa.**

---

## Licença

Projeto open source.

Consulte as informações de licenciamento disponíveis neste repositório.
