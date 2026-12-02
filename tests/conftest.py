"""Configuração comum dos testes.

A suíte roda contra um SQLite em memória, criado e destruído a cada teste.
Consequência prática: não é preciso ter um servidor PostgreSQL no ar para
testar, o que permite rodar os testes em qualquer máquina do laboratório.

As variáveis de ambiente são definidas **antes** de importar a aplicação,
porque a configuração é carregada na primeira importação e fica em cache.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"
# Segredo fixo, só para os testes (64 caracteres). Nunca use este valor de verdade.
os.environ["JWT_SECRET"] = "segredo-de-teste-" + "0" * 47
# O link do e-mail aponta para cá, qualquer que seja o .env de quem roda os testes.
os.environ["FRONTEND_URL"] = "http://localhost:5173"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.dependencies import obter_enviador_de_email, obter_hasher  # noqa: E402
from app.core.email import EnviadorDeEmail  # noqa: E402
from app.core.security import HashDeSenha  # noqa: E402
from app.db.database import Base, criar_tabelas, engine  # noqa: E402
from app.main import app  # noqa: E402


class HashFake(HashDeSenha):
    """Hash previsível e instantâneo, para uso exclusivo nos testes.

    O bcrypt custa centenas de milissegundos por senha, de propósito. Em uma
    suíte que cadastra dezenas de usuários isso somaria segundos de espera sem
    testar nada de novo. Esta classe existe porque `HashDeSenha` é uma
    interface — é o polimorfismo pagando uma conta concreta. (O bcrypt de
    verdade tem o seu próprio teste, em `test_seguranca.py`.)
    """

    def gerar(self, senha: str) -> str:
        return f"fake${senha}"

    def verificar(self, senha: str, hash_armazenado: str) -> bool:
        return hash_armazenado == self.gerar(senha)


class EnviadorFalso(EnviadorDeEmail):
    """Não envia nada: só guarda os e-mails, para o teste conferir."""

    def __init__(self) -> None:
        self.enviados: list[dict] = []

    def enviar(self, para: str, assunto: str, html: str) -> None:
        self.enviados.append({"para": para, "assunto": assunto, "html": html})


@pytest.fixture
def caixa_de_saida() -> EnviadorFalso:
    """Os e-mails que a API "enviou" durante o teste."""
    return EnviadorFalso()


@pytest.fixture(autouse=True)
def banco_limpo():
    """Garante um banco vazio no início e no fim de cada teste."""
    Base.metadata.drop_all(bind=engine)
    criar_tabelas()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def cliente(banco_limpo, caixa_de_saida) -> TestClient:
    """Cliente HTTP da API, com o hash substituído pela versão rápida.

    `TestClient(app)` é usado sem `with` de propósito: assim o ciclo de vida
    não roda e não tenta criar tabelas de novo — quem cuida disso é a fixture
    `banco_limpo`.
    """
    app.dependency_overrides[obter_hasher] = HashFake
    app.dependency_overrides[obter_enviador_de_email] = lambda: caixa_de_saida
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def cadastrar_e_entrar(cliente: TestClient, nome: str, email: str) -> dict:
    """Cadastra um usuário, faz login e devolve dados + cabeçalho de autorização."""
    senha = "senha123"
    resposta = cliente.post("/usuarios", json={"nome": nome, "email": email, "senha": senha})
    assert resposta.status_code == 201, resposta.text
    sessao = cliente.post("/usuarios/login", json={"email": email, "senha": senha}).json()
    return {
        **sessao["usuario"],
        "token": sessao["accessToken"],
        "headers": {"Authorization": f"Bearer {sessao['accessToken']}"},
    }


@pytest.fixture
def usuario(cliente: TestClient) -> dict:
    """Um usuário já cadastrado e logado: `usuario["headers"]` autentica as chamadas."""
    return cadastrar_e_entrar(cliente, "Ana Souza", "ana@exemplo.com")


@pytest.fixture
def outro_usuario(cliente: TestClient) -> dict:
    """Um segundo usuário, para provar que um não mexe nas tarefas do outro."""
    return cadastrar_e_entrar(cliente, "Bruno Lima", "bruno@exemplo.com")


@pytest.fixture
def criar_tarefa(cliente: TestClient, usuario: dict):
    """Fábrica: `criar_tarefa(titulo="X", prioridade="alta")` cria para o `usuario`."""

    def _criar(dono: dict | None = None, **campos) -> dict:
        dados = {"titulo": "Tarefa", **campos}
        resposta = cliente.post("/tasks", json=dados, headers=(dono or usuario)["headers"])
        assert resposta.status_code == 201, resposta.text
        return resposta.json()

    return _criar
