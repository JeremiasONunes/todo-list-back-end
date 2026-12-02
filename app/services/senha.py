"""Esqueci minha senha: pedir o link por e-mail e trocar a senha com ele."""

from __future__ import annotations

from html import escape

from app.core.email import EnviadorDeEmail
from app.core.exceptions import TokenDeRedefinicaoInvalido
from app.core.security import HashDeSenha
from app.models import TokenRedefinicao
from app.repositories import TokenRedefinicaoRepositorio, UsuarioRepositorio


class SenhaServico:
    """Recuperação de senha em duas etapas: solicitar o link e redefinir."""

    def __init__(
        self,
        usuarios: UsuarioRepositorio,
        tokens: TokenRedefinicaoRepositorio,
        hasher: HashDeSenha,
        enviador: EnviadorDeEmail,
        url_do_front: str,
        validade_minutos: int,
    ) -> None:
        self._usuarios = usuarios
        self._tokens = tokens
        self._hasher = hasher
        self._enviador = enviador
        self._url_do_front = url_do_front
        self._validade_minutos = validade_minutos

    def solicitar_redefinicao(self, email: str) -> None:
        """Gera um link de uso único e envia para o e-mail da conta.

        E-mail não cadastrado: não faz nada e não avisa. A rota responde a
        mesma frase nos dois casos, para não revelar quem tem conta.

        Raises:
            FalhaNoEnvioDeEmail: o serviço de e-mail recusou ou não respondeu.
        """
        usuario = self._usuarios.buscar_por_email(email)
        if usuario is None:
            return
        registro, token = TokenRedefinicao.emitir(usuario.id, self._validade_minutos)
        self._tokens.salvar(registro)
        link = f"{self._url_do_front}/redefinir-senha?token={token}"
        self._enviador.enviar(
            usuario.email, "Redefinição de senha — ToDo List", self._montar_html(usuario.nome, link)
        )

    def redefinir(self, token: str, nova_senha: str) -> None:
        """Troca a senha de quem é dono do token e "queima" o token.

        Raises:
            TokenDeRedefinicaoInvalido: token inexistente, vencido ou já usado.
        """
        registro = self._tokens.buscar_por_token(token)
        if registro is None or not registro.esta_valido():
            raise TokenDeRedefinicaoInvalido()
        registro.usuario.definir_senha(nova_senha, self._hasher)
        registro.marcar_usado()
        # Um único commit grava as duas coisas: a senha nova e o token usado.
        self._tokens.salvar(registro)

    def _montar_html(self, nome: str, link: str) -> str:
        """Corpo do e-mail. `escape` impede que um nome com HTML vire código."""
        return (
            f"<p>Olá, {escape(nome)}!</p>"
            "<p>Recebemos um pedido para redefinir a senha da sua conta no ToDo List.</p>"
            f'<p><a href="{link}">Criar uma nova senha</a></p>'
            f"<p>O link vale por {self._validade_minutos} minutos e funciona uma vez só. "
            "Se não foi você que pediu, ignore este e-mail: sua senha continua a mesma.</p>"
        )
