"""Paradgma no PC: ícone na bandeja + painel (Paradgma.exe ou `paradgma desktop`).

- `server.py`: mantém o servidor no ar (o mesmo supervisor do `paradgma start`).
- `panel.py`: as ações do painel (código de pareamento, aparelhos, terminal, config).
- `config_edit.py`: muda opções do config.toml sem perder os comentários.
- `winreg_utils.py`: iniciar com o Windows e chave da IA nas variáveis do usuário.
- `gui.py`: janela (WebView2) e ícone na bandeja.

As ações do painel são chamadas Python expostas só para a janela do painel
(ponte JS do pywebview); nenhuma rota de administração existe na API, então nada
disso é alcançável pela rede.
"""
