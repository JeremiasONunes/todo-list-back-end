"""Entidade Tarefa: dados e regras de uma tarefa.

A regra RN-03 não está em nenhuma rota: ela está nos métodos `concluir` e
`reabrir`, que são o único caminho possível para mudar o status.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship, validates

from app.core.datas import agora_utc
from app.core.exceptions import TituloObrigatorio, ValorInvalido
from app.db.database import Base
from app.models.enums import PrioridadeTarefa, StatusTarefa


class Tarefa(Base):
    """Tarefa pertencente a um usuário."""

    __tablename__ = "tarefas"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(
        Integer, ForeignKey("usuarios.id"), nullable=False, index=True
    )
    titulo = Column(String(200), nullable=False)
    # Status e data de conclusão são privados porque estão amarrados entre si
    # pela RN-03: mexer em um sem o outro deixaria a tarefa em estado
    # inconsistente. Só `concluir` e `reabrir` podem alterá-los.
    _status = Column("status", String(20), nullable=False)
    prioridade = Column(String(20), nullable=False)
    prazo = Column(Date, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, default=agora_utc)
    atualizado_em = Column(
        DateTime(timezone=True), nullable=False, default=agora_utc, onupdate=agora_utc
    )
    _concluido_em = Column("concluido_em", DateTime(timezone=True), nullable=True)

    usuario = relationship("Usuario", back_populates="tarefas")

    def __init__(
        self,
        *,
        usuario_id: int,
        titulo: str,
        prioridade: PrioridadeTarefa | str = PrioridadeTarefa.MEDIA,
        prazo: date | None = None,
    ) -> None:
        """Cria uma tarefa sempre pendente e sem data de conclusão (RN-02).

        Não existe forma de criar uma tarefa já concluída: o status inicial não
        é parâmetro. Esta é a RN-02 garantida por construção, e não por
        disciplina de quem chama.
        """
        self.usuario_id = usuario_id
        self.titulo = titulo
        self.prioridade = prioridade
        self.prazo = prazo
        self._status = StatusTarefa.PENDENTE.value
        self._concluido_em = None

    # ---------------------------------------------------------------- leitura

    @hybrid_property
    def status(self) -> StatusTarefa:
        """Status atual, como membro do enum. Somente leitura.

        Não há setter: `tarefa.status = "concluida"` levanta `AttributeError`.
        Para mudar o status existem `concluir` e `reabrir`, que cuidam também
        da data de conclusão.
        """
        return StatusTarefa(self._status)

    @status.expression
    def status(cls):  # noqa: N805 - assinatura exigida pelo SQLAlchemy
        """Versão da propriedade usada dentro de consultas SQL.

        Permite escrever `filter(Tarefa.status == StatusTarefa.PENDENTE)` no
        repositório, mesmo com a coluna sendo privada.
        """
        return cls._status

    @property
    def concluido_em(self) -> datetime | None:
        """Momento da conclusão, ou `None` se a tarefa está pendente.

        Somente leitura: quem define este valor é a própria tarefa, ao ser
        concluída.
        """
        return self._concluido_em

    # -------------------------------------------------------------- operações

    def concluir(self, agora: datetime | None = None) -> None:
        """Conclui a tarefa e registra o momento (RN-03).

        Concluir uma tarefa já concluída não faz nada — em particular, **não**
        sobrescreve a data original. É esse caso que impede que editar o título
        de uma tarefa antiga falsifique a sua data de conclusão.
        """
        if self.status is StatusTarefa.CONCLUIDA:
            return
        self._status = StatusTarefa.CONCLUIDA.value
        self._concluido_em = agora or agora_utc()

    def reabrir(self) -> None:
        """Devolve a tarefa para pendente e apaga a data de conclusão (RN-03)."""
        if self.status is StatusTarefa.PENDENTE:
            return
        self._status = StatusTarefa.PENDENTE.value
        self._concluido_em = None

    def definir_status(
        self, novo_status: StatusTarefa | str, agora: datetime | None = None
    ) -> None:
        """Aplica o status informado pela operação correspondente.

        Existe para atender ao `PATCH`, que recebe o status como um campo
        qualquer, sem saber que por trás dele há duas operações distintas.
        """
        status = StatusTarefa(novo_status)
        if status is StatusTarefa.CONCLUIDA:
            self.concluir(agora)
        else:
            self.reabrir()

    def esta_atrasada(self, hoje: date | None = None) -> bool:
        """Informa se o prazo venceu com a tarefa ainda pendente.

        Tarefa sem prazo nunca está atrasada; tarefa concluída também não,
        mesmo que tenha sido concluída depois do prazo.
        """
        if self.prazo is None or self.status is StatusTarefa.CONCLUIDA:
            return False
        return self.prazo < (hoje or date.today())

    def pertence_a(self, usuario_id: int) -> bool:
        """Informa se a tarefa é de um determinado usuário."""
        return self.usuario_id == usuario_id

    # -------------------------------------------------------------- validação

    @validates("titulo")
    def _validar_titulo(self, _campo: str, valor: str) -> str:
        """Recusa título vazio, aqui e em qualquer ponto do programa."""
        if valor is None or not valor.strip():
            raise TituloObrigatorio()
        return valor.strip()

    @validates("prioridade")
    def _validar_prioridade(self, _campo: str, valor: object) -> str:
        """Aceita o enum ou o texto correspondente, e grava sempre o texto."""
        try:
            return PrioridadeTarefa(valor).value
        except ValueError as erro:
            permitidos = ", ".join(p.value for p in PrioridadeTarefa)
            raise ValorInvalido(
                f"Prioridade inválida. Valores aceitos: {permitidos}."
            ) from erro

    def __repr__(self) -> str:
        return (
            f"<Tarefa id={self.id} titulo={self.titulo!r} "
            f"status={self._status!r}>"
        )
