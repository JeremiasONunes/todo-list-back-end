"""Testes das análises da página Analytics (o serviço com pandas e a rota).

O cenário usa DATAS FIXAS e um `hoje` fixo: assim cada número esperado pode
ser calculado à mão — e está calculado nos comentários abaixo.
"""

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.db.database import SessionLocal
from app.models import Tarefa, Usuario
from app.repositories import TarefaRepositorio, UsuarioRepositorio
from app.services.analytics import AnalyticsServico, arredondar
from tests.conftest import HashFake

HOJE = date(2026, 10, 10)  # sábado


def meio_dia(ano: int, mes: int, dia: int) -> datetime:
    """Meio-dia em UTC: cai no mesmo dia em qualquer fuso de -11h a +11h."""
    return datetime(ano, mes, dia, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def sessao():
    sessao = SessionLocal()
    try:
        yield sessao
    finally:
        sessao.close()


@pytest.fixture
def ana(sessao) -> Usuario:
    usuario = Usuario(nome="Ana", email="ana@exemplo.com")
    usuario.definir_senha("senha123", HashFake())
    return UsuarioRepositorio(sessao).salvar(usuario)


def criar(sessao, dono: Usuario, titulo: str, criada, concluida=None, prioridade="media", prazo=None):
    """Grava uma tarefa com datas controladas (criação e, se houver, conclusão)."""
    tarefa = Tarefa(usuario_id=dono.id, titulo=titulo, prioridade=prioridade, prazo=prazo)
    tarefa.criado_em = criada
    if concluida:
        tarefa.concluir(agora=concluida)
    return TarefaRepositorio(sessao).salvar(tarefa)


@pytest.fixture
def cenario(sessao, ana) -> Usuario:
    """6 tarefas. As contas de cada métrica estão nos testes abaixo."""
    # Concluída seg 05/10, 4 dias após criar, ANTES do prazo (06/10).
    criar(sessao, ana, "A", meio_dia(2026, 10, 1), meio_dia(2026, 10, 5), prazo=date(2026, 10, 6))
    # Concluída sex 09/10, 7 dias após criar, DEPOIS do prazo (08/10).
    criar(sessao, ana, "B", meio_dia(2026, 10, 2), meio_dia(2026, 10, 9), prazo=date(2026, 10, 8))
    # Concluída sex 09/10, 6 dias após criar, sem prazo.
    criar(sessao, ana, "C", meio_dia(2026, 10, 3), meio_dia(2026, 10, 9))
    # Concluída ter 01/09 — fora da janela de 7 dias —, 1 dia após criar.
    criar(sessao, ana, "F", meio_dia(2026, 8, 31), meio_dia(2026, 9, 1))
    # Duas pendentes.
    criar(sessao, ana, "D", meio_dia(2026, 10, 4), prioridade="urgente")
    criar(sessao, ana, "E", meio_dia(2026, 10, 4), prioridade="baixa")
    return ana


@pytest.fixture
def analytics(sessao, cenario):
    return AnalyticsServico(TarefaRepositorio(sessao)).calcular(cenario.id, dias=7, hoje=HOJE)


# ----------------------------------------- as métricas que o front já calcula

def test_totais_e_taxa_de_conclusao(analytics):
    # 4 concluídas de 6 = 66,67% -> 67
    assert (analytics.total, analytics.concluidas, analytics.taxa_conclusao) == (6, 4, 67)


def test_concluidas_por_dia_na_janela_de_7_dias(analytics):
    # Janela: 04/10 a 10/10. A (05/10), B e C (09/10). F (01/09) fica de fora.
    assert analytics.concluidas_por_dia == [
        {"dia": date(2026, 10, 4), "quantidade": 0},
        {"dia": date(2026, 10, 5), "quantidade": 1},
        {"dia": date(2026, 10, 6), "quantidade": 0},
        {"dia": date(2026, 10, 7), "quantidade": 0},
        {"dia": date(2026, 10, 8), "quantidade": 0},
        {"dia": date(2026, 10, 9), "quantidade": 2},
        {"dia": date(2026, 10, 10), "quantidade": 0},
    ]
    assert analytics.concluidas_na_janela == 3


def test_pendentes_por_prioridade_da_mais_urgente_para_a_menor(analytics):
    assert {p.value: qtd for p, qtd in analytics.pendentes_por_prioridade.items()} == {
        "urgente": 1,
        "alta": 0,
        "media": 0,
        "baixa": 1,
    }
    assert [p.value for p in analytics.pendentes_por_prioridade] == [
        "urgente",
        "alta",
        "media",
        "baixa",
    ]


# --------------------------------------------------------- as análises novas

def test_tempo_medio_de_conclusao(analytics):
    # (4 + 7 + 6 + 1) / 4 = 4,5 dias
    assert analytics.tempo_medio_conclusao_dias == 4.5


def test_conclusoes_por_dia_da_semana(analytics):
    # seg: A | ter: F | sex: B e C
    assert analytics.concluidas_por_dia_da_semana == {
        "seg": 1, "ter": 1, "qua": 0, "qui": 0, "sex": 2, "sab": 0, "dom": 0,
    }


def test_percentual_no_prazo(analytics):
    # Com prazo: A (no prazo) e B (atrasada). C e F não têm prazo e ficam fora. 1 de 2 = 50%.
    assert analytics.percentual_no_prazo == 50


def test_concluida_no_proprio_dia_do_prazo_conta_como_no_prazo(sessao, ana):
    criar(sessao, ana, "No limite", meio_dia(2026, 10, 1), meio_dia(2026, 10, 5), prazo=date(2026, 10, 5))
    resultado = AnalyticsServico(TarefaRepositorio(sessao)).calcular(ana.id, hoje=HOJE)
    assert resultado.percentual_no_prazo == 100


# ------------------------------------------------------------ casos de borda

def test_usuario_sem_tarefas_nao_divide_por_zero(sessao, ana):
    resultado = AnalyticsServico(TarefaRepositorio(sessao)).calcular(ana.id, dias=3, hoje=HOJE)
    assert resultado.total == 0
    assert resultado.taxa_conclusao == 0
    assert [d["quantidade"] for d in resultado.concluidas_por_dia] == [0, 0, 0]
    assert resultado.tempo_medio_conclusao_dias is None
    assert resultado.percentual_no_prazo is None
    assert set(resultado.concluidas_por_dia_da_semana.values()) == {0}


def test_so_pendentes_nao_tem_tempo_medio_nem_percentual(sessao, ana):
    criar(sessao, ana, "Só pendente", meio_dia(2026, 10, 1), prioridade="alta")
    resultado = AnalyticsServico(TarefaRepositorio(sessao)).calcular(ana.id, hoje=HOJE)
    assert (resultado.concluidas, resultado.tempo_medio_conclusao_dias) == (0, None)
    assert resultado.percentual_no_prazo is None


def test_arredonda_como_o_front_end():
    """`round()` do Python: 12,5 -> 12. `Math.round` do JavaScript: 12,5 -> 13."""
    assert round(12.5) == 12
    assert arredondar(12.5) == 13
    assert arredondar(66.666) == 67


def test_taxa_de_1_em_8_bate_com_o_front(sessao, ana):
    """1 de 8 = 12,5%. O front mostra 13%; o backend também tem de mostrar 13%."""
    criar(sessao, ana, "Feita", meio_dia(2026, 10, 1), meio_dia(2026, 10, 2))
    for i in range(7):
        criar(sessao, ana, f"Pendente {i}", meio_dia(2026, 10, 1))
    assert AnalyticsServico(TarefaRepositorio(sessao)).calcular(ana.id, hoje=HOJE).taxa_conclusao == 13


# ------------------------------------------------------------------ pela API

def test_rota_exige_login(cliente: TestClient):
    assert cliente.get("/tasks/analytics").status_code == 401


def test_rota_devolve_o_contrato_em_camel_case(cliente: TestClient, usuario: dict, criar_tarefa):
    feita = criar_tarefa(titulo="Feita", prioridade="alta")
    criar_tarefa(titulo="Pendente", prioridade="urgente")
    cliente.patch(f"/tasks/{feita['id']}", json={"status": "concluida"}, headers=usuario["headers"])

    corpo = cliente.get("/tasks/analytics", headers=usuario["headers"]).json()
    assert list(corpo) == [
        "total",
        "concluidas",
        "taxaConclusao",
        "concluidasNaJanela",
        "concluidasPorDia",
        "pendentesPorPrioridade",
        "tempoMedioConclusaoDias",
        "concluidasPorDiaDaSemana",
        "percentualNoPrazo",
    ]
    assert (corpo["total"], corpo["concluidas"], corpo["taxaConclusao"]) == (2, 1, 50)
    assert corpo["concluidasNaJanela"] == 1
    assert corpo["pendentesPorPrioridade"] == {"urgente": 1, "alta": 0, "media": 0, "baixa": 0}
    assert corpo["percentualNoPrazo"] is None  # a concluída não tinha prazo
    assert len(corpo["concluidasPorDia"]) == 7


def test_rota_respeita_o_tamanho_da_janela(cliente: TestClient, usuario: dict):
    corpo = cliente.get("/tasks/analytics?dias=30", headers=usuario["headers"]).json()
    assert len(corpo["concluidasPorDia"]) == 30
    for invalido in (0, 91):
        resposta = cliente.get(f"/tasks/analytics?dias={invalido}", headers=usuario["headers"])
        assert resposta.status_code == 422


def test_rota_so_analisa_as_tarefas_do_proprio_usuario(
    cliente: TestClient, usuario: dict, outro_usuario: dict, criar_tarefa
):
    criar_tarefa(titulo="Da Ana")
    criar_tarefa(dono=outro_usuario, titulo="Do Bruno")
    criar_tarefa(dono=outro_usuario, titulo="Outra do Bruno")
    assert cliente.get("/tasks/analytics", headers=usuario["headers"]).json()["total"] == 1
    assert cliente.get("/tasks/analytics", headers=outro_usuario["headers"]).json()["total"] == 2
