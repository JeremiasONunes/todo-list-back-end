"""Segurança: proteção de senha e tokens de acesso.

O módulo expõe **contratos** (`HashDeSenha`) e implementações concretas
(`HashBcrypt`, `TokenJWT`). O resto da aplicação depende dos contratos.

Isso não é cerimônia: o bcrypt é lento de propósito — cada hash custa
centenas de milissegundos, justamente para encarecer um ataque de força bruta.
Uma suíte de testes que cadastra dezenas de usuários pagaria esse custo em
cada um deles. Com o contrato no meio, os testes injetam uma implementação
instantânea e a aplicação continua usando o bcrypt de verdade.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.exceptions import TokenInvalido

# O bcrypt só considera os primeiros 72 BYTES da senha (e a versão 5 recusa
# senhas maiores). Em UTF-8 um caractere acentuado ocupa 2 bytes, então o limite
# é conferido em bytes, não em caracteres — ver `schemas.UsuarioCreate`.
LIMITE_BYTES_SENHA = 72


class HashDeSenha(ABC):
    """Contrato de quem sabe transformar e conferir senhas.

    Classe abstrata: qualquer implementação é obrigada a oferecer os dois
    métodos. Esquecer um deles gera erro na criação do objeto, e não em
    produção, na primeira tentativa de login.
    """

    @abstractmethod
    def gerar(self, senha: str) -> str:
        """Devolve o hash da senha informada."""

    @abstractmethod
    def verificar(self, senha: str, hash_armazenado: str) -> bool:
        """Confere se a senha corresponde ao hash gravado."""


class HashBcrypt(HashDeSenha):
    """Implementação de produção, baseada no algoritmo bcrypt.

    O bcrypt gera um salt aleatório por senha: a mesma senha cadastrada por
    dois usuários produz hashes diferentes, e o hash não permite recuperar a
    senha original. Usa a biblioteca `bcrypt` diretamente (a `passlib`, usada
    antes, não recebe manutenção desde 2020).
    """

    def gerar(self, senha: str) -> str:
        return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("ascii")

    def verificar(self, senha: str, hash_armazenado: str) -> bool:
        senha_bytes = senha.encode("utf-8")
        if len(senha_bytes) > LIMITE_BYTES_SENHA:
            # Nenhuma senha cadastrada passa desse tamanho; responder "não confere"
            # é mais seguro do que deixar o bcrypt lançar um erro inesperado.
            return False
        return bcrypt.checkpw(senha_bytes, hash_armazenado.encode("ascii"))


@dataclass(frozen=True)
class TokenEmitido:
    """Um token de acesso recém-criado e o momento em que deixa de valer."""

    valor: str
    expira_em: datetime


class TokenJWT:
    """Emite e confere tokens JWT assinados com HS256.

    O token carrega só o id do usuário (`sub`) e a validade (`exp`). Ele é
    ASSINADO, não criptografado: qualquer um consegue ler o conteúdo, mas
    ninguém consegue alterá-lo sem conhecer o segredo — por isso nada sensível
    vai dentro dele.
    """

    ALGORITMO = "HS256"

    def __init__(self, segredo: str, expira_minutos: int) -> None:
        self._segredo = segredo
        self._validade = timedelta(minutes=expira_minutos)

    def emitir(self, usuario_id: int, agora: datetime | None = None) -> TokenEmitido:
        """Cria um token válido pelo tempo configurado."""
        expira_em = (agora or datetime.now(timezone.utc)) + self._validade
        conteudo = {"sub": str(usuario_id), "exp": expira_em}
        valor = jwt.encode(conteudo, self._segredo, algorithm=self.ALGORITMO)
        return TokenEmitido(valor=valor, expira_em=expira_em)

    def ler(self, token: str) -> int:
        """Confere assinatura e validade e devolve o id do usuário.

        Raises:
            TokenInvalido: token expirado, adulterado ou malformado.
        """
        try:
            conteudo = jwt.decode(
                token,
                self._segredo,
                algorithms=[self.ALGORITMO],
                options={"require": ["sub", "exp"]},
            )
            return int(conteudo["sub"])
        except jwt.ExpiredSignatureError as erro:
            raise TokenInvalido("Sessão expirada. Entre novamente.") from erro
        except (jwt.InvalidTokenError, ValueError) as erro:
            raise TokenInvalido() from erro
