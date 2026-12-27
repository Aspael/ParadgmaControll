"""MCPs: ferramentas a mais para os agentes do modo Ant.

- client.py    fala o protocolo MCP com um programa do PC (entrada/saída) ou um endereço HTTP
- builtin.py   os que o próprio Paradgma faz: memória (lessons.md), páginas da web e Tailscale
- service.py   a lista, ligar/desligar, testar, acrescentar, e o Hub que serve uma tarefa

Os agentes nunca falam direto com um MCP de fora: o Paradgma recebe a chamada e repassa.
Assim os mesmos valem para todos os agentes, e a permissão é conferida num lugar só.
"""
