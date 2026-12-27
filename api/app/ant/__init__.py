"""Modo Ant: agentes que resolvem um plano juntos, por um quadro (blackboard).

- store.py     o banco: a única fonte da verdade (plano, tasks, runs, quadro e eventos)
- board.py     a pasta do plano (rule.md, plan.md, board.md, references/...) e o prompt
- tools.py     as ferramentas do quadro, as mesmas para todos os agentes
- mcp.py       servidor MCP local que leva essas ferramentas aos programas de IA
- adapters.py  um adaptador por IA: create_agent (LangChain) OU programa (CLI)
- graph.py     o controle: sincronizar_board → executar_agente | executar_cli → sincronizar_board
- service.py   formulário, orçamento (Neurix), sessões e painel
"""
