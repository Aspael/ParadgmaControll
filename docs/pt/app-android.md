# App Android (APK)

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/android-app.md)</sub>

O app abre o Paradgma do seu PC em tela cheia, sem digitar o endereço toda vez. Ele é um **TWA** (*Trusted Web Activity*): quem mostra as telas é o Chrome do celular, e tudo continua vindo do seu PC. Precisa do Android 8 ou mais novo, com o Chrome.

## Instalar

No celular, baixe o arquivo `.apk` na [página de releases](https://github.com/Aspael/ParadgmaControll/releases/latest) e abra. O Android pede para liberar o navegador como fonte de instalação. O Paradgma do PC precisa ser o 0.5.0 ou mais novo para ter avisos, compartilhar e o quadro.

## Usar

O endereço pode ser o do Tailscale ou o domínio da sua VPS, sempre com `https`. Para a VPS, toque em **Entrar com endereço da VPS**. O IP da VPS não serve, porque o certificado é do domínio. Dá para salvar os dois, mas o Android só mantém uma VPN ligada por vez.

1. Ligue a VPN no celular: o [Tailscale](tailscale.md) ou o WireGuard da [sua VPS](vps.md).
2. Abra o app e digite o endereço que aparece no painel do PC, em **Início › Endereço do celular**.
3. Toque em **Conectar**. O app só salva o endereço se o teste der certo.
4. No primeiro acesso aparece a tela **Parear este aparelho**. No painel do PC, clique em **Conectar celular** e digite o código. Se preferir, use o QR Code.

Os computadores salvos ficam na tela inicial do app, com **Conectar** e **Remover**. **+ Adicionar computador** inclui outro. Remover tira só da lista: para cortar o acesso do celular, remova-o também em **Aparelhos**, no painel do PC.

O pareamento fica no Chrome. Se o Chrome do celular já estava pareado, o app entra direto. Limpar os dados do Chrome desfaz o pareamento.

### Idioma

As bandeiras no fim da tela inicial trocam o app entre português, inglês e espanhol. Sem escolher, ele segue o idioma do celular.

A escolha vale também para o Paradgma que abre depois de conectar, se o do PC for o 0.5.1 ou mais novo. Se você mudar o idioma lá, em **Ajustes › Idioma**, ele fica como você deixou até trocar de bandeira de novo.

## Ler o QR Code

No painel do PC, clique em **Conectar celular**. No app, toque em **Ler QR Code do painel** e aponte. Ele preenche o endereço, testa, salva e abre o pareamento com o código já digitado. O leitor é do Google Play Services, então o app não pede acesso à câmera. Na primeira vez ele pode levar um minuto para baixar.

## Avisos com Aprovar e Negar

1. Abra **Ajustes › Notificações**, ligue **Avisos no celular** e aceite a permissão.
2. Toque em **Enviar aviso de teste**.

Chega um aviso quando uma tarefa do modo Ant pede aprovação, com **Aprovar** e **Negar** na própria notificação, quando um plano termina ou para, e quando outro aparelho é pareado. Os avisos dos planos só vão para aparelhos liberados para o modo Ant.

- **App aberto:** o aviso chega ao vivo pela VPN (SSE) e aparece no topo da tela.
- **App fechado:** chega por push, pelo Google Play Services. Precisa de internet no PC e no celular.
- **Aprovar ou negar** fala direto com o PC, então a VPN precisa estar ligada. Se não estiver, o aviso volta dizendo que falhou, com os botões.

Os avisos podem aparecer em nome do **Chrome**, com os mesmos botões. Para saírem em nome do Paradgma:

- **Tailscale:** abra **Configurações do Android › Apps › Paradgma › Abrir por padrão** e adicione o endereço do PC. O Android não faz isso sozinho, porque o endereço está dentro da sua VPN.
- **VPS própria:** o APK publicado não conhece o seu domínio, então ele não aparece nessa tela. [Compile um APK com ele](#apk-com-o-domínio-da-sua-vps) e faça o mesmo caminho.

## Compartilhar com o Paradgma

Em qualquer app, toque em **Compartilhar › Paradgma**: uma mensagem do WhatsApp, um PDF do Drive, a foto de um quadro. Com um computador salvo, o app vai direto; com mais de um, você escolhe.

Na tela **Nova tarefa**, diga o que fazer e escolha um plano novo ou um que esteja parado. **Só salvar** deixa para depois, e **Salvar e iniciar** começa na hora. Os arquivos (até 25 MB cada) ficam na pasta `recebidos/` do plano. Ler foto e PDF depende da IA escolhida.

## Quadro de parede

O botão de colunas no topo abre o quadro em `/board`, para deixar num tablet ou monitor. São 5 linhas (livre, em execução, aguardando aprovação, bloqueado e feito), com **Aprovar** e **Recusar** no cartão. Ele segue o plano em execução e mantém a tela acesa. Toque no botão de tela cheia para esconder o resto.

A economia de bateria do Android pode apagar a tela mesmo assim. O canto do quadro mostra se ela está presa.

## Atualizar o app

Ao abrir, o app consulta o último release no GitHub. Se houver um APK mais novo, aparece **Baixar e instalar**. O arquivo só é aceito se a soma SHA-256 for a informada pelo GitHub, e o Android recusa um APK assinado com outra chave. Na primeira vez ele pede para liberar o Paradgma como fonte de instalação.

O PC é atualizado à parte: **Ajustes** avisa quando há versão nova, e a instalação é feita no computador.

## O teste de conexão

Antes de salvar, e a cada **Conectar**, o app faz `GET /api/health` no endereço e confere o certificado.

| Mensagem | O que quer dizer |
|---|---|
| VPN desligada | Não alcançou o PC e não há VPN ligada no celular |
| O computador não respondeu | A VPN está ligada, mas o PC está desligado, sem internet ou o endereço está errado |
| Certificado inválido | O HTTPS não é confiável: vencido, de outro endereço ou não emitido |
| Paradgma parado no PC | O endereço respondeu, mas o servidor do Paradgma está parado |
| Não é o Paradgma | Outro site ou programa respondeu nesse endereço |

## A barra de endereço aparece

O Chrome só esconde a barra depois de ler `https://<seu endereço>/.well-known/assetlinks.json`, que o Paradgma do PC serve. Se ela aparece, o Paradgma do PC é antigo e não tem esse arquivo, ou o APK foi assinado com outra chave. O resto funciona igual.

## Código

Tudo em `android/` é Kotlin: o app, os testes e os scripts do Gradle (`.kts`). As telas são Jetpack Compose. Em XML fica só o que o Android exige: manifesto, textos, cores e ícones.

| Pacote | O que faz |
|---|---|
| `data` | Endereço, computadores salvos, teste de conexão e busca de atualização |
| `device` | O que depende do aparelho: abrir o TWA, QR Code, compartilhar, instalar e VPN |
| `ui` | As telas, o tema e o `MainViewModel`, que decide o que acontece |

O `MainViewModel` expõe um `StateFlow` que a tela desenha, e manda para a `MainActivity` só o que ela precisa fazer: abrir a página ou o instalador. A rede passa pela interface `Network`, que os testes trocam por uma falsa.

## Compilar

Precisa do JDK 17, do SDK do Android (plataforma 35) e do Gradle 8.9 ou mais novo da série 8. Na pasta `android/`:

```powershell
$env:PARADGMA_KEYSTORE_PROPERTIES = "C:\caminho\keystore.properties"
gradle testReleaseUnitTest assembleRelease
```

O APK sai em `android/app/build/outputs/apk/release/`. O `keystore.properties` tem `storeFile`, `storePassword`, `keyAlias` e `keyPassword`. Sem ele, o APK sai sem assinatura e não instala.

### APK com o domínio da sua VPS

Só é preciso para os avisos saírem em nome do Paradgma. Conectar, parear e compartilhar já funcionam com o APK publicado. Antes de compilar, informe só o domínio:

```powershell
$env:PARADGMA_APP_HOST = "paradgma.exemplo.com"
```

- **Não publique esse APK:** quem o abrir consegue ler o domínio.
- **Chave:** só instala por cima do APK publicado se for assinado com a mesma chave. Com outra, desinstale antes. Os endereços salvos se perdem, e o Chrome volta a mostrar a barra de endereço se você não trocar também a impressão digital.
- **Atualizações:** **Baixar e instalar** traz o APK publicado, sem o seu domínio. Para mantê-lo, compile de novo a cada versão.

### A chave

A chave **nunca** vai para o Git. Se você usar uma chave sua, troque também a impressão digital em `ANDROID_ASSET_LINKS`, em `api/app/main.py`. Quem perde a chave não consegue mais atualizar o app já instalado: guarde uma cópia.
