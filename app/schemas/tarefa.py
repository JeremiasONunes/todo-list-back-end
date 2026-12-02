"""Contrato JSON de tarefa e do resumo (Painel/Analytics)."""

from datetime import date

from pydantic import Field

from app.models.enums import PrioridadeTarefa, StatusTarefa
from app.schemas.base import DataHoraUTC, EsquemaDeEntrada, EsquemaDeSaida


# ------------------------------------------------------------------ Tarefa

class TarefaCreate(EsquemaDeEntrada):
    """Dados recebidos na criação de uma tarefa.

    Não há `usuarioId`: o dono é sempre quem está autenticado. O status
    também não é aceito: toda tarefa nasce pendente (RN-02).
    """

    titulo: str = Field(min_length=1, max_length=200)
    prioridade: PrioridadeTarefa = PrioridadeTarefa.MEDIA
    prazo: date | None = None


class TarefaUpdate(EsquemaDeEntrada):
    """Campos que podem ser alterados. Todos opcionais (atualização parcial)."""

    titulo: str | None = Field(default=None, min_length=1, max_length=200)
    status: StatusTarefa | None = None
    prioridade: PrioridadeTarefa | None = None
    prazo: date | None = None


class TarefaOut(EsquemaDeSaida):
    """Representação completa de uma tarefa nas respostas da API."""

    id: int
    usuario_id: int
    titulo: str
    status: StatusTarefa
    prioridade: PrioridadeTarefa
    prazo: date | None
    criado_em: DataHoraUTC
    atualizado_em: DataHoraUTC
    concluido_em: DataHoraUTC | None


# ------------------------------------------------------------------ Resumo

class ResumoOut(EsquemaDeSaida):
    """Números do Painel, calculados no servidor.

    As análises da página Analytics têm o seu próprio contrato, em
    `schemas/analytics.py`.
    """

    total: int
    pendentes: int
    concluidas: int
    atrasadas: int
