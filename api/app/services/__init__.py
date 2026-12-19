"""Camada de serviços: regras e lógica da aplicação.

Os routers só recebem a requisição, validam e chamam um serviço.
Os serviços não conhecem HTTP (nada de Request/Response aqui).
"""
