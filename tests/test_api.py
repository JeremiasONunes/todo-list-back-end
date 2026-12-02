"""Testes dos endpoints, incluindo o contrato JSON.

Além de verificar o comportamento, esta suíte protege o **contrato** da API:
campos em camelCase, códigos de status, datas com fuso e erros com `detail` em
texto — é o que um front-end precisa para consumir a API sem surpresas.
"""

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.core.security import TokenJWT
from tests.conftest import cadastrar_e_entrar

USUARIO_VALIDO = {
    "nome": "Carla Dias",
    "email": "carla@exemplo.com",
    "senha": "senha123",
}


# ===================================================================== usuários

def test_cadastrar_usuario_devolve_201_sem_expor_senha(cliente: TestClient):
    resposta = cliente.post("/usuarios", json=USUARIO_VALIDO)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["nome"] == "Carla Dias"
    assert "criadoEm" in corpo, "o contrato usa camelCase"
    assert "senha" not in corpo and "senhaHash" not in corpo


def test_nome_de_uma_letra_e_aceito_como_no_front(cliente: TestClient):
    resposta = cliente.post("/usuarios", json={**USUARIO_VALIDO, "nome": "C"})
    assert resposta.status_code == 201


def test_cadastrar_com_email_repetido_devolve_409_com_a_mensagem_do_front(
    cliente: TestClient,
):
    cliente.post("/usuarios", json=USUARIO_VALIDO)
    resposta = cliente.post("/usuarios", json=USUARIO_VALIDO)
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == "Já existe uma conta com este e-mail."


def test_email_duplicado_ignora_maiusculas_e_espacos(cliente: TestClient):
    """RN-01 de verdade: o mesmo endereço escrito de outra forma é duplicata."""
    cliente.post("/usuarios", json=USUARIO_VALIDO)
    resposta = cliente.post(
        "/usuarios", json={**USUARIO_VALIDO, "email": "  CARLA@Exemplo.com "}
    )
    assert resposta.status_code == 409


def test_email_malformado_devolve_422_com_detail_em_texto(cliente: TestClient):
    """`detail` é sempre uma frase pronta para mostrar ao usuário."""
    resposta = cliente.post("/usuarios", json={**USUARIO_VALIDO, "email": "carla@"})
    assert resposta.status_code == 422
    corpo = resposta.json()
    assert corpo["detail"] == "E-mail inválido."
    assert corpo["erros"] == [{"campo": "email", "mensagem": "E-mail inválido."}]


def test_senha_curta_devolve_422_em_portugues(cliente: TestClient):
    resposta = cliente.post("/usuarios", json={**USUARIO_VALIDO, "senha": "123"})
    assert resposta.status_code == 422
    assert "pelo menos 6" in resposta.json()["detail"]


def test_senha_acima_de_72_bytes_e_recusada(cliente: TestClient):
    """60 letras acentuadas = 120 bytes: passa no limite de letras, não no de bytes."""
    resposta = cliente.post("/usuarios", json={**USUARIO_VALIDO, "senha": "ç" * 60})
    assert resposta.status_code == 422
    assert "72 bytes" in resposta.json()["detail"]


def test_campo_obrigatorio_ausente_devolve_422_em_portugues(cliente: TestClient):
    resposta = cliente.post("/usuarios", json={"email": "x@exemplo.com", "senha": "senha123"})
    assert resposta.status_code == 422
    assert resposta.json()["detail"] == "O campo 'nome' é obrigatório."


def test_login_devolve_token_e_usuario(cliente: TestClient, usuario: dict):
    resposta = cliente.post(
        "/usuarios/login", json={"email": "ana@exemplo.com", "senha": "senha123"}
    )
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["tokenType"] == "bearer"
    assert corpo["accessToken"]
    assert corpo["usuario"]["id"] == usuario["id"]
    assert corpo["expiraEm"].endswith("Z")


def test_login_com_senha_errada_devolve_401(cliente: TestClient, usuario: dict):
    resposta = cliente.post(
        "/usuarios/login", json={"email": "ana@exemplo.com", "senha": "errada"}
    )
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "E-mail ou senha incorretos."


def test_login_com_email_inexistente_devolve_401_com_a_mesma_mensagem(
    cliente: TestClient, usuario: dict
):
    """Mensagem idêntica nos dois casos: não revela quais e-mails existem."""
    inexistente = cliente.post(
        "/usuarios/login", json={"email": "ninguem@exemplo.com", "senha": "senha123"}
    )
    senha_errada = cliente.post(
        "/usuarios/login", json={"email": "ana@exemplo.com", "senha": "errada"}
    )
    assert inexistente.status_code == senha_errada.status_code == 401
    assert inexistente.json()["detail"] == senha_errada.json()["detail"]


def test_me_devolve_o_dono_do_token(cliente: TestClient, usuario: dict):
    resposta = cliente.get("/usuarios/me", headers=usuario["headers"])
    assert resposta.status_code == 200
    assert resposta.json()["email"] == "ana@exemplo.com"


def test_rota_antiga_que_expunha_qualquer_usuario_nao_existe_mais(
    cliente: TestClient, usuario: dict
):
    """GET /usuarios/{id} devolvia nome e e-mail de QUALQUER usuário."""
    assert cliente.get(f"/usuarios/{usuario['id']}").status_code in (404, 405)


# ================================================================ autenticação

def test_sem_token_devolve_401_com_www_authenticate(cliente: TestClient):
    for metodo, caminho in (
        ("get", "/usuarios/me"),
        ("get", "/tasks"),
        ("post", "/tasks"),
        ("get", "/tasks/resumo"),
        ("get", "/tasks/analytics"),
        ("get", "/tasks/1"),
        ("patch", "/tasks/1"),
        ("delete", "/tasks/1"),
    ):
        resposta = getattr(cliente, metodo)(caminho)
        assert resposta.status_code == 401, f"{metodo.upper()} {caminho}"
        assert resposta.headers["www-authenticate"] == "Bearer"


def test_token_adulterado_devolve_401(cliente: TestClient, usuario: dict):
    adulterado = usuario["token"][:-2] + ("aa" if not usuario["token"].endswith("aa") else "bb")
    resposta = cliente.get("/tasks", headers={"Authorization": f"Bearer {adulterado}"})
    assert resposta.status_code == 401


def test_token_assinado_com_outro_segredo_devolve_401(cliente: TestClient, usuario: dict):
    falso = TokenJWT("outro-segredo-qualquer-" + "x" * 20, 60).emitir(usuario["id"]).valor
    resposta = cliente.get("/tasks", headers={"Authorization": f"Bearer {falso}"})
    assert resposta.status_code == 401


def test_token_expirado_devolve_401_com_mensagem_de_sessao_expirada(
    cliente: TestClient, usuario: dict
):
    import os

    tokens = TokenJWT(os.environ["JWT_SECRET"], expira_minutos=1)
    antigo = tokens.emitir(usuario["id"], agora=datetime.now(timezone.utc) - timedelta(hours=1))
    resposta = cliente.get("/tasks", headers={"Authorization": f"Bearer {antigo.valor}"})
    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "Sessão expirada. Entre novamente."


# ===================================================================== tarefas

def test_criar_tarefa_nasce_pendente_e_pertence_a_quem_criou(
    cliente: TestClient, usuario: dict
):
    resposta = cliente.post(
        "/tasks",
        json={"titulo": "Entregar o relatório", "prioridade": "alta", "prazo": "2026-12-20"},
        headers=usuario["headers"],
    )
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["status"] == "pendente"
    assert corpo["concluidoEm"] is None
    assert corpo["usuarioId"] == usuario["id"]


def test_usuario_id_enviado_no_corpo_e_ignorado(
    cliente: TestClient, usuario: dict, outro_usuario: dict
):
    """O dono vem do token: não adianta mandar o id de outra pessoa."""
    resposta = cliente.post(
        "/tasks",
        json={"titulo": "Tentativa", "usuarioId": outro_usuario["id"]},
        headers=usuario["headers"],
    )
    assert resposta.status_code == 201
    assert resposta.json()["usuarioId"] == usuario["id"]


def test_datas_saem_com_fuso_utc(criar_tarefa):
    tarefa = criar_tarefa()
    assert tarefa["criadoEm"].endswith("Z")
    assert tarefa["atualizadoEm"].endswith("Z")


def test_criar_tarefa_com_prioridade_invalida_devolve_422(
    cliente: TestClient, usuario: dict
):
    resposta = cliente.post(
        "/tasks", json={"titulo": "X", "prioridade": "altissima"}, headers=usuario["headers"]
    )
    assert resposta.status_code == 422
    assert resposta.json()["detail"].startswith("Valor inválido para 'prioridade'")


def test_listar_sem_tarefas_devolve_lista_vazia(cliente: TestClient, usuario: dict):
    resposta = cliente.get("/tasks", headers=usuario["headers"])
    assert resposta.status_code == 200
    assert resposta.json() == []
    assert resposta.headers["x-total-count"] == "0"


def test_cada_usuario_so_ve_as_proprias_tarefas(
    cliente: TestClient, usuario: dict, outro_usuario: dict, criar_tarefa
):
    criar_tarefa(titulo="Da Ana")
    criar_tarefa(dono=outro_usuario, titulo="Do Bruno")
    titulos = [t["titulo"] for t in cliente.get("/tasks", headers=usuario["headers"]).json()]
    assert titulos == ["Da Ana"]


def test_listar_filtra_por_status(cliente: TestClient, usuario: dict, criar_tarefa):
    primeira = criar_tarefa(titulo="A")
    criar_tarefa(titulo="B")
    cliente.patch(f"/tasks/{primeira['id']}", json={"status": "concluida"}, headers=usuario["headers"])

    pendentes = cliente.get("/tasks?status=pendente", headers=usuario["headers"]).json()
    assert [t["titulo"] for t in pendentes] == ["B"]


def test_listar_ordena_por_prioridade_da_mais_urgente_para_a_menos(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    for prioridade in ("baixa", "urgente", "media"):
        criar_tarefa(titulo=prioridade, prioridade=prioridade)
    resposta = cliente.get(
        "/tasks?ordenarPor=prioridade&ordem=asc", headers=usuario["headers"]
    )
    assert [t["prioridade"] for t in resposta.json()] == ["urgente", "media", "baixa"]


def test_ordenar_por_prazo_deixa_tarefas_sem_prazo_no_fim(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    """O front espera "sem prazo vai pro fim" — nos dois sentidos."""
    criar_tarefa(titulo="sem prazo")
    criar_tarefa(titulo="dez", prazo="2026-12-01")
    criar_tarefa(titulo="jan", prazo="2026-01-01")
    asc = cliente.get("/tasks?ordenarPor=prazo&ordem=asc", headers=usuario["headers"]).json()
    desc = cliente.get("/tasks?ordenarPor=prazo&ordem=desc", headers=usuario["headers"]).json()
    assert [t["titulo"] for t in asc] == ["jan", "dez", "sem prazo"]
    assert [t["titulo"] for t in desc] == ["dez", "jan", "sem prazo"]


def test_campo_de_ordenacao_invalido_devolve_422(cliente: TestClient, usuario: dict):
    resposta = cliente.get("/tasks?ordenarPor=inventado", headers=usuario["headers"])
    assert resposta.status_code == 422


def test_busca_por_texto_ignora_maiusculas(cliente: TestClient, usuario: dict, criar_tarefa):
    criar_tarefa(titulo="Organizar planilha de gastos")
    criar_tarefa(titulo="Comprar presente")
    resposta = cliente.get("/tasks?busca=PLANILHA", headers=usuario["headers"])
    assert [t["titulo"] for t in resposta.json()] == ["Organizar planilha de gastos"]
    assert resposta.headers["x-total-count"] == "1"


def test_busca_trata_curinga_do_sql_como_texto(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    """`%` digitado pelo usuário não pode virar "qualquer coisa" no LIKE."""
    criar_tarefa(titulo="Aumentar 10% das vendas")
    criar_tarefa(titulo="Outra tarefa")
    resposta = cliente.get("/tasks?busca=%25", headers=usuario["headers"])
    assert [t["titulo"] for t in resposta.json()] == ["Aumentar 10% das vendas"]


def test_filtrar_por_prazo_ate(cliente: TestClient, usuario: dict, criar_tarefa):
    hoje = date.today()
    criar_tarefa(titulo="Vence logo", prazo=str(hoje + timedelta(days=1)))
    criar_tarefa(titulo="Vence tarde", prazo=str(hoje + timedelta(days=30)))
    resposta = cliente.get(
        f"/tasks?prazoAte={hoje + timedelta(days=7)}", headers=usuario["headers"]
    )
    assert [t["titulo"] for t in resposta.json()] == ["Vence logo"]


def test_listagem_nao_trunca_em_silencio(cliente: TestClient, usuario: dict, criar_tarefa):
    """Antes: 61 tarefas -> 50 devolvidas, sem aviso. Agora o total vem no cabeçalho."""
    for i in range(61):
        criar_tarefa(titulo=f"t{i}")
    padrao = cliente.get("/tasks", headers=usuario["headers"])
    assert len(padrao.json()) == 61
    assert padrao.headers["x-total-count"] == "61"

    pagina = cliente.get("/tasks?limit=10&offset=55", headers=usuario["headers"])
    assert len(pagina.json()) == 6
    assert pagina.headers["x-total-count"] == "61"


def test_limit_fora_da_faixa_devolve_422(cliente: TestClient, usuario: dict):
    resposta = cliente.get("/tasks?limit=5000", headers=usuario["headers"])
    assert resposta.status_code == 422
    assert resposta.json()["detail"] == "O campo 'limit' pode ser no máximo 1000."


def test_consultar_uma_tarefa(cliente: TestClient, usuario: dict, criar_tarefa):
    tarefa = criar_tarefa(titulo="Única")
    resposta = cliente.get(f"/tasks/{tarefa['id']}", headers=usuario["headers"])
    assert resposta.status_code == 200
    assert resposta.json()["titulo"] == "Única"


def test_concluir_tarefa_preenche_a_data(cliente: TestClient, usuario: dict, criar_tarefa):
    tarefa = criar_tarefa()
    resposta = cliente.patch(
        f"/tasks/{tarefa['id']}", json={"status": "concluida"}, headers=usuario["headers"]
    )
    assert resposta.status_code == 200
    assert resposta.json()["concluidoEm"].endswith("Z")


def test_reabrir_tarefa_limpa_a_data(cliente: TestClient, usuario: dict, criar_tarefa):
    tarefa = criar_tarefa()
    url = f"/tasks/{tarefa['id']}"
    cliente.patch(url, json={"status": "concluida"}, headers=usuario["headers"])
    resposta = cliente.patch(url, json={"status": "pendente"}, headers=usuario["headers"])
    assert resposta.json()["concluidoEm"] is None


def test_editar_titulo_de_tarefa_concluida_preserva_a_data(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    """A RN-03 verificada de ponta a ponta, atravessando todas as camadas."""
    url = f"/tasks/{criar_tarefa(titulo='Original')['id']}"
    concluida = cliente.patch(url, json={"status": "concluida"}, headers=usuario["headers"]).json()
    editada = cliente.patch(url, json={"titulo": "Título novo"}, headers=usuario["headers"]).json()
    assert editada["titulo"] == "Título novo"
    assert editada["concluidoEm"] == concluida["concluidoEm"]


def test_apagar_o_prazo_e_diferente_de_nao_informar(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    """A sentinela NAO_INFORMADO em ação."""
    url = f"/tasks/{criar_tarefa(titulo='Com prazo', prazo='2026-12-01')['id']}"
    sem_mencionar = cliente.patch(url, json={"titulo": "Outro"}, headers=usuario["headers"]).json()
    assert sem_mencionar["prazo"] == "2026-12-01"
    apagando = cliente.patch(url, json={"prazo": None}, headers=usuario["headers"]).json()
    assert apagando["prazo"] is None


def test_atualizar_tarefa_inexistente_devolve_404(cliente: TestClient, usuario: dict):
    resposta = cliente.patch(
        "/tasks/9999", json={"status": "concluida"}, headers=usuario["headers"]
    )
    assert resposta.status_code == 404


def test_titulo_vazio_no_patch_devolve_422(cliente: TestClient, usuario: dict, criar_tarefa):
    url = f"/tasks/{criar_tarefa()['id']}"
    resposta = cliente.patch(url, json={"titulo": "   "}, headers=usuario["headers"])
    assert resposta.status_code == 422


def test_remover_tarefa_devolve_204_sem_corpo(cliente: TestClient, usuario: dict, criar_tarefa):
    resposta = cliente.delete(f"/tasks/{criar_tarefa()['id']}", headers=usuario["headers"])
    assert resposta.status_code == 204
    assert resposta.content == b""


def test_remover_a_mesma_tarefa_duas_vezes_devolve_404(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    url = f"/tasks/{criar_tarefa()['id']}"
    cliente.delete(url, headers=usuario["headers"])
    assert cliente.delete(url, headers=usuario["headers"]).status_code == 404


# ======================================================= propriedade da tarefa

def test_ninguem_le_altera_ou_apaga_tarefa_alheia(
    cliente: TestClient, usuario: dict, outro_usuario: dict, criar_tarefa
):
    """O buraco de segurança da versão anterior, agora fechado: 403."""
    url = f"/tasks/{criar_tarefa(titulo='Da Ana')['id']}"
    intruso = outro_usuario["headers"]

    assert cliente.get(url, headers=intruso).status_code == 403
    assert cliente.patch(url, json={"titulo": "invadido"}, headers=intruso).status_code == 403
    assert cliente.delete(url, headers=intruso).status_code == 403

    # E a tarefa continua intacta para a dona.
    assert cliente.get(url, headers=usuario["headers"]).json()["titulo"] == "Da Ana"


# ===================================================================== resumo

def test_resumo_calcula_os_numeros_do_painel(
    cliente: TestClient, usuario: dict, criar_tarefa
):
    ontem = str(date.today() - timedelta(days=1))
    criar_tarefa(titulo="Atrasada", prioridade="urgente", prazo=ontem)
    criar_tarefa(titulo="Pendente", prioridade="baixa")
    feita = criar_tarefa(titulo="Feita", prioridade="alta")
    cliente.patch(f"/tasks/{feita['id']}", json={"status": "concluida"}, headers=usuario["headers"])

    resumo = cliente.get("/tasks/resumo", headers=usuario["headers"]).json()
    # Só os números do Painel: as análises ficam em /tasks/analytics (test_analytics.py).
    assert resumo == {"total": 3, "pendentes": 2, "concluidas": 1, "atrasadas": 1}


def test_resumo_de_usuario_sem_tarefas(cliente: TestClient, usuario: dict):
    resumo = cliente.get("/tasks/resumo", headers=usuario["headers"]).json()
    assert resumo == {"total": 0, "pendentes": 0, "concluidas": 0, "atrasadas": 0}


def test_resumo_so_conta_as_tarefas_do_proprio_usuario(
    cliente: TestClient, usuario: dict, outro_usuario: dict, criar_tarefa
):
    criar_tarefa(titulo="Da Ana")
    criar_tarefa(dono=outro_usuario, titulo="Do Bruno")
    assert cliente.get("/tasks/resumo", headers=usuario["headers"]).json()["total"] == 1


# ====================================================================== geral

def test_raiz_responde(cliente: TestClient):
    assert cliente.get("/").status_code == 200


def test_openapi_expoe_os_endpoints_esperados(cliente: TestClient):
    caminhos = cliente.get("/openapi.json").json()["paths"]
    operacoes = {
        f"{metodo.upper()} {caminho}"
        for caminho, metodos in caminhos.items()
        for metodo in metodos
    }
    assert operacoes == {
        "GET /",
        "POST /usuarios",
        "POST /usuarios/login",
        "POST /usuarios/esqueci-senha",
        "POST /usuarios/redefinir-senha",
        "GET /usuarios/me",
        "GET /tasks",
        "POST /tasks",
        "GET /tasks/resumo",
        "GET /tasks/analytics",
        "GET /tasks/{tarefa_id}",
        "PATCH /tasks/{tarefa_id}",
        "DELETE /tasks/{tarefa_id}",
    }


def test_openapi_declara_o_esquema_bearer(cliente: TestClient):
    """É o que faz aparecer o botão "Authorize" no /docs."""
    esquemas = cliente.get("/openapi.json").json()["components"]["securitySchemes"]
    assert any(e["scheme"].lower() == "bearer" for e in esquemas.values())


def test_cors_expoe_o_total_para_o_navegador(cliente: TestClient, usuario: dict):
    resposta = cliente.get(
        "/tasks", headers={**usuario["headers"], "Origin": "http://localhost:5173"}
    )
    assert resposta.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "x-total-count" in resposta.headers["access-control-expose-headers"].lower()


def test_dois_usuarios_independentes(cliente: TestClient):
    """Sanidade da fixture de autenticação usada em toda a suíte."""
    a = cadastrar_e_entrar(cliente, "A", "a@exemplo.com")
    b = cadastrar_e_entrar(cliente, "B", "b@exemplo.com")
    assert a["id"] != b["id"] and a["token"] != b["token"]
