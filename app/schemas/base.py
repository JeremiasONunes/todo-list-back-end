"""Peças comuns a todos os schemas: tradução camelCase e datas em UTC."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


def _garantir_utc(valor: datetime) -> datetime:
    """Acrescenta o fuso UTC a uma data/hora que veio do banco sem ele.

    O PostgreSQL devolve as datas com fuso; o SQLite (usado nos testes) não
    guarda fuso. Como a aplicação sempre grava em UTC, uma data sem fuso só
    pode estar em UTC — este ajuste garante que o JSON saia igual nos dois
    bancos: `2026-10-01T16:00:00Z`, e nunca um horário ambíguo.
    """
    return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)


# Tipo reutilizável: uma data/hora que sempre sai na resposta com o fuso.
DataHoraUTC = Annotated[datetime, AfterValidator(_garantir_utc)]


class EsquemaDeEntrada(BaseModel):
    """Base dos schemas que recebem dados do cliente.

    Campos desconhecidos são ignorados (padrão do Pydantic). Assim, um cliente
    que ainda envie `usuarioId` ao criar uma tarefa não recebe erro — o valor
    simplesmente não é usado, porque o dono vem do token.
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class EsquemaDeSaida(BaseModel):
    """Base dos schemas que devolvem dados ao cliente.

    `from_attributes=True` permite devolver o objeto do modelo direto da rota:
    o Pydantic lê os atributos — inclusive os que são propriedades, como
    `status` e `concluido_em` — e monta o JSON.
    """

    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, from_attributes=True
    )
