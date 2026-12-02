"""Infraestrutura de banco: engine, fábrica de sessões e a classe Base do ORM."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import obter_configuracao


def _opcoes_do_engine(url: str) -> dict[str, Any]:
    """Opções de conexão adequadas ao banco em uso.

    No PostgreSQL, `pool_pre_ping` testa a conexão antes de usá-la, evitando
    erro com conexões que o servidor encerrou depois de um tempo parado.

    Em SQLite na memória, o banco existe apenas enquanto a conexão existir:
    sem `StaticPool`, cada operação abriria uma conexão nova e encontraria um
    banco vazio. É esse ajuste que permite a suíte de testes rodar sem PostgreSQL.
    """
    if url.startswith("sqlite"):
        return {
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        }
    return {"pool_pre_ping": True}


_url = obter_configuracao().url_banco

engine = create_engine(_url, echo=False, **_opcoes_do_engine(_url))
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


def criar_tabelas() -> None:
    """Cria as tabelas que ainda não existem.

    O schema (o banco em si) precisa existir previamente — ver o README.

    A chamada acontece na inicialização da aplicação, e não na importação
    deste módulo: importar um módulo não deve ter efeito colateral sobre o
    banco de dados. Antes, `create_all` rodava na importação de `main.py`, o
    que fazia qualquer `import` da aplicação tentar conectar ao banco.
    """
    from app import models  # noqa: F401  (registra os modelos no metadata)

    Base.metadata.create_all(bind=engine)


def obter_sessao() -> Generator[Session, None, None]:
    """Fornece uma sessão de banco por requisição e a encerra ao final.

    Usada com `Depends(obter_sessao)`. O `finally` garante o fechamento mesmo
    se a rota levantar uma exceção — o mesmo princípio do `finally` estudado
    na Aula 16.
    """
    sessao = SessionLocal()
    try:
        yield sessao
    finally:
        sessao.close()
