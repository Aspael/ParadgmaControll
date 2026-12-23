# Ligar computador

Com o PC desligado, o Paradgma também está desligado. Quem liga o PC é um **equipamento seu**, sempre ligado (Arduino com Wi-Fi, ESP32, Raspberry Pi, mini PC), que o celular alcança pelo Tailscale. O Paradgma guarda o endereço dele e mostra o botão **Ligar agora**. O hardware e o programa do equipamento ficam por sua conta.

## O que o equipamento precisa fazer

1. **Responder a um endereço HTTP** aberto pelo navegador (`GET`), por exemplo `http://192.168.0.50/ligar`, e então ligar o PC: por Wake-on-LAN ou acionando o botão de ligar.
2. **Ser alcançado pelo Tailscale**, de uma destas formas:
   - Tailscale instalado no próprio equipamento (Raspberry Pi, mini PC): `https://ligador.tailXXXX.ts.net/ligar`.
   - Placas que não rodam o Tailscale oficial (Arduino, ESP32): outro aparelho da casa com Tailscale divulga a rede como [subnet router](https://tailscale.com/docs/features/subnet-routers), e o celular usa o IP local da placa.
3. **Pedir uma chave**, por exemplo `/ligar?chave=...`. Sem ela, qualquer aparelho que alcance o endereço liga o PC.

Se o equipamento aciona o botão, confira antes se o PC já está ligado, porque o toque pode suspendê-lo ou desligá-lo. Para isso existe `GET https://meu-pc.tailXXXX.ts.net/api/health`: responde sem login enquanto o Paradgma está aberto. A falta de resposta não garante que o PC está desligado (o Paradgma pode estar fechado).

## No Paradgma

Com o PC ligado, abra **Ferramentas › Ligar computador**, informe o endereço e salve. São aceitos `*.ts.net`, `100.64.0.0/10` e IPs de rede local. O **(i)** ao lado da ferramenta mostra este passo a passo com imagens.

Se preferir, preencha `[wake] url` no [`config.toml`](configuracao.md#wake): ele vale no lugar do endereço salvo pelo app.

Salve o endereço também na tela inicial do celular: com o PC desligado, o Paradgma só funciona se já estiver aberto.

**Wi-Fi:** um PC desligado normalmente não acorda por Wake-on-LAN sem cabo de rede. Nesse caso, acione o botão de ligar.
