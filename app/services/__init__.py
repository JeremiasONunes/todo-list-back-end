"""Serviços de aplicação: onde as operações do sistema são orquestradas.

Um serviço recebe repositórios e colaboradores pelo construtor (injeção de
dependência), aplica as regras de negócio e levanta exceções de domínio. Ele
não conhece HTTP: não importa `fastapi`, não devolve códigos de status. O
mesmo serviço funcionaria em um programa de terminal.
"""

from app.services.analytics import Analytics, AnalyticsServico
from app.services.senha import SenhaServico
from app.services.tarefa import NAO_INFORMADO, AlteracoesDaTarefa, Resumo, TarefaServico
from app.services.usuario import Sessao, UsuarioServico

__all__ = [
    "NAO_INFORMADO",
    "AlteracoesDaTarefa",
    "Analytics",
    "AnalyticsServico",
    "Resumo",
    "Sessao",
    "SenhaServico",
    "TarefaServico",
    "UsuarioServico",
]
