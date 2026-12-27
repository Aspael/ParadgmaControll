# VPS própria: alternativa ao Tailscale

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/vps.md)</sub>

O [Tailscale](tailscale.md) continua sendo o padrão e o caminho mais fácil. Use este guia se você prefere não depender dele e já tem, ou quer ter, um servidor seu.

| | Tailscale | VPS própria |
|---|---|---|
| Custo | Grátis para uso pessoal | A VPS e o domínio |
| Montagem | Alguns minutos | Mais longa, uma vez |
| Quem cuida do servidor | A empresa Tailscale | Você, com as atualizações |
| Avisos no celular (ntfy) | Com um ntfy à parte | Já vem junto |

## Como funciona

```text
celular ──WireGuard──► VPS ──WireGuard──► PC
                       ├── Caddy      HTTPS, só para quem está na VPN
                       └── ntfy       avisos no celular, com senha
```

- O PC e o celular se conectam à VPS. **Nenhuma porta é aberta no roteador** e funciona em dados móveis e atrás de CGNAT.
- O Paradgma continua escutando em `127.0.0.1`. No modo `vps`, ele também atende o IP do PC na VPN, e só aceita pedidos vindos da VPS.
- Só o Paradgma passa pela VPN. O resto da internet do celular segue o caminho normal, mas os nomes de sites são consultados pela VPS enquanto o WireGuard está ligado.

## O que você precisa

- Uma VPS com Linux, IP público e [Docker com Compose](https://docs.docker.com/engine/install/). A menor de qualquer provedor basta.
- Um domínio, com dois registros DNS do tipo **A** apontando para o IP da VPS, como `paradgma.exemplo.com` e `ntfy.exemplo.com`. Se usa o proxy da Cloudflare, deixe-o desligado nos dois.
- No firewall do provedor, estas portas abertas: `80/tcp`, `443/tcp` e `51820/udp`.

## Passo a passo

### 1. Subir a VPS

Baixe o `Paradgma-<versão>-vps.zip` na [página de releases](https://github.com/Aspael/ParadgmaControll/releases/latest) e extraia. Ele cria a pasta `paradgma`, a mesma `vps/` do código-fonte. Copie-a para o servidor e entre nele:

```bash
scp -r paradgma usuario@203.0.113.10:~/paradgma
ssh usuario@203.0.113.10
```

Na VPS:

```bash
cd ~/paradgma
cp .env.example .env
nano .env                 # IP, os dois domínios e o nome de cada celular
docker compose up -d
```

As chaves do WireGuard são criadas na própria VPS, na pasta `wireguard/`. Quem tiver essa pasta entra na sua VPN: não a compartilhe.

### 2. Ligar o PC

Instale o WireGuard no Windows:

```powershell
winget install --id WireGuard.WireGuard
```

Na VPS, mostre a configuração do PC:

```bash
docker compose exec wireguard cat /config/peer_pc/peer_pc.conf
```

No WireGuard do Windows, use **Add Tunnel › Add empty tunnel**, apague o que aparecer, cole a configuração, dê o nome `paradgma` e toque em **Activate**. Ele volta a ligar sozinho com o Windows.

Libere a entrada da VPS no firewall do Windows, no PowerShell **como administrador**:

```powershell
New-NetFirewallRule -DisplayName "Paradgma (VPS)" -Direction Inbound -Action Allow -Protocol TCP -LocalAddress 10.13.13.2 -LocalPort 8000 -RemoteAddress 10.13.13.1
```

### 3. Mudar o modo do Paradgma

No painel do PC, em **Servidor › Conexão**, escolha **VPS própria**, preencha o endereço, por exemplo `https://paradgma.exemplo.com`, salve e toque em **Reiniciar agora**.

<p align="center"><img src="../assets/telas/20-conexao.webp" width="700" alt="Painel do PC com a VPS própria escolhida"></p>

Se preferir o arquivo, no `config.toml` ([onde fica](configuracao.md)):

```toml
[network]
mode = "vps"
public_url = "https://paradgma.exemplo.com"
```

Reinicie o Paradgma. Para conferir, veja o endereço em **Servidor** ou use o comando:

```powershell
paradgma vps status
```

O comando faz o mesmo caminho do celular e diz o que falta.

### 4. Ligar o celular

1. Instale o app **WireGuard** (Google Play ou App Store).
2. Na VPS, mostre o QR Code: `docker compose exec wireguard /app/show-peer celular`
3. No app, toque em **+**, escolha ler o QR Code e ligue o túnel.
4. Abra `https://paradgma.exemplo.com` e faça o pareamento.

O celular só mantém uma VPN por vez: com o WireGuard ligado, o Tailscale dele fica desligado.

## Avisos com o ntfy

O Paradgma avisa quando uma tarefa do modo Ant espera aprovação, quando um plano termina ou para, e quando um aparelho novo é pareado. Os avisos chegam mesmo com a VPN desligada e funcionam também para quem usa o Tailscale.

Na VPS, crie o usuário do celular (só lê) e o do PC (só escreve). Cada `user add` pede uma senha:

```bash
docker compose exec ntfy ntfy user add celular
docker compose exec ntfy ntfy access celular paradgma read-only
docker compose exec ntfy ntfy user add pc
docker compose exec ntfy ntfy access pc paradgma write-only
docker compose exec ntfy ntfy token add pc
```

No painel do PC, em **Servidor › Avisos no celular**, preencha o endereço `https://ntfy.exemplo.com/paradgma`, cole o token que o último comando mostrou e salve.

Se preferir fazer à mão, no terminal e no `config.toml`:

```powershell
setx PARADGMA_NTFY_TOKEN "tk_..."
```

```toml
[ntfy]
url = "https://ntfy.exemplo.com/paradgma"
```

No celular, instale o app **ntfy**, cadastre o servidor `https://ntfy.exemplo.com` com o usuário `celular` e assine o tópico `paradgma`. Reinicie o Paradgma e teste com o botão **Enviar aviso de teste** ou, num terminal novo, com `paradgma ntfy test`.

O aviso leva o nome do plano ou do aparelho, nunca o conteúdo das tarefas.

## Dia a dia

Na pasta da VPS:

| O que fazer | Como |
|---|---|
| Acrescentar um celular | Inclua o nome em `CELULARES`, no `.env`, e rode `docker compose up -d --force-recreate` |
| Remover um celular perdido | Tire o nome de `CELULARES`, rode o mesmo comando e remova o aparelho no painel do PC |
| Atualizar | Troque as versões no `docker-compose.yml` e rode `docker compose up -d` |
| Ver os registros | `docker compose logs --tail 50` |
| Desligar | `docker compose down` |

Para voltar ao Tailscale, escolha-o em **Servidor › Conexão** ou use `mode = "tailscale"` e `public_url = ""` no `config.toml` e reinicie o Paradgma. Nada do Tailscale é removido, então ele volta como estava.

## Problemas comuns

| Sintoma | O que conferir |
|---|---|
| `paradgma vps status` diz que a VPS não respondeu | `docker compose ps` na VPS e a porta `51820/udp` no firewall do provedor |
| Diz que falta um certificado válido | Os registros DNS do tipo A e as portas `80` e `443`. Veja `docker compose logs caddy` |
| Diz que a VPS não alcança o Paradgma | O servidor está rodando? A regra do firewall foi criada? Se o Windows já perguntou e você recusou, apague a regra de bloqueio do Paradgma ou do Python em **Firewall do Windows › Regras de entrada** |
| O status está certo, mas o celular não abre | O túnel está ligado? No Android, desligue o **DNS particular**: ele ignora o DNS da VPN |
| O contêiner do WireGuard não inicia | O Linux da VPS precisa ter o WireGuard no kernel (Ubuntu 20.04, Debian 11 ou mais novos já têm). Algumas VPS do tipo OpenVZ ou LXC não permitem |

## Segurança

- Na internet ficam só a porta do WireGuard, que não responde a quem não tem a chave, o Caddy e o ntfy. Para o endereço do Paradgma, o Caddy corta a conexão de quem não está na VPN.
- Os aparelhos da VPN não se enxergam: um celular roubado não alcança outras portas do PC. O pareamento do Paradgma continua obrigatório.
- **A VPS consegue ver o tráfego**, porque o HTTPS termina no Caddy. Com o Tailscale isso não acontece. Quem invadir a VPS pode chegar à tela de pareamento e capturar a sessão de um aparelho: use chave SSH em vez de senha e mantenha o Linux atualizado.
- O nome `paradgma.exemplo.com` fica público nos registros de certificados, mas não abre fora da VPN.
- No iPhone, para o aviso chegar na hora, o ntfy manda um sinal pelo `ntfy.sh`, sem o texto do aviso.
