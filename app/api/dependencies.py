"""Provedores de dependência: montam os objetos que as rotas usam.

Concentrar a montagem aqui tem um efeito prático: a rota declara que precisa
de um `TarefaServico` e não sabe quantas peças existem por trás dele. Se
amanhã o serviço passar a receber um colaborador novo, muda este módulo — e
nenhuma rota.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import obter_configuracao
from app.core.email import EnviadorDeEmail, EnviadorNoConsole, EnviadorResend
from app.core.exceptions import NaoAutenticado
from app.core.security import HashBcrypt, HashDeSenha, TokenJWT
from app.db.database import obter_sessao
from app.models import Usuario
from app.repositories import TarefaRepositorio, TokenRedefinicaoRepositorio, UsuarioRepositorio
from app.services import AnalyticsServico, SenhaServico, TarefaServico, UsuarioServico

# Lê o cabeçalho `Authorization: Bearer <token>`. É também o que faz o botão
# "Authorize" aparecer no /docs. `auto_error=False`: a ausência do token é
# tratada abaixo, para responder 401 no mesmo formato de todos os outros erros.
_esquema_bearer = HTTPBearer(auto_error=False, description="Token recebido no login")


def obter_hasher() -> HashDeSenha:
    """Implementação de hash usada pela aplicação.

    Declarada como dependência — e não instanciada direto no serviço — para
    poder ser substituída nos testes por uma implementação instantânea.
    """
    return HashBcrypt()


def obter_tokens() -> TokenJWT:
    """Emissor/leitor de tokens, com o segredo e a validade da configuração."""
    config = obter_configuracao()
    return TokenJWT(config.segredo_jwt(), config.jwt_expira_minutos)


def obter_usuario_servico(
    sessao: Session = Depends(obter_sessao),
    hasher: HashDeSenha = Depends(obter_hasher),
    tokens: TokenJWT = Depends(obter_tokens),
) -> UsuarioServico:
    """Serviço de usuários, com repositório, hasher e tokens já injetados."""
    return UsuarioServico(UsuarioRepositorio(sessao), hasher, tokens)


def obter_tarefa_servico(
    sessao: Session = Depends(obter_sessao),
) -> TarefaServico:
    """Serviço de tarefas, com o repositório de que depende."""
    return TarefaServico(TarefaRepositorio(sessao))


def obter_analytics_servico(
    sessao: Session = Depends(obter_sessao),
) -> AnalyticsServico:
    """Serviço das análises da página Analytics (o que usa pandas)."""
    return AnalyticsServico(TarefaRepositorio(sessao))


def obter_enviador_de_email() -> EnviadorDeEmail:
    """Resend quando há chave no .env; sem chave, o e-mail aparece no terminal.

    Declarado como dependência para os testes trocarem por um enviador falso.
    """
    config = obter_configuracao()
    if config.resend_api_key:
        return EnviadorResend(config.resend_api_key, config.email_remetente)
    return EnviadorNoConsole()


def obter_senha_servico(
    sessao: Session = Depends(obter_sessao),
    hasher: HashDeSenha = Depends(obter_hasher),
    enviador: EnviadorDeEmail = Depends(obter_enviador_de_email),
) -> SenhaServico:
    """Serviço do esqueci minha senha, com os dois repositórios na mesma sessão."""
    config = obter_configuracao()
    return SenhaServico(
        UsuarioRepositorio(sessao),
        TokenRedefinicaoRepositorio(sessao),
        hasher,
        enviador,
        config.frontend_url,
        config.redefinicao_expira_minutos,
    )


def obter_usuario_atual(
    credenciais: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_esquema_bearer)
    ],
    servico: Annotated[UsuarioServico, Depends(obter_usuario_servico)],
) -> Usuario:
    """Identifica quem está fazendo a requisição, a partir do token.

    Toda rota que declara esta dependência passa a exigir login: sem token,
    ou com token inválido/expirado, a resposta é 401 antes de a rota rodar.

    Raises:
        NaoAutenticado: cabeçalho ausente.
        TokenInvalido: token inválido, expirado ou de usuário inexistente.
    """
    if credenciais is None:
        raise NaoAutenticado()
    return servico.usuario_do_token(credenciais.credentials)


# Atalho legível para as rotas: `usuario: UsuarioAtual`.
UsuarioAtual = Annotated[Usuario, Depends(obter_usuario_atual)]
