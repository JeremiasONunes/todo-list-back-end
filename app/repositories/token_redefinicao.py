"""Acesso aos dados dos tokens de redefinição de senha."""

from __future__ import annotations

from app.models import TokenRedefinicao
from app.repositories.base import RepositorioBase


class TokenRedefinicaoRepositorio(RepositorioBase[TokenRedefinicao]):
    """Acesso aos tokens de redefinição."""

    @property
    def modelo(self) -> type[TokenRedefinicao]:
        return TokenRedefinicao

    def buscar_por_token(self, token: str) -> TokenRedefinicao | None:
        """Procura pelo hash: o token puro nunca é gravado."""
        return (
            self._sessao.query(TokenRedefinicao)
            .filter(TokenRedefinicao.token_hash == TokenRedefinicao.calcular_hash(token))
            .first()
        )
