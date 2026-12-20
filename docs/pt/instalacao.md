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

Os **três são obrigatórios** no PC servidor:

| Programa | Para quê | Sem ele |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Instala o Python e roda a API (FastAPI) e o comando `paradgma` | O servidor não inicia |
| [Node.js](https://nodejs.org/) (LTS) | **Compila o app do celular** (Next.js) e roda o `npm run dev` | O servidor sobe só com a API: o celular abre uma página vazia |
| [Tailscale](https://tailscale.com/download) | Acesso privado pelo celular, com HTTPS | Só dá para usar no próprio PC |

> [!IMPORTANT]
> O Node.js **não fica rodando** no uso diário (quem atende o celular é a API em Python), mas **é necessário**: sem ele o app do celular não é compilado. Depois de atualizar o projeto (`git pull`), recompile com `paradgma build`.

## Instalação

Uma vez só, no PC:

```bash
git clone https://github.com/Aspael/Paradgma.git
cd Paradgma/api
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
| `paradgma generate` | Gera o **código de pareamento**, como um código 2FA: 8 caracteres, 5 minutos, uso único (= `paradgma pair`) |
| `paradgma devices` | Lista os aparelhos pareados · `devices revoke <id>` remove um |
| `paradgma remote terminal` · `authorize` · `close` | Terminal remoto: pedidos de acesso · gera a senha · encerra os terminais ([como ativar](comandos.md#terminal-remoto)) |
| `paradgma build` | Recompila o app do celular |
| `paradgma tailscale status` · `up` · `down` | Diz o que falta · publica · para de publicar na tailnet |
| `paradgma config check` · `path` | Valida o `api/config.toml` · mostra onde ele fica |

**No dia a dia:** `paradgma start` no PC e abra o endereço da tailnet no celular. Aparelho novo: `paradgma generate`.

Para desenvolver (na raiz do projeto): `npm run dev` (API + app com recarregamento, em http://localhost:3000), `npm start` e `npm test`.

Todos os comandos, com exemplos: **[comandos.md](comandos.md)**.

## Configuração

A API é um projeto Python gerenciado pelo **uv**, então a configuração é um arquivo **TOML** (o formato do `pyproject.toml`), sem `.env`:

| Arquivo | O que é | Vai para o Git? |
|---|---|---|
| `api/config.example.toml` | Modelo com todas as opções comentadas | Sim |
| `api/config.toml` | **A sua configuração**, criada a partir do modelo na 1ª vez que o servidor inicia | Não (`.gitignore`) |

```toml
[ai]
provider = "anthropic"      # "openai" | "anthropic"

[network]
port = 8000                  # porta da API (a que o tailscale serve publica)
public_url = ""              # link do PC na tailnet (vazio = detecta sozinho)

[agents]
opencode_url = ""            # endereço do "opencode --server"
```

**A chave da IA não fica no `config.toml`** (o servidor recusa o arquivo se encontrar uma). Use uma variável de ambiente do Windows e abra um terminal novo:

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
├── scripts/run.mjs # npm run dev / npm start
└── package.json
```
