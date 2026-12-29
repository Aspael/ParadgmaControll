# Comandos

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/commands.md)</sub>

Todos os comandos do Paradgma, em um lugar só.

## Instalação (uma vez)

```bash
cd api
uv tool install --editable .   # instala o comando "paradgma" (funciona em qualquer pasta)
paradgma build                 # compila o app do celular (precisa do Node.js)
paradgma tailscale up          # publica o servidor na tailnet com HTTPS
```

Para o painel do PC (`paradgma desktop`), instale com o extra: `uv tool install --editable ".[desktop]"`.

Desinstalar o comando: `uv tool uninstall paradgma-api`.

> [!TIP]
> Com o **instalador** ([releases](https://github.com/Aspael/ParadgmaControll/releases/latest)) nada disso é necessário: o painel faz o mesmo com cliques. O `Paradgma.exe` também aceita estes comandos num terminal, ex.: `Paradgma.exe pair`.
Sem instalar: `uv run paradgma ...` dentro da pasta `api/`.

## `paradgma`

| Comando | O que faz |
|---|---|
| `paradgma start` | Inicia o servidor em `http://127.0.0.1:8000`. Na 1ª vez cria o `api/config.toml` e compila o app. **Reinicia sozinho** se a API cair ou travar ([detalhes](#reinício-automático)). Ctrl+C encerra |
| `paradgma start --no-restart` | Inicia sem o reinício automático |
| `paradgma desktop` | Abre o **painel do PC** com ícone na bandeja: servidor, código de pareamento com QR Code, aparelhos, senha do terminal e configuração. É o que o Paradgma.exe abre. `--minimized` inicia só na bandeja |
| `paradgma build` | Recompila o app do celular. Use depois de atualizar o projeto (`git pull`) |
| `paradgma generate` | Gera o **código de pareamento**: 8 caracteres, vale 5 minutos, uso único (como um código 2FA) |
| `paradgma pair` | O mesmo que `generate` |
| `paradgma db` · `db to-postgres` · `db to-sqlite` | Testa o banco · copia os dados para o Postgres · traz de volta ([guia](banco-de-dados.md)) |
| `paradgma devices` | Lista os aparelhos pareados (ID, nome, último acesso) |
| `paradgma devices revoke <id>` | Remove um aparelho; ele volta para a tela de pareamento |
| `paradgma remote terminal` | Terminal remoto: diz se está ativo e quais aparelhos pediram acesso |
| `paradgma remote terminal authorize` | Gera a **senha** que libera o terminal no aparelho que pediu: 8 caracteres, 5 minutos, uso único. Com mais de um pedido, informe o ID: `authorize <id>` |
| `paradgma remote terminal close` | Encerra todos os terminais remotos abertos e cancela pedidos e senhas pendentes |
| `paradgma tailscale status` | Diz se o acesso pelo celular está pronto e, se não, o que falta |
| `paradgma tailscale up` | Publica o servidor na tailnet com HTTPS (`tailscale serve`); o `http://` redireciona para o `https://`. Vale depois de reiniciar o PC |
| `paradgma tailscale down` | Para de publicar (só remove a publicação do Paradgma) |
| `paradgma vps status` | Diz se o acesso pela [sua VPS](vps.md) está pronto e, se não, o que falta |
| `paradgma ntfy test` | Envia um aviso de teste para o celular |
| `paradgma config check` | Valida o `api/config.toml` e mostra o resumo |
| `paradgma config path` | Mostra onde fica o `config.toml` |
| `paradgma config init --force` | Recria o `api/config.toml` a partir do modelo |
| `paradgma --version` | Versão |
| `paradgma --help` | Ajuda |

### Exemplo: primeiro uso

```text
> paradgma start
Paradgma 0.5.1
  Config:     C:\...\Paradgma\api\config.toml
  Modo:       tailscale
  Local:      http://127.0.0.1:8000
  App:        servido em /
  Tailscale:  pronto → https://meu-pc.tailXXXX.ts.net
  Servidor:   rodando

> paradgma generate
  Código de pareamento:  K7QM 2XWP
  Vale por 5 minutos e só pode ser usado uma vez.
  No aparelho, abra https://meu-pc.tailXXXX.ts.net/pair/ e digite o código.
```

## Liberar tela, captura e desligamento

```text
paradgma remote access                 aparelhos liberados e pedidos
paradgma remote access authorize [ID]  gera o código para o aparelho que pediu
paradgma remote access revoke [ID]     tira a liberação (sem ID, de todos)
```

## Terminal remoto

Vem desligado. Para ativar, no `api/config.toml`:

```toml
[terminal]
enabled = true
```

Reinicie o `paradgma start`. Depois, a cada uso:

```text
(celular)  Ferramentas > Terminal > Pedir acesso ao terminal

(PC)       > paradgma remote terminal authorize

             Senha do terminal remoto para "Smartphone (Chrome Android)":  ABCD 1234
             Vale por 5 minutos, só uma vez e só nesse aparelho.

(celular)  digite a senha > Abrir terminal
```

Segurança e limites em [seguranca.md](seguranca.md#terminal-remoto).

## Reinício automático

O `paradgma start` (e também `npm start` / `npm run dev`) roda a API sob um **supervisor**:

| Situação | O que acontece |
|---|---|
| A API **caiu** (erro, fechada do nada, encerrada à força) | Inicia de novo |
| A API **travou** (processo vivo, mas `/api/health` não responde 3 vezes seguidas, ~30 s) | Encerra a API e as janelas dela, e inicia de novo |
| Não respondeu em 45 s ao iniciar | Encerra e inicia de novo |
| **Ctrl+C** | Encerra de verdade, sem reiniciar |

Entre tentativas a espera dobra (1 s, 2 s, 4 s… até 30 s) e volta a 1 s depois de 1 minuto estável. Os reinícios ficam registrados em `%APPDATA%\Paradgma\logs\supervisor.log`. Com `[dev] debug = true` o supervisor fica desligado (o recarregamento do uvicorn já vigia o processo).

## Desenvolvimento (raiz do projeto)

| Comando | O que faz | Endereço |
|---|---|---|
| `npm run dev` | API + app com recarregamento automático. O app repassa `/api/*` para a API | http://localhost:3000 |
| `npm start` | Compila o app e inicia o servidor (`paradgma build` + `paradgma start`) | http://127.0.0.1:8000 |
| `npm test` | Testes da API (pytest) | — |
| `npm run pair` · `npm run devices` · `npm run tailscale -- status` | Atalhos para os comandos `paradgma` | — |

As portas vêm do `api/config.toml` (`[network] port` e `[dev] app_port`). Se a porta da API estiver ocupada, por exemplo pelo Paradgma instalado, o `npm run dev` usa a próxima livre e o `npm start` avisa e para.

## Tailscale (do próprio Tailscale)

| Comando | O que faz |
|---|---|
| `winget install --id Tailscale.Tailscale` | Instala o Tailscale no Windows |
| `tailscale up` | Conecta o PC à tailnet (login no navegador) |
| `tailscale status` | Lista os aparelhos da tailnet |
| `tailscale serve status` | Mostra o que está publicado |

Não confunda `tailscale up` (conecta o PC) com `paradgma tailscale up` (publica o Paradgma). Guia completo: [tailscale.md](tailscale.md).

## Chave da IA

A chave nunca fica no `config.toml`. Defina como variável de ambiente do Windows e abra um terminal novo:

```bash
setx PARADGMA_ANTHROPIC_API_KEY "sua-chave"     # ou PARADGMA_OPENAI_API_KEY
```
