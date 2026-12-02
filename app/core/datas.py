"""Utilitários de data e hora usados em mais de uma camada."""

from datetime import datetime, timezone


def agora_utc() -> datetime:
    """Momento atual em UTC, COM fuso.

    `datetime.now()` sem fuso gravaria o horário local do servidor: num servidor
    na nuvem (normalmente em UTC) as datas ficariam 3 horas deslocadas para quem
    está no Brasil, sem nada no dado que avisasse disso. Com o fuso gravado, o
    navegador converte para o horário local de quem está vendo.
    """
    return datetime.now(timezone.utc)


def como_utc(valor: datetime) -> datetime:
    """Garante o fuso UTC numa data/hora lida do banco.

    O SQLite não guarda fuso e devolve a data "sem fuso". Como a aplicação
    sempre grava em UTC, uma data sem fuso só pode estar em UTC. Sem isto,
    comparar com `agora_utc()` daria erro.
    """
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)
