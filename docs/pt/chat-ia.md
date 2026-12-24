# Chat com a IA: editar arquivos e reverter

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/ai-chat.md)</sub>

Pelo celular você conversa com o Claude Code, o Codex, o OpenCode ou o Ollama instalados no PC. Os três primeiros também alteram arquivos, se você permitir. O Ollama só consulta dados do PC.

## Abrir o chat

1. Toque em **Integrações**, abra o programa e toque em **Conversar**.
2. Se o app pedir, toque em **Pedir acesso** e digite o código que aparece no PC.
3. Escolha a **Permissão** e a **Pasta** antes da primeira mensagem.

As pastas da lista vêm de [`[permissions]`](configuracao.md) no `config.toml`. Para incluir seu projeto, por exemplo:

```toml
[permissions]
project_folders = ["~/Desktop/MeuProjeto"]
```

Reinicie o Paradgma depois de mudar as pastas.

## Permissões

| Permissão | O que a IA pode fazer | Como liberar |
|---|---|---|
| **Só leitura** | Ler os arquivos da pasta | Já vem liberada |
| **Editar arquivos** | Criar e alterar arquivos da pasta | Já vem liberada |
| **Arquivos e comandos** | O anterior e rodar comandos | `allow_commands = true` em `[agents]` |
| **Acesso completo ao PC** | Ler, alterar e apagar em qualquer pasta e rodar comandos, sem perguntar | Painel do PC, em **Configuração › Integrações**, ou `allow_full = true` em `[agents]` |

As duas últimas só se ligam no PC e valem na hora. Ligue o acesso completo quando for usar e desligue depois: a IA pode errar, e um texto malicioso num arquivo pode tentar dar ordens a ela.

## Reverter

Quando a IA muda arquivos, a resposta mostra a lista do que foi criado, alterado ou apagado.

1. Toque em **Reverter**.
2. Desmarque o que quiser manter, inclusive o que você mesmo mudou enquanto a IA respondia.
3. Confirme.

Os arquivos voltam a ser como eram antes daquela resposta, e os criados são apagados. Se um arquivo mudou depois da resposta, ele fica como está. Para voltar várias respostas, comece pela última.

**Não dá para reverter:**

- o que comandos mudaram fora da pasta escolhida;
- arquivos com mais de 10 MB e pastas como `.git`, `node_modules` e `.venv`;
- um arquivo fora da pasta que a IA sobrescreveu sem ler antes (a lista avisa);
- respostas de uma conversa anterior ou de antes de fechar o Paradgma: as cópias são apagadas.

Reverter não substitui um backup. As regras completas estão em [Segurança](seguranca.md#chat-das-integrações).
