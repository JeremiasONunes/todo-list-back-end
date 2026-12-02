"""Entidade TokenRedefinicao: o "link de uso único" do esqueci minha senha.

O banco guarda só o HASH do token. O token de verdade existe apenas no link
do e-mail: quem ler o banco (um backup vazado, por exemplo) não consegue
montar um link válido.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.core.datas import agora_utc, como_utc
from app.db.database import Base


class TokenRedefinicao(Base):
    """Pedido de redefinição de senha: vale por pouco tempo e uma vez só."""

    __tablename__ = "tokens_redefinicao"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expira_em = Column(DateTime(timezone=True), nullable=False)
    usado_em = Column(DateTime(timezone=True), nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, default=agora_utc)

    usuario = relationship("Usuario")

    @staticmethod
    def calcular_hash(token: str) -> str:
        """SHA-256 do token, em hexadecimal (64 caracteres)."""
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @classmethod
    def emitir(cls, usuario_id: int, validade_minutos: int) -> tuple[TokenRedefinicao, str]:
        """Cria o registro e devolve também o token puro, que vai só no e-mail."""
        token = secrets.token_urlsafe(32)
        registro = cls(
            usuario_id=usuario_id,
            token_hash=cls.calcular_hash(token),
            expira_em=agora_utc() + timedelta(minutes=validade_minutos),
        )
        return registro, token

    def esta_valido(self, agora: datetime | None = None) -> bool:
        """Ainda não foi usado e está dentro do prazo."""
        return self.usado_em is None and (agora or agora_utc()) < como_utc(self.expira_em)

    def marcar_usado(self) -> None:
        """"Queima" o token: o mesmo link não serve duas vezes."""
        self.usado_em = agora_utc()
