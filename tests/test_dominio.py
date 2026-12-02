"""Testes do domínio, sem banco e sem HTTP.

Estes testes exercitam as regras de negócio diretamente nos objetos. São os
mais rápidos e os mais valiosos da suíte: falham exatamente onde a regra está
escrita, sem passar por rota nem por conexão.

A existência deste arquivo é a prova de que a refatoração funcionou. Na versão
anterior, as regras viviam dentro de funções de rota e só podiam ser testadas
subindo a aplicação inteira.
"""

from datetime import date, datetime, timedelta

import pytest

from app.core.exceptions import TituloObrigatorio, ValorInvalido
from app.models import Tarefa, Usuario
from app.models.enums import PrioridadeTarefa, StatusTarefa
from tests.conftest import HashFake


def nova_tarefa(**ajustes) -> Tarefa:
    """Cria uma tarefa válida, permitindo sobrescrever campos pontualmente."""
    dados = {"usuario_id": 1, "titulo": "Estudar orientação a objetos"}
    dados.update(ajustes)
    return Tarefa(**dados)


# ------------------------------------------------------- RN-02: nasce pendente

def test_tarefa_nasce_pendente_e_sem_data_de_conclusao():
    tarefa = nova_tarefa()
    assert tarefa.status is StatusTarefa.PENDENTE
    assert tarefa.concluido_em is None


def test_construtor_nao_aceita_status_como_parametro():
    """Não existe forma de criar uma tarefa já concluída (RN-02)."""
    with pytest.raises(TypeError):
        Tarefa(usuario_id=1, titulo="X", status=StatusTarefa.CONCLUIDA)


# ------------------------------------------- RN-03: gestão da data de conclusão

def test_concluir_registra_a_data():
    tarefa = nova_tarefa()
    tarefa.concluir()
    assert tarefa.status is StatusTarefa.CONCLUIDA
    assert tarefa.concluido_em is not None


def test_reabrir_apaga_a_data():
    tarefa = nova_tarefa()
    tarefa.concluir()
    tarefa.reabrir()
    assert tarefa.status is StatusTarefa.PENDENTE
    assert tarefa.concluido_em is None


def test_concluir_tarefa_ja_concluida_preserva_a_data_original():
    """O caso que mais reprova implementações ingênuas da RN-03."""
    original = datetime(2026, 1, 10, 9, 0, 0)
    tarefa = nova_tarefa()
    tarefa.concluir(agora=original)
    tarefa.concluir(agora=datetime(2026, 3, 1, 15, 30, 0))
    assert tarefa.concluido_em == original


def test_editar_outro_campo_nao_mexe_na_data_de_conclusao():
    tarefa = nova_tarefa()
    tarefa.concluir(agora=datetime(2026, 1, 10, 9, 0, 0))
    antes = tarefa.concluido_em
    tarefa.titulo = "Título novo"
    assert tarefa.concluido_em == antes


def test_status_e_somente_leitura():
    """A única porta para mudar o status são `concluir` e `reabrir`."""
    tarefa = nova_tarefa()
    with pytest.raises(AttributeError):
        tarefa.status = StatusTarefa.CONCLUIDA


def test_definir_status_encaminha_para_a_operacao_correta():
    tarefa = nova_tarefa()
    tarefa.definir_status("concluida")
    assert tarefa.concluido_em is not None
    tarefa.definir_status(StatusTarefa.PENDENTE)
    assert tarefa.concluido_em is None


# ------------------------------------------------------------------ validações

@pytest.mark.parametrize("titulo_invalido", ["", "   "])
def test_titulo_vazio_e_recusado(titulo_invalido):
    with pytest.raises(TituloObrigatorio):
        nova_tarefa(titulo=titulo_invalido)


def test_titulo_e_gravado_sem_espacos_nas_pontas():
    assert nova_tarefa(titulo="  Revisar  ").titulo == "Revisar"


def test_prioridade_invalida_e_recusada():
    with pytest.raises(ValorInvalido):
        nova_tarefa(prioridade="altissima")


def test_prioridade_aceita_enum_e_texto():
    assert nova_tarefa(prioridade=PrioridadeTarefa.ALTA).prioridade == "alta"
    assert nova_tarefa(prioridade="urgente").prioridade == "urgente"


# --------------------------------------------------------------- comportamento

def test_tarefa_sem_prazo_nunca_esta_atrasada():
    assert nova_tarefa(prazo=None).esta_atrasada() is False


def test_tarefa_com_prazo_vencido_e_pendente_esta_atrasada():
    ontem = date.today() - timedelta(days=1)
    assert nova_tarefa(prazo=ontem).esta_atrasada() is True


def test_tarefa_concluida_nao_esta_atrasada_mesmo_com_prazo_vencido():
    tarefa = nova_tarefa(prazo=date.today() - timedelta(days=5))
    tarefa.concluir()
    assert tarefa.esta_atrasada() is False


def test_pertence_a():
    tarefa = nova_tarefa(usuario_id=7)
    assert tarefa.pertence_a(7) is True
    assert tarefa.pertence_a(8) is False


def test_ordem_das_prioridades_vai_da_mais_urgente_para_a_menos():
    pesos = [p.peso for p in (
        PrioridadeTarefa.URGENTE,
        PrioridadeTarefa.ALTA,
        PrioridadeTarefa.MEDIA,
        PrioridadeTarefa.BAIXA,
    )]
    assert pesos == sorted(pesos)


# ---------------------------------------------------------------- RN-05: senha

def test_senha_e_guardada_como_hash_e_nao_em_texto_puro():
    usuario = Usuario(nome="Ana", email="ana@exemplo.com")
    usuario.definir_senha("senha123", HashFake())
    assert usuario._senha_hash != "senha123"
    assert usuario.senha_confere("senha123", HashFake()) is True
    assert usuario.senha_confere("errada", HashFake()) is False


def test_email_e_normalizado_na_criacao():
    usuario = Usuario(nome="Ana", email="  ANA@Exemplo.COM ")
    assert usuario.email == "ana@exemplo.com"


def test_nome_vazio_e_recusado():
    with pytest.raises(ValorInvalido):
        Usuario(nome="   ", email="ana@exemplo.com")


def test_tarefas_pendentes_filtra_as_concluidas():
    usuario = Usuario(nome="Ana", email="ana@exemplo.com")
    pendente = nova_tarefa(titulo="Pendente")
    concluida = nova_tarefa(titulo="Concluída")
    concluida.concluir()
    usuario.tarefas = [pendente, concluida]
    assert usuario.tarefas_pendentes() == [pendente]
