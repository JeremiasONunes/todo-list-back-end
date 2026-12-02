"""Análise de dados das tarefas com pandas — os números da página Analytics.

É o ÚNICO arquivo do projeto que usa pandas. A ideia é a mesma de qualquer
análise de dados:

1. transformar a lista de tarefas numa TABELA (`DataFrame`), uma linha por
   tarefa e uma coluna por informação (status, prioridade, datas...);
2. responder perguntas sobre a tabela inteira de uma vez — "quantas foram
   concluídas em cada dia?", "qual o tempo médio?" — sem escrever `for`.

As quatro primeiras métricas são as mesmas que a `AnalyticsPage` do front-end
calcula hoje no navegador; as três últimas são análises novas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pandas as pd

from app.models import Tarefa
from app.models.enums import PrioridadeTarefa, StatusTarefa
from app.repositories import TarefaRepositorio

# Nomes dos dias da semana na ordem do pandas: `dayofweek` 0 = segunda ... 6 = domingo.
DIAS_DA_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]


def arredondar(valor: float) -> int:
    """Arredonda como o `Math.round` do JavaScript: 12,5 vira 13.

    O `round()` do Python arredonda os casos de ",5" para o número PAR mais
    próximo (12,5 vira 12). Para o backend e o front mostrarem exatamente o
    mesmo número, usamos a regra do front.
    """
    return math.floor(valor + 0.5)


@dataclass(frozen=True)
class Analytics:
    """Resultado da análise das tarefas de um usuário."""

    total: int
    concluidas: int
    taxa_conclusao: int
    concluidas_na_janela: int
    concluidas_por_dia: list[dict]
    pendentes_por_prioridade: dict[PrioridadeTarefa, int]
    tempo_medio_conclusao_dias: float | None
    concluidas_por_dia_da_semana: dict[str, int]
    percentual_no_prazo: int | None


class AnalyticsServico:
    """Calcula as análises da página Analytics a partir das tarefas do usuário."""

    def __init__(self, tarefas: TarefaRepositorio) -> None:
        self._tarefas = tarefas

    def calcular(self, usuario_id: int, dias: int = 7, hoje: date | None = None) -> Analytics:
        """Monta a tabela de tarefas do usuário e calcula as 7 métricas.

        `dias` é o tamanho da janela de "concluídas por dia" (padrão: 7, como
        no front). `hoje` pode ser informado nos testes, para usar datas fixas.
        """
        hoje = hoje or date.today()
        tabela = self._montar_tabela(self._tarefas.todas_do_usuario(usuario_id))

        # Filtros booleanos: uma coluna de True/False, uma linha por tarefa.
        # `tabela[concluida]` devolve só as linhas em que o valor é True.
        concluida = tabela["status"] == StatusTarefa.CONCLUIDA.value
        concluidas = tabela[concluida]
        pendentes = tabela[~concluida]  # `~` inverte: True vira False e vice-versa

        total = len(tabela)
        por_dia = self._concluidas_por_dia(concluidas, dias, hoje)

        return Analytics(
            total=total,
            concluidas=len(concluidas),
            taxa_conclusao=arredondar(len(concluidas) / total * 100) if total else 0,
            concluidas_na_janela=sum(item["quantidade"] for item in por_dia),
            concluidas_por_dia=por_dia,
            pendentes_por_prioridade=self._pendentes_por_prioridade(pendentes),
            tempo_medio_conclusao_dias=self._tempo_medio_conclusao(concluidas),
            concluidas_por_dia_da_semana=self._por_dia_da_semana(concluidas),
            percentual_no_prazo=self._percentual_no_prazo(concluidas),
        )

    # ------------------------------------------------------------ a tabela

    @staticmethod
    def _montar_tabela(tarefas: list[Tarefa]) -> pd.DataFrame:
        """Transforma a lista de tarefas num DataFrame (uma linha por tarefa).

        As datas são lidas em UTC (`utc=True`): o PostgreSQL devolve as datas
        com fuso e o SQLite dos testes devolve sem fuso — mas como a aplicação
        grava sempre em UTC, uma data sem fuso também está em UTC. Depois, cada
        data é convertida para o fuso do servidor, que decide "em que dia" ela
        aconteceu. Tarefa sem data de conclusão fica com `NaT` ("not a time",
        o vazio das datas no pandas).
        """
        fuso_do_servidor = datetime.now().astimezone().tzinfo
        tabela = pd.DataFrame(
            {
                "status": [t.status.value for t in tarefas],
                "prioridade": [t.prioridade for t in tarefas],
                "prazo": [t.prazo for t in tarefas],
                "criado_em": [t.criado_em for t in tarefas],
                "concluido_em": [t.concluido_em for t in tarefas],
            }
        )
        for coluna in ("criado_em", "concluido_em"):
            tabela[coluna] = pd.to_datetime(tabela[coluna], utc=True).dt.tz_convert(
                fuso_do_servidor
            )
        # Só o DIA da conclusão (sem hora), para agrupar por dia.
        tabela["dia_conclusao"] = tabela["concluido_em"].dt.date
        return tabela

    # ------------------------------------------- as métricas que o front já usa

    @staticmethod
    def _concluidas_por_dia(concluidas: pd.DataFrame, dias: int, hoje: date) -> list[dict]:
        """Quantas tarefas foram concluídas em cada um dos últimos `dias` dias.

        `value_counts()` conta quantas vezes cada dia aparece. Dias sem nenhuma
        conclusão não aparecem na contagem — o `reindex` cria a janela completa
        (do mais antigo até hoje) e preenche os que faltam com 0.
        """
        janela = [hoje - timedelta(days=n) for n in range(dias - 1, -1, -1)]
        contagem = concluidas["dia_conclusao"].value_counts().reindex(janela, fill_value=0)
        return [{"dia": dia, "quantidade": int(qtd)} for dia, qtd in contagem.items()]

    @staticmethod
    def _pendentes_por_prioridade(pendentes: pd.DataFrame) -> dict[PrioridadeTarefa, int]:
        """Quantas tarefas pendentes há em cada prioridade, da mais urgente à menor."""
        ordem = [p.value for p in sorted(PrioridadeTarefa, key=lambda p: p.peso)]
        contagem = pendentes["prioridade"].value_counts().reindex(ordem, fill_value=0)
        return {PrioridadeTarefa(prioridade): int(qtd) for prioridade, qtd in contagem.items()}

    # ------------------------------------------------- análises novas (pandas)

    @staticmethod
    def _tempo_medio_conclusao(concluidas: pd.DataFrame) -> float | None:
        """Em média, quantos dias uma tarefa leva da criação até ser concluída.

        Subtrair duas colunas de datas dá uma coluna de DURAÇÕES; `.dt.total_seconds()`
        converte cada duração em segundos e `86400` (segundos num dia) converte em
        dias. `.mean()` tira a média da coluna inteira de uma vez.
        """
        if concluidas.empty:
            return None
        duracao = concluidas["concluido_em"] - concluidas["criado_em"]
        return round(float((duracao.dt.total_seconds() / 86400).mean()), 1)

    @staticmethod
    def _por_dia_da_semana(concluidas: pd.DataFrame) -> dict[str, int]:
        """Em que dias da semana as tarefas são concluídas (todo o histórico).

        `.dt.dayofweek` dá o dia da semana de cada data (0 = segunda). Depois é
        a mesma receita: contar com `value_counts` e completar com 0 os dias
        que não aparecem.
        """
        contagem = (
            concluidas["concluido_em"].dt.dayofweek.value_counts().reindex(range(7), fill_value=0)
        )
        return {DIAS_DA_SEMANA[numero]: int(qtd) for numero, qtd in contagem.items()}

    @staticmethod
    def _percentual_no_prazo(concluidas: pd.DataFrame) -> int | None:
        """Das tarefas concluídas que tinham prazo, quantas % foram no prazo.

        "No prazo" = concluída até o próprio dia do prazo. Tarefas sem prazo
        ficam de fora da conta (`notna()` = "não está vazio"). Sem nenhuma
        tarefa concluída com prazo, não há percentual a mostrar: `None`.
        """
        com_prazo = concluidas[concluidas["prazo"].notna()]
        if com_prazo.empty:
            return None
        no_prazo = com_prazo["dia_conclusao"] <= com_prazo["prazo"]
        return arredondar(no_prazo.mean() * 100)  # média de True/False = proporção de True
