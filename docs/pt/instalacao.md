# Instalação e uso

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/installation.md)</sub>

Como o Paradgma funciona por dentro, o que instalar, como instalar e o básico do dia a dia. Para a apresentação do projeto, veja o [README](../../README.md).

## Como funciona por dentro

O **PC é o servidor** e o **smartphone é o controle remoto**. Os dois conversam pelo **Tailscale**, uma rede privada e criptografada entre os seus aparelhos.

```text
  SMARTPHONE (cliente)                          PC (servidor, Windows)
  ┌─────────────────────┐                       ┌──────────────────────────────────┐
  │ navegador           │   tailnet (Tailscale) │ Tailscale  :443  HTTPS           │
  │ https://meu-pc.     │ ────────────────────▶ │   │  tailscale serve             │
  │   tailXXXX.ts.net   │  criptografada, só    │   ▼                              │
  │                     │  aparelhos da sua     │ Paradgma 127.0.0.1:8000          │
  │ métricas, programas,│  conta                │   ├── app (interface)            │
  │ ferramentas, chat   │ ◀──────────────────── │   ├── API (FastAPI)              │
  └─────────────────────┘     respostas         │   └── IA + ferramentas tipadas   │
                                                └──────────────────────────────────┘
```

1. No **PC**, o Paradgma escuta **só em `127.0.0.1`**: nenhum aparelho da rede o alcança diretamente.
2. O **Tailscale** publica esse serviço com **HTTPS dentro da sua tailnet** (`tailscale serve`). Nenhuma porta é aberta no roteador.
3. No **smartphone**, com o Tailscale ligado, você abre `https://meu-pc.tailXXXX.ts.net` e controla o PC de qualquer lugar (Wi-Fi ou dados móveis).
4. Pedidos à IA viram **ferramentas tipadas** no PC, sempre passando pelas regras de permissão; ações sensíveis pedem confirmação no celular.

> **Por que Tailscale?** O que importa num programa que controla o PC é: **nada exposto na internet**, **ninguém no meio lendo o tráfego** e **HTTPS válido sem domínio próprio**. O `tailscale serve` cumpre os três. [Comparação com NetBird, Headscale, ZeroTier, WireGuard, Cloudflare Tunnel e ngrok](tailscale.md#por-que-tailscale-comparação-com-as-alternativas).

## Requisitos

**Pelo instalador (recomendado):** só o **Windows 10 ou 11 (64 bits)** e o **[Tailscale](https://tailscale.com/download)**. O Paradgma.exe já traz o Python, o app do celular e o painel; o WebView2, que mostra o painel, já vem no Windows 11 (no Windows 10, a Microsoft o instala pelo Windows Update ou pelo [instalador do WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)).

**Pelo código-fonte** (para desenvolver), os **três são obrigatórios** no PC servidor:

| Programa | Para quê | Sem ele |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Instala o Python e roda a API (FastAPI) e o comando `paradgma` | O servidor não inicia |
| [Node.js](https://nodejs.org/) (LTS) | **Compila o app do celular** (Next.js) e roda o `npm run dev` | O servidor sobe só com a API: o celular abre uma página vazia |
| [Tailscale](https://tailscale.com/download) | Acesso privado pelo celular, com HTTPS | Só dá para usar no próprio PC |

> [!IMPORTANT]
> O Node.js **não fica rodando** no uso diário (quem atende o celular é a API em Python), mas **é necessário**: sem ele o app do celular não é compilado. Depois de atualizar o projeto (`git pull`), recompile com `paradgma build`.
>
> A aba **Neurix** também usa o Node.js (22.12 ou mais novo). No projeto o pacote vem com o `npm install` do app; com o `Paradgma.exe`, rode uma vez `npm install -g aspael-neurix`.

## Instalação

### Pelo instalador (recomendado)

1. Baixe o **Paradgma-…-setup.exe** na [página de releases](https://github.com/Aspael/ParadgmaControll/releases/latest). Prefere sem instalar? Baixe o **Paradgma-…-portable.zip**, extraia e abra o `Paradgma.exe`.
2. Instale. Não pede administrador: vai para `%LOCALAPPDATA%\Programs\Paradgma`, com atalho no menu Iniciar e a opção de **iniciar com o Windows**. O instalador pergunta como o celular vai se conectar, por [Tailscale](tailscale.md) ou [VPS própria](vps.md), e mostra os passos certos no fim.
3. Abra o **Paradgma**. Ele fica no **ícone da bandeja**, perto do relógio, com o servidor rodando, e abre o **painel do PC**:
   - **Servidor:** iniciar e parar, endereço do celular e o que falta no Tailscale, com o botão **Publicar na tailnet**, a escolha da **conexão** e os **avisos no celular**;
   - **Conectar celular:** gera o código de pareamento com **QR Code**; aponte a câmera do celular e toque em Parear;
   - **Aparelhos:** quem está conectado, com o botão para remover e a opção de **celular principal**, que não pede mais código;
   - **Terminal remoto:** liga/desliga e gera a senha quando o celular pede acesso (a bandeja avisa);
   - **Configuração:** provedor e chave da IA, terminal, iniciar com o Windows, tema e atalhos para o `config.toml` e os logs.

Fechar a janela só esconde o painel: o Paradgma continua na bandeja. Para encerrar: botão direito no ícone › **Sair**.

O `Paradgma.exe` também aceita os mesmos comandos do `paradgma` num terminal, por exemplo `Paradgma.exe pair` ou `Paradgma.exe devices`.

#### Telas da instalação

O instalador acompanha o tema claro ou escuro do Windows.

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-01-boas-vindas.webp" width="400" alt="Boas-vindas"><br><sub>Boas-vindas</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-02-atalhos.webp" width="400" alt="Atalhos e início com o Windows"><br><sub>Atalhos e início com o Windows</sub></td>
</tr>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-04-instalando-programas.webp" width="400" alt="Instalando, com as funcionalidades"><br><sub>Instalando, com as funcionalidades</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-05-tudo-pronto.webp" width="400" alt="Tudo pronto"><br><sub>Tudo pronto</sub></td>
</tr>
</table>

No tema escuro:

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/escuro-01-boas-vindas.webp" width="400" alt="Boas-vindas (tema escuro)"><br><sub>Boas-vindas (tema escuro)</sub></td>
  <td align="center" width="50%"><img src="../../print/escuro-05-tudo-pronto.webp" width="400" alt="Tudo pronto (tema escuro)"><br><sub>Tudo pronto (tema escuro)</sub></td>
</tr>
</table>

#### Desinstalar

Em Configurações do Windows › Aplicativos › Aplicativos instalados › Paradgma. O programa, os atalhos e o início com o Windows saem; o `config.toml` e os aparelhos pareados continuam em `%APPDATA%\Paradgma`. Para apagar tudo, exclua essa pasta depois.

<table>
<tr>
  <td align="center" width="50%"><img src="../../print/claro-06-desinstalar.webp" width="400" alt="Confirmação"><br><sub>Confirmação</sub></td>
  <td align="center" width="50%"><img src="../../print/claro-08-ate-a-proxima.webp" width="400" alt="Até a próxima!"><br><sub>Até a próxima!</sub></td>
</tr>
</table>

### Pelo código-fonte

Uma vez só, no PC:

```bash
git clone https://github.com/Aspael/ParadgmaControll.git
cd ParadgmaControll/api
uv tool install --editable .      # instala o comando "paradgma" (funciona em qualquer pasta)
paradgma build                    # compila o app do celular (usa o Node.js)
paradgma tailscale up             # publica o servidor na tailnet com HTTPS
paradgma start                    # inicia o servidor
```

Em outro terminal, gere o código e digite no celular:

```bash
paradgma generate                 # código de 8 caracteres, vale 5 minutos, uso único
```

Passo a passo do Tailscale (PC e celular): [tailscale.md](tailscale.md).

## Comandos

| Comando | O que faz |
|---|---|
| `paradgma start` | Inicia o servidor em http://127.0.0.1:8000 (compila o app na 1ª vez) e **reinicia sozinho se a API cair ou travar**. Ctrl+C encerra |
| `paradgma desktop` | Abre o **painel do PC** com o ícone na bandeja, como o Paradgma.exe (precisa de `uv sync --extra desktop` na pasta `api/`) |
| `paradgma generate` | Gera o **código de pareamento**, como um código 2FA: 8 caracteres, 5 minutos, uso único (= `paradgma pair`) |
| `paradgma devices` | Lista os aparelhos pareados · `devices revoke <id>` remove um |
| `paradgma remote terminal` · `authorize` · `close` | Terminal remoto: pedidos de acesso · gera a senha · encerra os terminais ([como ativar](comandos.md#terminal-remoto)) |
| `paradgma build` | Recompila o app do celular |
| `paradgma tailscale status` · `up` · `down` | Diz o que falta · publica · para de publicar na tailnet |
| `paradgma config check` · `path` | Valida o `api/config.toml` · mostra onde ele fica |

**No dia a dia:** com o instalador, o Paradgma já fica na bandeja; pelo código-fonte, `paradgma start` (ou `paradgma desktop`). Aparelho novo: **Conectar celular** no painel ou `paradgma generate`.

Para desenvolver (na raiz do projeto): `npm run dev` (API + app com recarregamento, em http://localhost:3000), `npm start` e `npm test`.

Todos os comandos, com exemplos: **[comandos.md](comandos.md)**.

## Configuração

A API é um projeto Python gerenciado pelo **uv**, então a configuração é um arquivo **TOML** (o formato do `pyproject.toml`), sem `.env`:

| Arquivo | O que é | Vai para o Git? |
|---|---|---|
| `api/config.example.toml` | Modelo com todas as opções comentadas | Sim |
| `api/config.toml` | **A sua configuração**, criada a partir do modelo na 1ª vez que o servidor inicia | Não (`.gitignore`) |

No **Paradgma.exe**, o arquivo fica em `%APPDATA%\Paradgma\config.toml`. No modo portátil, um `config.toml` na mesma pasta do `.exe` tem prioridade. O painel muda algumas opções sem perder os comentários do arquivo e abre o arquivo no Bloco de Notas para o resto.

```toml
[ai]
provider = "anthropic"      # "openai" | "anthropic"

[network]
port = 8000                  # porta da API (a que o tailscale serve publica)
public_url = ""              # link do PC na tailnet (vazio = detecta sozinho)

[agents]
opencode_url = ""            # endereço do "opencode --server"
```

**A chave da IA não fica no `config.toml`** (o servidor recusa o arquivo se encontrar uma). No painel, **Configuração › Chave da API** grava a chave na variável de ambiente do seu usuário. Pelo terminal, use `setx` e abra um terminal novo:

```bash
setx PARADGMA_ANTHROPIC_API_KEY "sua-chave"     # ou PARADGMA_OPENAI_API_KEY
```

Todas as opções: **[configuracao.md](configuracao.md)**.

## Estrutura do repositório

```text
Paradgma/
├── api/            # Back-end: Python + FastAPI, comando "paradgma", config.toml
├── app/            # Front-end: Next.js + Tailwind CSS (app do celular)
├── docs/
│   ├── pt/         # Documentação em português
│   ├── en/         # Documentation in English
│   └── assets/     # Banner, animação e prints das telas
├── packaging/      # Paradgma.exe: PyInstaller (paradgma.spec), instalador (installer.iss) e as imagens dele
├── scripts/
│   ├── run.mjs           # npm run dev / npm start
│   └── build_release.py  # monta o .exe, o .zip portátil e o instalador
├── .github/workflows/    # release.yml: monta e publica o release ao criar uma tag v*
└── package.json
```

## Montar o release (Paradgma.exe)

Na raiz do projeto, com o uv e o Node.js:

```bash
uv run --project api --extra desktop --group build python scripts/build_release.py
```

Gera `dist/Paradgma/Paradgma.exe` e, em `release/`, o `Paradgma-<versão>-portable.zip`, o `Paradgma-<versão>-vps.zip`, o `SHA256SUMS.txt` e o instalador `Paradgma-<versão>-setup.exe` (este só com o [Inno Setup](https://jrsoftware.org/isdl.php) 6.7 ou mais novo). `--skip-web` reaproveita o `app/out` já compilado.

As imagens das telas de instalação e desinstalação ficam em `packaging/installer/`. Só ao mudar a arte, gere de novo com o Chrome ou o Edge instalado: `uv run --project api --extra desktop python scripts/build_installer_art.py`.

Para publicar: atualize `__version__` em `api/app/__init__.py`, o `CHANGELOG.md` e o `packaging/release-notes.md`, crie a tag (`git tag v0.4.0`) e envie (`git push origin v0.4.0`). O workflow **Release** do GitHub Actions roda os testes, monta tudo no Windows e publica a página de release com os arquivos. Rodado à mão (Actions › Release › Run workflow), ele só monta: os arquivos ficam em *Artifacts*.
