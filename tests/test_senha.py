"""Testes do "esqueci minha senha": link por e-mail, uso único e validade.

Nenhum teste envia e-mail de verdade: a API usa o `EnviadorFalso` (conftest)
e o `EnviadorResend` conversa com um transporte falso do httpx.
"""

import json
import re
from datetime import timedelta

import httpx
import pytest

from app.core.datas import agora_utc
from app.core.email import EnviadorResend
from app.core.exceptions import FalhaNoEnvioDeEmail
from app.db.database import SessionLocal
from app.models import TokenRedefinicao

PEDIDO_OK = "Se o e-mail estiver cadastrado, você vai receber um link para criar uma nova senha."
LINK_INVALIDO = "Link inválido ou expirado. Peça um novo e-mail de redefinição."


def pedir_link(cliente, caixa, email="ana@exemplo.com") -> str:
    """Pede o link e devolve o token que veio no e-mail."""
    resposta = cliente.post("/usuarios/esqueci-senha", json={"email": email})
    assert resposta.status_code == 200
    assert resposta.json() == {"mensagem": PEDIDO_OK}
    return re.search(r"token=([\w-]+)", caixa.enviados[-1]["html"]).group(1)


def redefinir(cliente, token, nova_senha="novaSenha456"):
    return cliente.post("/usuarios/redefinir-senha", json={"token": token, "novaSenha": nova_senha})


# ------------------------------------------------------------ pedir o link

def test_pedido_envia_o_link_para_o_email_cadastrado(cliente, usuario, caixa_de_saida):
    pedir_link(cliente, caixa_de_saida)
    email = caixa_de_saida.enviados[0]
    assert email["para"] == "ana@exemplo.com"
    assert "http://localhost:5173/redefinir-senha?token=" in email["html"]


def test_email_nao_cadastrado_tem_a_mesma_resposta_e_nada_e_enviado(cliente, caixa_de_saida):
    resposta = cliente.post("/usuarios/esqueci-senha", json={"email": "ninguem@exemplo.com"})
    assert resposta.json() == {"mensagem": PEDIDO_OK}
    assert caixa_de_saida.enviados == []


def test_banco_guarda_o_hash_e_nao_o_token(cliente, usuario, caixa_de_saida):
    token = pedir_link(cliente, caixa_de_saida)
    with SessionLocal() as sessao:
        registro = sessao.query(TokenRedefinicao).one()
    assert registro.token_hash != token
    assert registro.token_hash == TokenRedefinicao.calcular_hash(token)


def test_falha_no_servico_de_email_vira_503(cliente, usuario, caixa_de_saida, monkeypatch):
    def falhar(*_args):
        raise FalhaNoEnvioDeEmail()

    monkeypatch.setattr(caixa_de_saida, "enviar", falhar)
    resposta = cliente.post("/usuarios/esqueci-senha", json={"email": "ana@exemplo.com"})
    assert resposta.status_code == 503
    assert resposta.json()["detail"].startswith("Não foi possível enviar o e-mail")


# ---------------------------------------------------------- trocar a senha

def test_redefinir_troca_a_senha(cliente, usuario, caixa_de_saida):
    resposta = redefinir(cliente, pedir_link(cliente, caixa_de_saida))
    assert resposta.json() == {"mensagem": "Senha alterada. Entre com a nova senha."}
    nova = cliente.post("/usuarios/login", json={"email": "ana@exemplo.com", "senha": "novaSenha456"})
    antiga = cliente.post("/usuarios/login", json={"email": "ana@exemplo.com", "senha": "senha123"})
    assert (nova.status_code, antiga.status_code) == (200, 401)


def test_o_mesmo_link_nao_funciona_duas_vezes(cliente, usuario, caixa_de_saida):
    token = pedir_link(cliente, caixa_de_saida)
    redefinir(cliente, token)
    segunda = redefinir(cliente, token, "outraSenha789")
    assert segunda.status_code == 422
    assert segunda.json()["detail"] == LINK_INVALIDO


def test_link_vencido_e_recusado(cliente, usuario, caixa_de_saida):
    token = pedir_link(cliente, caixa_de_saida)
    with SessionLocal() as sessao:
        sessao.query(TokenRedefinicao).one().expira_em = agora_utc() - timedelta(minutes=1)
        sessao.commit()
    assert redefinir(cliente, token).json()["detail"] == LINK_INVALIDO


def test_token_inventado_e_recusado(cliente):
    assert redefinir(cliente, "inventado").status_code == 422


def test_senha_nova_curta_e_recusada(cliente, usuario, caixa_de_saida):
    resposta = redefinir(cliente, pedir_link(cliente, caixa_de_saida), "123")
    assert resposta.status_code == 422
    assert "pelo menos 6" in resposta.json()["detail"]


# ------------------------------------- EnviadorResend (sem rede de verdade)

def test_resend_recebe_a_requisicao_no_formato_da_api():
    recebidas = []

    def responder(requisicao):
        recebidas.append(requisicao)
        return httpx.Response(200, json={"id": "49a3999c-0ce1-4ea6-ab68-afcd6dc2e794"})

    enviador = EnviadorResend("re_teste", "ToDo List <onboarding@resend.dev>", httpx.MockTransport(responder))
    enviador.enviar("ana@exemplo.com", "Assunto", "<p>Oi</p>")

    requisicao = recebidas[0]
    assert (requisicao.method, str(requisicao.url)) == ("POST", "https://api.resend.com/emails")
    assert requisicao.headers["Authorization"] == "Bearer re_teste"
    assert json.loads(requisicao.content) == {
        "from": "ToDo List <onboarding@resend.dev>",
        "to": ["ana@exemplo.com"],
        "subject": "Assunto",
        "html": "<p>Oi</p>",
    }


@pytest.mark.parametrize("status", [401, 403, 422, 500])
def test_resend_recusando_vira_falha_no_envio(status):
    transporte = httpx.MockTransport(lambda _requisicao: httpx.Response(status, json={"message": "erro"}))
    with pytest.raises(FalhaNoEnvioDeEmail):
        EnviadorResend("re_teste", "ToDo List <onboarding@resend.dev>", transporte).enviar("a@b.com", "A", "B")


def test_resend_fora_do_ar_vira_falha_no_envio():
    def cair(requisicao):
        raise httpx.ConnectError("sem rede", request=requisicao)

    with pytest.raises(FalhaNoEnvioDeEmail):
        EnviadorResend("re_teste", "ToDo List <onboarding@resend.dev>", httpx.MockTransport(cair)).enviar(
            "a@b.com", "A", "B"
        )
