"""Testes da segurança: o bcrypt REAL, os tokens e a configuração.

Os testes de API usam um hash falso (rápido). Este arquivo garante que a
implementação de produção também é testada — antes, ela nunca era.
"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import Configuracao, ConfiguracaoInvalida
from app.core.exceptions import TokenInvalido
from app.core.security import HashBcrypt, TokenJWT

SEGREDO = "s" * 40


# ------------------------------------------------------------------- bcrypt

def test_bcrypt_real_gera_hash_que_confere():
    hasher = HashBcrypt()
    gerado = hasher.gerar("demo123")
    assert gerado.startswith("$2b$")
    assert gerado != "demo123"
    assert hasher.verificar("demo123", gerado) is True
    assert hasher.verificar("errada", gerado) is False


def test_bcrypt_gera_hash_diferente_para_a_mesma_senha():
    """O salt aleatório: dois usuários com a mesma senha têm hashes diferentes."""
    hasher = HashBcrypt()
    assert hasher.gerar("demo123") != hasher.gerar("demo123")


def test_bcrypt_aceita_acentos():
    hasher = HashBcrypt()
    assert hasher.verificar("ação123", hasher.gerar("ação123")) is True


def test_bcrypt_senha_acima_de_72_bytes_nao_confere_em_vez_de_quebrar():
    hasher = HashBcrypt()
    assert hasher.verificar("x" * 100, hasher.gerar("demo123")) is False


# ------------------------------------------------------------------- tokens

def test_token_emitido_e_lido_de_volta():
    tokens = TokenJWT(SEGREDO, expira_minutos=30)
    emitido = tokens.emitir(42)
    assert tokens.ler(emitido.valor) == 42
    assert emitido.expira_em > datetime.now(timezone.utc)


def test_token_expirado_e_recusado():
    tokens = TokenJWT(SEGREDO, expira_minutos=1)
    antigo = tokens.emitir(42, agora=datetime.now(timezone.utc) - timedelta(minutes=5))
    with pytest.raises(TokenInvalido, match="expirada"):
        tokens.ler(antigo.valor)


def test_token_de_outro_segredo_e_recusado():
    falso = TokenJWT("outro" * 10, 30).emitir(42).valor
    with pytest.raises(TokenInvalido):
        TokenJWT(SEGREDO, 30).ler(falso)


def test_token_sem_validade_e_recusado():
    """Um token sem `exp` valeria para sempre — não pode ser aceito."""
    eterno = jwt.encode({"sub": "42"}, SEGREDO, algorithm="HS256")
    with pytest.raises(TokenInvalido):
        TokenJWT(SEGREDO, 30).ler(eterno)


def test_token_com_algoritmo_none_e_recusado():
    """Ataque clássico: token "sem assinatura". Só HS256 é aceito."""
    sem_assinatura = jwt.encode(
        {"sub": "42", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        key=None,
        algorithm="none",
    )
    with pytest.raises(TokenInvalido):
        TokenJWT(SEGREDO, 30).ler(sem_assinatura)


def test_texto_qualquer_e_recusado():
    with pytest.raises(TokenInvalido):
        TokenJWT(SEGREDO, 30).ler("isto-nao-e-um-token")


# ------------------------------------------------------------- configuração

def test_sem_segredo_jwt_a_configuracao_explica_o_que_fazer():
    with pytest.raises(ConfiguracaoInvalida, match="JWT_SECRET"):
        Configuracao(jwt_secret="").segredo_jwt()


def test_segredo_curto_demais_e_recusado():
    with pytest.raises(ConfiguracaoInvalida):
        Configuracao(jwt_secret="curto").segredo_jwt()


def test_sem_database_url_a_configuracao_explica_o_que_fazer():
    """Não há banco padrão no código: sem DATABASE_URL, a mensagem diz o que fazer."""
    with pytest.raises(ConfiguracaoInvalida, match="DATABASE_URL"):
        Configuracao(database_url="").url_banco


def test_cors_origins_lidas_do_ambiente(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " https://app.exemplo.com , http://localhost:5173 ,")
    assert Configuracao.do_ambiente().origens_permitidas == (
        "https://app.exemplo.com",
        "http://localhost:5173",
    )
