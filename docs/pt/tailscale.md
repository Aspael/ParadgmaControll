# Tailscale — acesso pelo smartphone

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/tailscale.md)</sub>

Guia para deixar o Paradgma acessível pelo celular, de qualquer lugar, com HTTPS e **sem abrir portas** no roteador.

## Como funciona

```text
  SMARTPHONE (cliente)
  navegador + app Tailscale ligado
  abre https://meu-pc.tailXXXX.ts.net
          │
          │  tailnet: rede privada criptografada (WireGuard)
          │  só aparelhos da SUA conta entram
          ▼
  PC (servidor)
  ├── Tailscale   porta 443, HTTPS (tailscale serve)
  │       │  repassa para
  │       ▼
  └── Paradgma   127.0.0.1:8000  (API + app)
                         escuta só no próprio PC
```

- O **PC é o servidor**: o Paradgma roda nele e escuta só em `127.0.0.1:8000`. Nenhum outro aparelho alcança essa porta diretamente.
- O **Tailscale** cria uma rede privada (tailnet) entre os seus aparelhos. O `tailscale serve` recebe as conexões HTTPS que chegam pela tailnet e as repassa para `127.0.0.1:8000`.
- O **smartphone é o cliente**: com o Tailscale ligado, abre `https://<nome-do-pc>.<tailnet>.ts.net` no navegador. Só aparelhos da **sua** tailnet chegam lá.
- O certificado HTTPS é emitido automaticamente pelo Tailscale (Let's Encrypt). Ele é necessário porque o cookie de sessão é `Secure`.

## Passo a passo

### 1. Instalar o Tailscale no PC

```powershell
winget install --id Tailscale.Tailscale
```

Ou baixe em https://tailscale.com/download. Depois, faça login (abre o navegador):

```powershell
tailscale up
```

> Este é o `tailscale up` **do próprio Tailscale** (conecta o PC à tailnet). Não confunda com o `paradgma tailscale up` do passo 5.

### 2. Instalar o Tailscale no smartphone

- Android: Google Play → **Tailscale**
- iPhone: App Store → **Tailscale**

Entre com a **mesma conta** usada no PC e ligue a VPN do app.

### 3. Ativar MagicDNS e HTTPS na tailnet (uma vez)

No painel https://login.tailscale.com/admin/dns:

1. **MagicDNS** → *Enable* (dá um nome ao PC, como `meu-pc.tailXXXX.ts.net`).
2. **HTTPS Certificates** → *Enable*.

Sem o passo 2, o `tailscale serve` não consegue oferecer HTTPS.

### 4. Iniciar o Paradgma no PC

```powershell
paradgma start
```

Ele compila o app (na 1ª vez) e sobe tudo em `http://127.0.0.1:8000`. O comando `paradgma` é instalado uma vez com `uv tool install --editable .` na pasta `api/` ([comandos](comandos.md)). Na inicialização, mostra se o Tailscale está pronto e o que falta.

### 5. Publicar na tailnet (uma vez)

Em outro terminal:

```powershell
paradgma tailscale up
```

Isso executa, por baixo, `tailscale serve --bg --yes http://127.0.0.1:8000`. A publicação **continua valendo** depois de reiniciar o PC; não precisa repetir.

### 6. Abrir no smartphone

Com o Tailscale ligado no celular, abra o endereço mostrado no passo 5:

```text
https://meu-pc.tailXXXX.ts.net
```

Dica: no navegador do celular, use **Adicionar à tela inicial** para abrir como um app.

### Endereços que funcionam

`meu-pc` e `tailXXXX` são exemplos: o `paradgma tailscale status` mostra o endereço do **seu** PC. Ele vem do Tailscale e muda de pessoa para pessoa; não precisa ser configurado em nenhum arquivo.

| Endereço digitado | O que acontece |
|---|---|
| `https://meu-pc.tailXXXX.ts.net` | Abre o app (endereço principal, com certificado HTTPS válido) |
| `http://meu-pc.tailXXXX.ts.net` | Redireciona para o `https://` acima |
| `http://meu-pc` (nome curto do MagicDNS) | Redireciona para o `https://` completo |

O app precisa de HTTPS: sem ele o navegador não guarda a sessão do aparelho pareado. Por isso o `http://` só redireciona e nunca serve o app.

O redirecionamento usa a **porta 80** do PC. Se outro programa já ocupa essa porta em todas as redes (IIS do Windows, XAMPP, Apache, nginx…), é ele que responde no `http://`, e o Paradgma não consegue tomar a porta. O `paradgma tailscale status` e o `paradgma start` avisam quando isso acontece e mostram o nome do servidor. Escolha uma das opções:

- **Use sempre `https://`.** Funciona sem mudar nada no PC.
- **Libere a porta 80** desligando o outro servidor, se você não usa ele, e rode `paradgma tailscale up` de novo. No caso do IIS, no PowerShell **como administrador**:

  ```powershell
  Stop-Service W3SVC; Set-Service W3SVC -StartupType Disabled
  ```

  Para religar depois: `Set-Service W3SVC -StartupType Automatic; Start-Service W3SVC`.

## Comandos

### Do Paradgma

| Comando | O que faz |
|---|---|
| `paradgma tailscale status` | Diz se está pronto e, se não, o que falta |
| `paradgma tailscale up` | Publica `127.0.0.1:8000` com HTTPS na tailnet (e `http://`, que redireciona para `https://`) |
| `paradgma tailscale down` | Remove a publicação (só se for a do Paradgma) |

### Do Tailscale

| Comando | O que faz |
|---|---|
| `tailscale up` | Conecta o PC à tailnet (login) |
| `tailscale down` | Desconecta o PC da tailnet |
| `tailscale status` | Lista os aparelhos da tailnet e se estão online |
| `tailscale ip -4` | IP do PC na tailnet (100.x.x.x) |
| `tailscale serve status` | Mostra o que está publicado |
| `tailscale serve --bg 8000` | Publica a porta 8000 (parte do que o `paradgma tailscale up` faz) |
| `tailscale serve --https=443 off` | Remove a publicação da porta 443 |
| `tailscale ping <aparelho>` | Testa a conexão com o celular |
| `tailscale netcheck` | Diagnóstico da rede |

## Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| "Certificados HTTPS desativados na tailnet" | HTTPS Certificates desligado no painel | Passo 3 |
| A página não abre no celular | Tailscale desligado no celular, ou outra conta | Ligue a VPN no app do Tailscale, com a mesma conta do PC |
| Primeiro acesso demora alguns segundos | O certificado está sendo emitido | Aguarde e recarregue |
| "A porta 443 do Tailscale já publica …" | Outro serviço já usa o `tailscale serve` | Remova com `tailscale serve --https=443 off` se não precisar dele |
| Erro 400 "Invalid host header" | Acesso por um endereço não permitido | Use o endereço `*.ts.net` ou `127.0.0.1` |
| Erro **502** ou página em branco no endereço `*.ts.net` | O Tailscale está pronto, mas o Paradgma não está rodando no PC (nada na porta 8000) | Rode `paradgma start` e deixe o terminal aberto |
| Com `http://` aparece outro site (página do IIS, XAMPP, Apache…) em vez do app | Outro servidor do PC ocupa a porta 80 em todas as redes | Use `https://` ou libere a porta 80: veja [Endereços que funcionam](#endereços-que-funcionam) |
| Erro 400 ao abrir `http://meu-pc` (nome curto) | O servidor está com uma versão antiga ou a porta 80 não foi publicada | Atualize, reinicie o `paradgma start` e rode `paradgma tailscale up` |
| Cai na tela de pareamento | Aparelho ainda não pareado ou sessão expirada | `paradgma generate` no PC e digite o código |
| O PC some da tailnet | PC suspenso ou desligado | Ligue/acorde o PC (Wake-on-LAN fica para depois) |

## Dúvidas

### Por que Tailscale? Comparação com as alternativas

A quantidade de computadores **não** é o que decide: o Tailscale também conecta vários computadores (o plano pessoal gratuito aceita 6 usuários e aparelhos ilimitados), e o Cloudflare Tunnel também serve para um PC só. O que decide, num programa que **controla o computador**, são estes critérios:

| Critério | Por que importa no Paradgma |
|---|---|
| **1. Nada exposto na internet** | Um endereço público vira alvo de varreduras e tentativas de login. O ideal é que só os seus aparelhos consigam sequer chegar ao PC. |
| **2. Ninguém no meio lê o tráfego** | Pedidos, capturas de tela e o cookie de sessão passam por ali. |
| **3. HTTPS válido sem domínio próprio** | O cookie de sessão é `Secure`: sem um certificado aceito pelo celular, o login não funciona. Certificado autoassinado dá erro no navegador. |
| **4. Funciona nos dados móveis e atrás de CGNAT** | A maioria das operadoras e muitos provedores de casa não dão IP público. |
| **5. Grátis para uso pessoal e fácil para iniciante** | O projeto é open source e pensado para uso doméstico. |

| Ferramenta | 1. Privado | 2. Ponta a ponta | 3. HTTPS sem domínio | 4. CGNAT | 5. Grátis / fácil | Veredito |
|---|---|---|---|---|---|---|
| **Tailscale** (`tailscale serve`) | ✅ só a sua tailnet | ✅ WireGuard | ✅ certificado `*.ts.net` automático | ✅ | ✅ 6 usuários, aparelhos ilimitados (uso não comercial) / app no celular | **Escolhido** |
| **NetBird** | ✅ | ✅ WireGuard | ❌ só IP privado; o HTTPS fica por sua conta | ✅ | ✅ 5 usuários e 100 máquinas na nuvem; pode ser auto-hospedado | Boa alternativa open source |
| **Headscale** + apps do Tailscale | ✅ | ✅ WireGuard | ❌ sem o `serve` com certificado automático | ✅ | ⚠️ grátis, mas exige um servidor seu, público, sempre ligado | Para quem não quer depender da empresa Tailscale |
| **ZeroTier** | ✅ | ✅ | ❌ só IP privado | ✅ | ⚠️ grátis só até 10 aparelhos | Funciona, mas sem HTTPS pronto |
| **WireGuard puro** | ✅ | ✅ | ❌ | ❌ exige IP público ou porta aberta no roteador | ⚠️ configuração manual de chaves | Difícil para iniciante |
| **[VPS própria](vps.md)** (WireGuard + Caddy) | ✅ | ⚠️ o HTTPS termina na sua VPS | ❌ exige domínio próprio | ✅ | ❌ paga a VPS e o domínio / mais etapas | **Alternativa pronta** no projeto |
| **Cloudflare Tunnel** (endereço público) | ❌ endereço público; restringir exige configurar o Cloudflare Access | ❌ o HTTPS termina na Cloudflare, que vê o tráfego | ⚠️ HTTPS automático, mas **exige domínio próprio** na Cloudflare | ✅ | ✅ Access grátis até 50 usuários / mais etapas (domínio, DNS, `cloudflared`, regras) | Feito para **publicar** serviços |
| **Cloudflare Tunnel + WARP** (rede privada) | ✅ | ❌ passa pela Cloudflare | ❌ | ✅ | ⚠️ Zero Trust, mais complexo de configurar | Possível, mas complexo |
| **ngrok** | ❌ público | ❌ passa pelo ngrok | ✅ domínio `ngrok-free.app` | ✅ | ⚠️ página de aviso antes do site e limites de tráfego no plano grátis | Feito para demonstrações |
| **Porta aberta no roteador** | ❌ | — | ❌ | ❌ | — | **Proibido** pelo projeto |
| **Só a rede local** (modo `lan`) | ✅ só a sua Wi-Fi | ✅ | ❌ precisa de certificado próprio | — | ✅ | Só dentro de casa |

**Conclusão:** o Tailscale é a única opção que cumpre os cinco critérios de uma vez. O ponto decisivo é o `tailscale serve`, que entrega **HTTPS válido sem domínio**, dentro de uma rede **que só os seus aparelhos alcançam**. O Cloudflare Tunnel é ótimo para **publicar** um site ou serviço na internet (para clientes, uma equipe ou o público), mas aqui isso seria um risco: o PC ganharia um endereço público, e a Cloudflare veria o tráfego.

O código do servidor não depende do Tailscale. Ele só escuta em `127.0.0.1`, então outras opções funcionam sem mudar a arquitetura. Uma já vem pronta: a [VPS própria](vps.md).

<sub>Limites dos planos conferidos em dezembro de 2026; podem mudar. Fontes: [Tailscale](https://tailscale.com/pricing), [NetBird](https://docs.netbird.io/manage/settings/plans-and-billing), [ZeroTier](https://www.zerotier.com/pricing), [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/setup), [ngrok](https://ngrok.com/docs/pricing-limits/free-plan-limits).</sub>

### Preciso deixar o Tailscale ligado no celular o tempo todo?

Só enquanto estiver usando o Paradgma. Sem a VPN do Tailscale ligada, o endereço `*.ts.net` não abre.

### Funciona fora de casa, nos dados móveis?

Sim. A tailnet funciona em qualquer rede; o PC só precisa estar ligado, conectado à internet e com o Paradgma rodando.

### Posso usar no notebook também?

Sim. Instale o Tailscale no notebook com a mesma conta e abra o mesmo endereço no navegador. Cada aparelho faz o próprio pareamento.

## Segurança

- **Nunca use `tailscale funnel`**: ele publica o serviço na **internet aberta**. O Paradgma deve ficar só na tailnet (`tailscale serve`).
- Não faça redirecionamento de portas no roteador.
- O servidor continua escutando só em `127.0.0.1`; quem atende a rede é o Tailscale.
- Mesmo dentro da tailnet, o acesso exige **pareamento** do aparelho (ver [seguranca.md](seguranca.md#2-autenticação-e-sessões)).
- Para restringir ainda mais, as ACLs do Tailscale (https://login.tailscale.com/admin/acls) podem liberar a porta 443 do PC só para o seu celular.

Mais detalhes sobre a rede: [seguranca.md](seguranca.md#1-rede). Alternativa sem Tailscale (só na rede local): [ideia.md](ideia.md#2-rede-local--sem-tailscale).
