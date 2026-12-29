# AI chat: edit files and revert

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/chat-ia.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

From the phone you talk to Claude Code, Codex, OpenCode or Ollama installed on the PC. The first three can also change files, if you allow it. Ollama only queries PC data. The app opens in Portuguese and can be switched to English or Spanish; button names here are the Portuguese ones.

## Open the chat

1. Tap **Integrações** (Integrations), open the program and tap **Conversar** (Chat).
2. If the app asks, tap **Pedir acesso** (Request access) and type the code shown on the PC.
3. Choose the **Permissão** (permission) and the **Pasta** (folder) before the first message.

The folders listed come from [`[permissions]`](configuration.md) in `config.toml`. To add your project, for example:

```toml
[permissions]
project_folders = ["~/Desktop/MyProject"]
```

Restart Paradgma after changing the folders.

## Permissions

| Permission | What the AI can do | How to allow it |
|---|---|---|
| **Só leitura** (read-only) | Read the files in the folder | Allowed by default |
| **Editar arquivos** (edit files) | Create and change files in the folder | Allowed by default |
| **Arquivos e comandos** (files and commands) | The above, plus run commands | `allow_commands = true` in `[agents]` |
| **Acesso completo ao PC** (full PC access) | Read, change and delete in any folder and run commands, without asking | PC panel, under **Configuração › Integrações**, or `allow_full = true` in `[agents]` |

The last two can only be turned on at the PC and apply immediately. Turn full access on when you need it and off afterwards: the AI can make mistakes, and malicious text in a file may try to give it orders.

## Revert

When the AI changes files, the answer lists what was created, changed or deleted.

1. Tap **Reverter** (Revert).
2. Uncheck what you want to keep, including anything you changed yourself while the AI was answering.
3. Confirm.

The files go back to how they were before that answer, and created ones are deleted. A file changed after the answer is left as it is. To undo several answers, start from the last one.

**Cannot be reverted:**

- what commands changed outside the chosen folder;
- files over 10 MB and folders such as `.git`, `node_modules` and `.venv`;
- a file outside the folder that the AI overwrote without reading first (the list says so);
- answers from a previous conversation or from before Paradgma was closed: the copies are deleted.

Reverting is not a backup. The full rules are in [Security](security.md#integrations-chat).
