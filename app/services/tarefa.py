"""Operações sobre as tarefas do usuário autenticado."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.core.exceptions import AcessoNaoAutorizado, TarefaNaoEncontrada
from app.models import Tarefa
from app.models.enums import PrioridadeTarefa, StatusTarefa
from app.repositories import FiltroDeTarefas, PaginaDeTarefas, TarefaRepositorio


# Sentinela para distinguir "campo não enviado" de "campo enviado como null".
# Sem ela, não haveria como diferenciar um PATCH que não menciona o prazo de
# um PATCH que pede explicitamente para apagá-lo.
NAO_INFORMADO: Any = object()


@dataclass(frozen=True)
class AlteracoesDaTarefa:
    """Campos que um PATCH pediu para alterar.

    Cada campo começa com a sentinela `NAO_INFORMADO`; só os que o cliente
    enviou recebem valor.
    """

    titulo: Any = NAO_INFORMADO
    status: Any = NAO_INFORMADO
    prioridade: Any = NAO_INFORMADO
    prazo: Any = NAO_INFORMADO

    def informado(self, campo: str) -> bool:
        """Informa se o cliente enviou este campo."""
        return getattr(self, campo) is not NAO_INFORMADO


@dataclass(frozen=True)
class Resumo:
    """Os números do Painel de um usuário.

    As análises da página Analytics (taxa, concluídas por dia...) ficam em
    `services/analytics.py`, calculadas com pandas.
    """

    total: int
    pendentes: int
    concluidas: int
    atrasadas: int


class TarefaServico:
    """Operações sobre as tarefas do usuário autenticado.

    Toda operação recebe o id de quem está pedindo. Isso não é desconfiança
    exagerada: é a única forma de garantir que ninguém leia, altere ou apague
    a tarefa de outra pessoa só por adivinhar um id.
    """

    def __init__(self, tarefas: TarefaRepositorio) -> None:
        self._tarefas = tarefas

    def criar(
        self,
        usuario_id: int,
        titulo: str,
        prioridade: PrioridadeTarefa,
        prazo: date | None,
    ) -> Tarefa:
        """Cria uma tarefa para o usuário autenticado.

        A RN-02 (toda tarefa nasce pendente) é garantida pelo construtor da
        `Tarefa`. A RN-04 (o dono existe) é garantida pela autenticação: o id
        vem de um token conferido, não do corpo da requisição.
        """
        tarefa = Tarefa(
            usuario_id=usuario_id,
            titulo=titulo,
            prioridade=prioridade,
            prazo=prazo,
        )
        return self._tarefas.salvar(tarefa)

    def listar(self, filtro: FiltroDeTarefas) -> PaginaDeTarefas:
        """Lista as tarefas conforme os critérios informados."""
        return self._tarefas.listar(filtro)

    def buscar(self, tarefa_id: int, usuario_id: int) -> Tarefa:
        """Devolve uma tarefa do usuário.

        Raises:
            TarefaNaoEncontrada: se não existir tarefa com este id.
            AcessoNaoAutorizado: se a tarefa for de outro usuário.
        """
        tarefa = self._tarefas.buscar_por_id(tarefa_id)
        if tarefa is None:
            raise TarefaNaoEncontrada()
        if not tarefa.pertence_a(usuario_id):
            raise AcessoNaoAutorizado()
        return tarefa

    def atualizar(
        self, tarefa_id: int, usuario_id: int, alteracoes: AlteracoesDaTarefa
    ) -> Tarefa:
        """Aplica as alterações informadas e devolve a tarefa atualizada.

        A RN-03 não aparece aqui: a mudança de status é delegada a
        `Tarefa.definir_status`, que sabe concluir, reabrir e preservar a data
        original. O serviço apenas encaminha a intenção.

        Raises:
            TarefaNaoEncontrada: se não existir tarefa com este id.
            AcessoNaoAutorizado: se a tarefa for de outro usuário.
        """
        tarefa = self.buscar(tarefa_id, usuario_id)

        if alteracoes.informado("titulo"):
            tarefa.titulo = alteracoes.titulo
        if alteracoes.informado("prioridade"):
            tarefa.prioridade = alteracoes.prioridade
        if alteracoes.informado("prazo"):
            tarefa.prazo = alteracoes.prazo
        if alteracoes.informado("status"):
            tarefa.definir_status(StatusTarefa(alteracoes.status))

        return self._tarefas.salvar(tarefa)

    def remover(self, tarefa_id: int, usuario_id: int) -> None:
        """Remove a tarefa definitivamente.

        Raises:
            TarefaNaoEncontrada: se não existir tarefa com este id.
            AcessoNaoAutorizado: se a tarefa for de outro usuário.
        """
        self._tarefas.remover(self.buscar(tarefa_id, usuario_id))

    def resumo(self, usuario_id: int, hoje: date | None = None) -> Resumo:
        """Calcula os números do Painel: total, pendentes, concluídas e atrasadas.

        É a mesma conta que a `DashboardPage` do front-end faz hoje no
        navegador. `hoje` pode ser informado nos testes, para usar datas fixas.
        """
        hoje = hoje or date.today()
        tarefas = self._tarefas.todas_do_usuario(usuario_id)
        concluidas = sum(1 for t in tarefas if t.status is StatusTarefa.CONCLUIDA)

        return Resumo(
            total=len(tarefas),
            pendentes=len(tarefas) - concluidas,
            concluidas=concluidas,
            atrasadas=sum(1 for t in tarefas if t.esta_atrasada(hoje)),
        )
