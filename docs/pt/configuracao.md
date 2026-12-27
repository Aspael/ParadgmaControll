# Configuração (`api/config.toml`)

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/configuration.md)</sub>

A API é um projeto Python gerenciado pelo **uv**, então a configuração usa **TOML**, o mesmo formato do `pyproject.toml`.

| Arquivo | O que é | Vai para o Git? |
|---|---|---|
| `api/config.example.toml` | Modelo com todas as opções comentadas | Sim |
| `api/config.toml` | **A sua configuração.** Criado a partir do modelo na 1ª vez que o servidor inicia | Não (`.gitignore`) |

- Valide com `paradgma config check`. Uma opção escrita errado é **erro**, não é ignorada.
- Recrie a partir do modelo com `paradgma config init --force`.
- Os dados (banco de aparelhos, histórico, ícones) ficam em `%APPDATA%\Paradgma\`.
- No **Paradgma.exe**, o arquivo é `%APPDATA%\Paradgma\config.toml`, criado do modelo na 1ª vez. Um `config.toml` na mesma pasta do `.exe` (modo portátil) tem prioridade. O painel (**Configuração**) muda `ai.provider`, `terminal.enabled` e `terminal.shell` sem perder os comentários e valida o arquivo antes de gravar; o resto se edita no arquivo (botão **Abrir config.toml**). Reinicie o servidor pelo painel para valer.

## Opções

### `[ai]`

| Opção | Padrão | Valores |
|---|---|---|
| `provider` | `""` | `"openai"` ou `"anthropic"` |
| `model` | `""` | Vazio = modelo padrão do provedor. Ex.: `"claude-sonnet-5-5"` |

A chave **não** fica aqui (o servidor recusa o arquivo se encontrar `key`, `token`, `secret` ou `password`). Use a variável de ambiente `PARADGMA_OPENAI_API_KEY` ou `PARADGMA_ANTHROPIC_API_KEY`.

### `[network]`

| Opção | Padrão | Descrição |
|---|---|---|
| `mode` | `"tailscale"` | `"tailscale"` (recomendado), `"vps"` ([servidor seu](vps.md)), `"local"` (só no PC) ou `"lan"` (rede local com HTTPS) |
| `host` | `"127.0.0.1"` | Nos modos `tailscale`, `vps` e `local` é sempre `127.0.0.1`. No `lan`, o IP do PC na rede (nunca `0.0.0.0`) |
| `port` | `8000` | Porta da API, a que o `tailscale serve` publica |
| `public_url` | `""` | Link do PC na tailnet, ex.: `"https://meu-pc.tailXXXX.ts.net"`. Vazio = detecta pelo Tailscale. No modo `vps` é obrigatório: o endereço da sua VPS |
| `vpn_ip`, `vpn_gateway` | `10.13.13.2`, `10.13.13.1` | Só no modo `vps`: o IP do PC e o da VPS dentro da VPN. Não precisa mudar |
| `tls_cert`, `tls_key` | — | Só no modo `lan`: certificado e chave HTTPS |

### `[agents]`

Servidores que a API consulta para a tela **Integrações**. Só são aceitos endereços do próprio PC ou da tailnet. Os do OpenCode, Codex e Ollama também podem ser preenchidos no app, em **Integrações › Conectar**.

| Opção | Padrão | Descrição |
|---|---|---|
| `allow_start` | `false` | `true` deixa o celular iniciar o servidor do OpenCode e do Ollama. Também se liga no painel do PC, em **Configuração**. Vale na hora, sem reiniciar |
| `allow_commands` | `false` | `true` libera o nível **Arquivos e comandos** no chat: a IA roda comandos no PC a pedido do celular, o que na prática dá controle do PC. Vale na hora |
| `allow_full` | `false` | `true` libera o nível **Acesso completo ao PC** no chat: Claude Code, Codex e OpenCode leem, alteram e apagam arquivos em qualquer pasta e rodam comandos, sem perguntar. Também se liga no painel do PC, em **Configuração**. Vale na hora |
| `opencode_url` | `""` | O mesmo endereço usado em `opencode --server <URL>` |
| `codex_url` | `""` | Servidor do Codex: `codex app-server --listen ws://127.0.0.1:4500` → `"ws://127.0.0.1:4500"` |
| `ollama_url` | `""` | Servidor do Ollama. Vazio = `http://127.0.0.1:11434` |
| `langgraph_url` | `""` | Servidor do `langgraph dev`, ex.: `"http://127.0.0.1:2024"` |

### `[ntfy]`

| Opção | Padrão | Descrição |
|---|---|---|
| `url` | `""` | Servidor e tópico dos [avisos no celular](vps.md#avisos-com-o-ntfy), ex.: `"https://ntfy.exemplo.com/paradgma"`. Vazio = sem avisos. O token fica em `PARADGMA_NTFY_TOKEN` |

### `[auth]`

| Opção | Padrão | Descrição |
|---|---|---|
| `session_days` | `30` | A sessão do aparelho expira depois desses dias sem uso |
| `pairing_code_minutes` | `5` | Validade do código de pareamento |

### `[permissions]`

| Opção | Padrão | Descrição |
|---|---|---|
| `allowed_folders` | Área de Trabalho, Documentos, Downloads, Imagens | Pastas que a IA pode acessar |
| `project_folders` | `[]` | Pastas de projeto extras |
| `medium_risk` | `"confirm"` | `"confirm"` (pede no celular) ou `"allow"` |
| `critical_risk` | `"deny"` | `"deny"` ou `"confirm"` |

### `[limits]` e `[history]`

| Opção | Padrão | Descrição |
|---|---|---|
| `max_tool_calls` | `15` | Ferramentas por pedido da IA |
| `task_timeout_seconds` | `300` | Tempo máximo de um pedido |
| `tasks_per_hour` | `20` | Pedidos à IA por hora |
| `retention_days` | `90` | Dias de histórico guardados |

### `[terminal]`

Terminal remoto: abre o `cmd` do PC no celular. **Vem desligado**, porque dá controle total do PC. Detalhes de segurança em [seguranca.md](seguranca.md#terminal-remoto).

| Opção | Padrão | Descrição |
|---|---|---|
| `enabled` | `false` | `true` mostra o terminal funcionando no celular (cada acesso ainda exige a senha do `paradgma remote terminal authorize`) |
| `shell` | `"cmd"` | `"cmd"` ou `"powershell"` |
| `session_minutes` | `30` | Tempo máximo de cada sessão (1 a 240) |
| `idle_minutes` | `10` | Encerra a sessão parada por esse tempo (1 a 120) |
| `code_minutes` | `5` | Validade da senha gerada no PC (1 a 30) |

Depois de mudar, reinicie o `paradgma start`.

### `[access]`

Código do PC que libera Ver tela, Captura, Desligar e Agendar desligamento em um aparelho pareado.

| Opção | Padrão | Descrição |
|---|---|---|
| `hours` | `24` | Por quantas horas o código libera o aparelho (1 a 720) |
| `code_minutes` | `5` | Validade do código gerado no PC (1 a 30) |

### `[wake]`

Endereço do equipamento que liga o PC, usado em **Ferramentas › Ligar computador**. O que ele precisa responder está em [ligar-computador.md](ligar-computador.md).

| Opção | Padrão | Descrição |
|---|---|---|
| `url` | `""` | Ex.: `"http://192.168.0.50/ligar?chave=SUA_CHAVE"`. Vazio = usa o endereço salvo pelo app. Preenchido, vale no lugar dele e o app não muda. Só `*.ts.net`, `100.64.0.0/10` e IPs de rede local. Vale na hora |

### `[ant]`

| Opção | Padrão | Descrição |
|---|---|---|
| `folder` | `""` | Onde ficam as pastas dos planos do [modo Ant](modo-ant.md). Vazio = `Documentos\Paradgma Ant` |
| `allow_commands` | `true` | Libera no modo Ant o nível **Arquivos e comandos**: terminal, programas, sites e [MCPs](modo-ant.md#mcps) de fora. `false` desliga. O acesso completo segue `[agents] allow_full` |

### `[database]`

| Opção | Padrão | Descrição |
|---|---|---|
| `url` | `""` | Vazio = SQLite. `postgresql://usuario@servidor:5432/banco` = [Postgres](banco-de-dados.md). A senha fica em `PARADGMA_DB_PASSWORD` |

### `[dev]`

| Opção | Padrão | Descrição |
|---|---|---|
| `debug` | `false` | `true` = `/api/docs` e recarregamento automático. Nunca no uso real |
| `app_port` | `3000` | Porta do app no `npm run dev` |

## Variáveis de ambiente

| Variável | Para quê |
|---|---|
| `PARADGMA_OPENAI_API_KEY` / `PARADGMA_ANTHROPIC_API_KEY` | Chave da IA |
| `PARADGMA_NTFY_TOKEN` | Token do ntfy, para os avisos no celular |
| `PARADGMA_<SEÇÃO>__<OPÇÃO>` | Troca uma opção sem editar o arquivo, ex.: `PARADGMA_NETWORK__PORT=8001` |
| `PARADGMA_CONFIG` | Usa outro arquivo de configuração (testes) |
| `PARADGMA_DATA_DIR` | Usa outra pasta de dados (testes) |
