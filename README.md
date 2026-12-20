<p align="center">
  <img src="docs/assets/banner-pt.svg" alt="Paradgma: controle o seu PC pelo celular, com IA e com segurança" width="100%">
</p>

<p align="center">
  <img src="docs/assets/flags/br.svg" height="14" alt=""> <b>Português</b> &nbsp;·&nbsp; <a href="README.en.md"><img src="docs/assets/flags/us.svg" height="14" alt=""> English</a>
</p>

<p align="center">
  <img src="docs/assets/readme/badge-windows.svg" alt="Windows 10 e 11" height="30">
  <img src="docs/assets/readme/badge-opensource-pt.svg" alt="open source" height="30">
</p>

<p align="center">
  <img src="docs/assets/readme/tagline-pt.svg" width="100%" alt="O seu computador, no bolso.">
</p>

<p align="center">
O <b>Paradgma</b> transforma o smartphone num controle remoto inteligente para o PC.<br>
Acompanhe o computador, resolva problemas e peça tarefas em linguagem natural, de onde estiver,<br>
sem expor nada na internet.
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

<table>
<tr>
<td width="300" align="center"><img src="docs/assets/demo.webp" width="270" alt="Animação das telas do app"></td>
<td>

### O que dá para fazer

- **Ver a saúde do PC**: CPU, memória, disco, bateria e temperatura, com alertas explicados em linguagem simples
- **Cuidar dos programas**: ver o que está aberto, abrir programas e fechar o que travou
- **Comandos rápidos**: volume, bloquear, capturar a tela, suspender e desligar
- **Ver a tela do PC** ao vivo, com chat entre o celular e quem está no computador
- **Pedir para a IA**: "abra o Chrome e pesquise receitas de bolo"
- **Acompanhar agentes de IA** como Claude Code e OpenCode rodando no PC
- **Terminal remoto** (opcional), liberado por uma senha gerada no próprio PC

</td>
</tr>
</table>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Para que serve

O PC fica ligado fazendo coisas importantes enquanto você está longe dele. O Paradgma deixa você **ver e agir pelo celular**:

| Situação | Com o Paradgma |
|---|---|
| Saiu de casa e esqueceu o PC ligado | Bloqueie, suspenda ou desligue pelo celular |
| Um download, uma renderização ou um treino de IA está rodando | Acompanhe CPU, memória e temperatura de onde estiver |
| O computador ficou lento ou um programa travou | Veja o que está pesando e feche o programa com um toque |
| Precisa conferir algo na tela do PC | Veja a tela ao vivo, só para olhar, sem risco de clicar errado |
| Está no sofá e quer abrir algo no PC | Peça para a IA ou abra o programa pela lista |
| Deixou um agente de IA programando | Veja se o Claude Code ou o OpenCode ainda está trabalhando |

E tudo isso **sem abrir portas no roteador** e **sem deixar o PC visível na internet**.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Para quem é

- **Estudantes e desenvolvedores** que deixam builds, testes, downloads ou treinos rodando no PC.
- **Quem usa agentes de IA** (Claude Code, OpenCode, LangGraph) e quer acompanhar o trabalho longe da mesa.
- **Gamers e criadores de conteúdo** que querem desligar o PC depois de um download ou de uma renderização.
- **Quem usa o PC como servidor em casa** e precisa de uma visão rápida do que está acontecendo.
- **Quem se preocupa com privacidade** e não quer o computador exposto na internet.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Como funciona

<p align="center">
  <img src="docs/assets/readme/how-it-works-pt.svg" width="100%" alt="Celular, rede privada do Tailscale e PC">
</p>

1. **Instale no PC.** O Paradgma roda no seu computador com Windows.
2. **Conecte o celular** à sua rede privada do Tailscale e abra o endereço do PC no navegador. O Paradgma roda no navegador: no celular, só o app do Tailscale é necessário.
3. **Pareie uma vez** digitando um código de 8 letras que aparece no PC, como um código de verificação em duas etapas.
4. **Pronto:** de casa, do trabalho ou no 4G, o celular vira o controle do computador.

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Segurança em primeiro lugar

Um programa que controla o computador precisa ser confiável. Por isso o Paradgma foi pensado assim desde o início:

- **Nada exposto na internet.** Só os seus aparelhos, na sua rede privada, chegam ao PC, sempre com HTTPS.
- **Só aparelhos pareados.** Cada celular entra uma vez, com um código que vale 5 minutos e só pode ser usado uma vez.
- **A IA não age sozinha.** Ela só usa ações pré-definidas e verificadas pelo código, e as ações sensíveis pedem a sua confirmação no celular.
- **Protegido contra truques na IA.** Nomes de programas e páginas são tratados como dados, nunca como ordens.
- **Nunca em silêncio.** Quando a tela ou o terminal do PC estão sendo usados de longe, o PC mostra um aviso.
- **Terminal só com autorização.** Vem desligado e cada acesso exige uma senha gerada no próprio PC.

Quer os detalhes? Veja o [modelo de segurança completo](docs/pt/seguranca.md).

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Stack de tecnologia

Tudo roda no seu PC: um servidor em Python serve o app do celular e a API no mesmo endereço, e o Tailscale leva esse endereço, com HTTPS, só até os seus aparelhos.

<p align="center">
  <img src="docs/assets/readme/stack-pt.svg" width="100%" alt="Stack de tecnologia: Python, FastAPI, SQLite, pywinpty, uv, Next.js, React, TypeScript, Tailwind CSS, xterm.js, Tailscale, OpenAI e Anthropic">
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Telas

<table>
<tr>
  <td align="center" width="25%"><img src="docs/assets/telas/01-inicio.webp" width="180" alt="Início"><br><sub>Início</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/02-metricas.webp" width="180" alt="Métricas"><br><sub>Saúde do PC e análise da IA</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/03-processos.webp" width="180" alt="Processos"><br><sub>O que está rodando</sub></td>
  <td align="center" width="25%"><img src="docs/assets/telas/04-parar.webp" width="180" alt="Confirmação"><br><sub>Confirmação antes de fechar</sub></td>
</tr>
<tr>
  <td align="center"><img src="docs/assets/telas/05-programas.webp" width="180" alt="Programas"><br><sub>Programas instalados</sub></td>
  <td align="center"><img src="docs/assets/telas/06-ferramentas.webp" width="180" alt="Ferramentas"><br><sub>Comandos rápidos</sub></td>
  <td align="center"><img src="docs/assets/telas/08-ver-tela.webp" width="180" alt="Ver tela"><br><sub>Ver a tela + chat</sub></td>
  <td align="center"><img src="docs/assets/telas/14-terminal.webp" width="180" alt="Terminal remoto"><br><sub>Terminal remoto</sub></td>
</tr>
<tr>
  <td align="center"><img src="docs/assets/telas/09-conversa.webp" width="180" alt="Mini conversa"><br><sub>Pedidos para a IA</sub></td>
  <td align="center"><img src="docs/assets/telas/10-agentes.webp" width="180" alt="Agentes"><br><sub>Agentes de IA no PC</sub></td>
  <td align="center"><img src="docs/assets/telas/11-ajustes.webp" width="180" alt="Ajustes"><br><sub>Ajustes e temas</sub></td>
  <td align="center"><img src="docs/assets/telas/12-tema-carmesim.webp" width="180" alt="Tema Carmesim"><br><sub>Tema Carmesim</sub></td>
</tr>
</table>

<sub>Telas do modo demonstração, com dados simulados. Também há o tema AMOLED, preto puro, para telas OLED.</sub>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Para onde vamos

| Versão | O que chega |
|---|---|
| **v0.1** (MVP, em desenvolvimento) | Saúde do PC, programas, comandos rápidos, ver a tela, terminal remoto e pedidos simples para a IA |
| **v0.2** | Organizar arquivos, enviar arquivos para o celular, reiniciar o PC e mais provedores de IA |
| **v0.3** | Vários agentes trabalhando juntos em tarefas longas e acompanhamento ao vivo |
| **v0.4** | Memória do PC, ambientes de trabalho e integração com Claude Code, OpenCode e MCP |
| **v0.5** | Linux e macOS |

A visão completa está em [Ideia](docs/pt/ideia.md).

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Comece agora

Você precisa de um **PC com Windows 10 ou 11**, um **smartphone** e uma conta gratuita do **[Tailscale](https://tailscale.com)**. A IA funciona com **OpenAI** ou **Anthropic**.

<p>
  <a href="docs/pt/instalacao.md"><b>Guia de instalação</b></a> ·
  <a href="docs/pt/funcionalidades.md"><b>Funcionalidades em detalhe</b></a> ·
  <a href="docs/pt/README.md"><b>Toda a documentação</b></a>
</p>

<p align="center"><img src="docs/assets/readme/divider.svg" width="100%" alt=""></p>

## Documentação

| | |
|---|---|
| [Instalação e uso](docs/pt/instalacao.md) | Requisitos, instalação, comandos principais e configuração básica |
| [Funcionalidades](docs/pt/funcionalidades.md) | O que cada tela faz, em detalhe |
| [Tailscale](docs/pt/tailscale.md) | Acesso pelo celular de qualquer lugar, passo a passo |
| [Comandos](docs/pt/comandos.md) | Todos os comandos `paradgma` |
| [Configuração](docs/pt/configuracao.md) | Todas as opções do `api/config.toml` |
| [Segurança](docs/pt/seguranca.md) | Modelo de ameaças, defesas e checklist |
| [Arquitetura](docs/pt/arquitetura.md) | Como o código é organizado |
| [MVP](docs/pt/mvp.md) e [Ideia](docs/pt/ideia.md) | A primeira versão e a visão completa do produto |
