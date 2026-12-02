# Todo List API

Backend do **ToDo List**, construído com **FastAPI** e **SQLAlchemy** (SQLite local ou **PostgreSQL** no Render), com
autenticação por **token JWT**. É a API pensada para substituir o armazenamento simulado
(`localStorage`) do front-end React do projeto.

Curso **Desenvolvedor Full Stack** — SENAC Minas Gerais.

> **Dia 14 de 14 — a entrega.** Esta pasta é o projeto completo. A funcionalidade de hoje são
> três *insights* de produtividade no `GET /tasks/analytics` — tempo médio para concluir,
> conclusões por dia da semana e percentual no prazo —, e com ela vêm o script cliente, este
> README e o checklist de entrega. O registro do dia está no [COMMIT.md](COMMIT.md); a
> evolução dia a dia, no [README principal](../README.md).

**Versão:** 1.0.0 · **Stack:** Python 3.11+ · FastAPI · SQLAlchemy 2 · Pydantic v2 · SQLite / PostgreSQL · PyJWT · bcrypt · pandas

---

## O que a API faz

- Cadastra usuários com a senha guardada como **hash bcrypt** (nunca em texto puro).
- Faz login e devolve um **token de acesso (JWT)**; as rotas de tarefas exigem esse token.
- Cada usuário **só enxerga e altera as próprias tarefas** — o dono vem do token.
- Cria, lista, consulta, atualiza e remove tarefas.
- Filtra por status, prioridade, prazo e **texto do título**; ordena por data de criação,
  prazo (sem prazo sempre no fim) ou prioridade (urgente primeiro); pagina com o total no
  cabeçalho `X-Total-Count`.
- Controla sozinha a data de conclusão de cada tarefa (RN-03).
- Entrega os números do Painel e as **análises da página Analytics**, calculadas com a
  biblioteca de dados **pandas**.

A API **não possui interface gráfica**: expõe endpoints HTTP que recebem e devolvem JSON.

---

## Arquitetura

O projeto é organizado em camadas, **uma pasta por camada**, com uma regra clara de
dependência: **cada camada só conhece a de baixo**.

```
   api/routers/      HTTP: recebe requisição, devolve resposta
       ↓             (não sabe SQL, não decide regra de negócio)
   services/         Regras de negócio e orquestração
       ↓             (não sabe HTTP, não escreve SQL)
   repositories/     Acesso ao banco
       ↓             (não decide regra de negócio)
   models/           Entidades com seus dados e seus invariantes
```

Ao lado delas, `schemas/` define o formato do JSON, `core/` guarda o que todas as camadas
usam (configuração, segurança, exceções) e `db/` cuida da conexão com o banco.

Dentro de cada camada há **um arquivo por entidade** (`usuario.py`, `tarefa.py`). Para
encontrar algo, pergunte primeiro "que camada?" e depois "de qual entidade?": a regra de
concluir uma tarefa está em `models/tarefa.py`; a busca de tarefas no banco, em
`repositories/tarefa.py`.

- **As regras de negócio moram nas entidades.** A RN-03 (data de conclusão) está nos métodos
  `concluir` e `reabrir` da `Tarefa`, o único caminho para mudar o status.
- **O domínio não conhece HTTP.** Serviços e modelos levantam exceções próprias
  (`app/core/exceptions.py`); é `main.py` que as traduz em código de status, num único tratador.
- **Os testes rodam sem PostgreSQL.** A suíte usa SQLite em memória e um hash instantâneo no
  lugar do bcrypt, porque as duas coisas estão atrás de abstrações.

---

## Pré-requisitos

| Item | Versão | Para quê |
|---|---|---|
| Python | 3.11 ou superior | Executar a aplicação |
| Banco de dados | — | **SQLite** (já vem com o Python, nada a instalar) **ou** um PostgreSQL no [Render](https://render.com) |

> Para **rodar os testes**, só o Python é necessário: a suíte usa SQLite em memória.

---

## Instalação

### 1. Preparar o ambiente

```bash
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
```

As versões do `requirements.txt` são **fixas** de propósito: todas foram testadas juntas.

### 2. Configurar o `.env`

Copie o `.env.example` para `.env` e preencha:

| Variável | O que é |
|---|---|
| `DATABASE_URL` | **Obrigatória.** Endereço do banco — veja os dois caminhos abaixo |
| `JWT_SECRET` | **Obrigatória.** Segredo que assina os tokens, com pelo menos 32 caracteres |
| `JWT_EXPIRA_MINUTOS` | Validade do login, em minutos (padrão: 120) |
| `CORS_ORIGINS` | Endereços do front-end autorizados, separados por vírgula (padrão: `http://localhost:5173`) |

Para gerar o `JWT_SECRET`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

#### O banco: dois caminhos

O endereço do banco vem **só** da `DATABASE_URL` — nenhum endereço, usuário ou senha fica
escrito no código. O `.env.example` traz os dois caminhos prontos; deixe **um** ativo e o outro
comentado com `#`:

| Caminho | Quando usar | Linha no `.env` |
|---|---|---|
| **SQLite** (ativo por padrão) | Para começar: o arquivo `todo_list.db` é criado sozinho na primeira execução | `DATABASE_URL=sqlite:///./todo_list.db` |
| **PostgreSQL no Render** | Banco de verdade, na nuvem | A *External Database URL* do Render (*seu banco → Connections*), com duas mudanças: `postgresql://` → `postgresql+psycopg://` no início, e `?sslmode=require` no fim |

Sem a mudança no início, o SQLAlchemy procura o driver `psycopg2`, que não está instalado (o
projeto usa o psycopg 3). A aplicação cria as **tabelas** sozinha ao subir, nos dois caminhos.

> O `.env` **nunca** é versionado — já consta no `.gitignore`, assim como o `todo_list.db`
> (`*.db`). Sem `DATABASE_URL` ou sem `JWT_SECRET`, a API se recusa a subir e explica o que fazer.

### 3. Executar

```bash
uvicorn app.main:app --reload
```

> Rode a partir da **raiz do projeto** (a pasta `dia-14/`). Dentro de `app/`, o
> Python responde `ModuleNotFoundError: No module named 'app'`.

| Endereço | O que é |
|---|---|
| http://localhost:8000/ | Confirma que a API está no ar |
| http://localhost:8000/docs | Swagger UI — documentação interativa e painel de testes |
| http://localhost:8000/redoc | A mesma documentação, em formato de leitura |

---

## Autenticação

1. Cadastre-se em `POST /usuarios`.
2. Entre em `POST /usuarios/login` — a resposta traz o `accessToken`.
3. Envie o token em toda rota protegida, no cabeçalho:

```
Authorization: Bearer <accessToken>
```

**No `/docs`:** depois do login, clique em **Authorize** (cadeado no topo), cole o
`accessToken` e confirme. A partir daí o Swagger envia o cabeçalho sozinho.

O token vale `JWT_EXPIRA_MINUTOS` minutos. Vencido, a API responde **401** com
`"Sessão expirada. Entre novamente."` — o cliente deve mandar a pessoa para o login. Para sair,
basta o cliente apagar o token (não há "logout" no servidor).

---

## Endpoints

| Método | Caminho | Login | Descrição | Sucesso |
|---|---|---|---|---|
| POST | `/usuarios` | — | Cadastra um usuário | 201 |
| POST | `/usuarios/login` | — | Entra e recebe o token | 200 |
| GET | `/usuarios/me` | Sim | Dados de quem está logado | 200 |
| GET | `/tasks` | Sim | Lista as tarefas, com filtros | 200 |
| GET | `/tasks/resumo` | Sim | Números do Painel | 200 |
| GET | `/tasks/analytics` | Sim | Análises da página Analytics (pandas) | 200 |
| POST | `/tasks` | Sim | Cria uma tarefa | 201 |
| GET | `/tasks/{tarefa_id}` | Sim | Consulta uma tarefa | 200 |
| PATCH | `/tasks/{tarefa_id}` | Sim | Altera campos de uma tarefa | 200 |
| DELETE | `/tasks/{tarefa_id}` | Sim | Remove uma tarefa | 204 |

### Parâmetros de `GET /tasks`

| Parâmetro | Exemplo | Efeito |
|---|---|---|
| `status` | `pendente` / `concluida` | Filtra pelo status |
| `prioridade` | `baixa` / `media` / `alta` / `urgente` | Filtra pela prioridade |
| `prazoAte` | `2026-12-31` | Só tarefas com prazo até a data |
| `busca` | `planilha` | Título contém o texto (sem diferenciar maiúsculas) |
| `ordenarPor` | `criadoEm` (padrão) / `prazo` / `prioridade` | Critério de ordenação |
| `ordem` | `desc` (padrão) / `asc` | Sentido |
| `limit` / `offset` | `100` (padrão, máx. 1000) / `0` | Paginação |

O cabeçalho de resposta **`X-Total-Count`** traz o total que atende aos filtros, sem
considerar `limit`/`offset` — assim o cliente sabe se recebeu tudo.

### Códigos de status

| Código | Quando |
|---|---|
| 401 | Sem token, token inválido/expirado, ou e-mail/senha incorretos no login |
| 403 | A tarefa existe, mas é de outro usuário |
| 404 | Tarefa não encontrada |
| 409 | E-mail já cadastrado |
| 422 | Dados inválidos (campo faltando, valor fora da lista, data malformada...) |

### Formato de erro

Todo erro devolve `detail` como **texto em português, pronto para mostrar ao usuário**:

```json
{ "detail": "Já existe uma conta com este e-mail." }
```

Erros de validação (422) trazem também a lista completa, campo a campo:

```json
{
  "detail": "E-mail inválido.",
  "erros": [
    { "campo": "email", "mensagem": "E-mail inválido." },
    { "campo": "senha", "mensagem": "O campo 'senha' precisa ter pelo menos 6 caractere(s)." }
  ]
}
```

### Contrato JSON

Os campos saem em **camelCase** (`usuarioId`, `criadoEm`, `concluidoEm`). Do lado do Python os
nomes são `snake_case`; a tradução acontece nos schemas, e a entrada aceita as duas formas.

As **datas/horas saem em UTC com fuso** (`2026-10-01T19:08:11Z`) — o navegador converte para o
horário de quem está vendo. O `prazo` é só data (`2026-12-20`), sem hora.

```json
{
  "id": 1,
  "usuarioId": 1,
  "titulo": "Entregar o relatório",
  "status": "pendente",
  "prioridade": "alta",
  "prazo": "2026-12-20",
  "criadoEm": "2026-10-01T19:08:11.574592Z",
  "atualizadoEm": "2026-10-01T19:08:11.574594Z",
  "concluidoEm": null
}
```

---

## Análise de dados (pandas)

A página **Analytics** do front-end é alimentada por `GET /tasks/analytics`, calculado com a
biblioteca de análise de dados **pandas**. É o único ponto do projeto que usa pandas:
[`app/services/analytics.py`](app/services/analytics.py), com cada operação comentada.

A ideia é a de qualquer análise de dados: as tarefas do usuário viram uma **tabela**
(`DataFrame`, uma linha por tarefa) e cada pergunta é respondida sobre a tabela inteira de uma
vez — sem escrever `for`.

```json
{
  "total": 6,
  "concluidas": 4,
  "taxaConclusao": 67,
  "concluidasNaJanela": 3,
  "concluidasPorDia": [{ "dia": "2026-10-04", "quantidade": 0 }, "..."],
  "pendentesPorPrioridade": { "urgente": 1, "alta": 0, "media": 0, "baixa": 1 },
  "tempoMedioConclusaoDias": 4.5,
  "concluidasPorDiaDaSemana": { "seg": 1, "ter": 1, "qua": 0, "qui": 0, "sex": 2, "sab": 0, "dom": 0 },
  "percentualNoPrazo": 50
}
```

| Campo | O que é | Recurso do pandas |
|---|---|---|
| `taxaConclusao` | % de tarefas concluídas | filtro booleano e contagem |
| `concluidasPorDia` / `concluidasNaJanela` | Conclusões em cada um dos últimos `dias` dias (padrão 7) e o total da janela | `value_counts` + `reindex` (completa os dias sem conclusão com 0) |
| `pendentesPorPrioridade` | Pendentes por prioridade, da mais urgente à menor | `value_counts` + `reindex` |
| `tempoMedioConclusaoDias` | Média de dias entre criar e concluir (`null` se nada foi concluído) | subtração de datas e `.mean()` |
| `concluidasPorDiaDaSemana` | Conclusões de todo o histórico por dia da semana | `.dt.dayofweek` |
| `percentualNoPrazo` | Das concluídas com prazo, % concluídas até o prazo (`null` se nenhuma tinha prazo) | comparação de colunas |

Os quatro primeiros campos têm **o mesmo nome e o mesmo valor** que a `AnalyticsPage` do
front-end calcula hoje no navegador — inclusive o arredondamento, que segue o `Math.round` do
JavaScript (12,5% vira 13%, e não 12% como faria o `round()` do Python). Os três últimos são
análises novas, prontas para o front exibir.

Os números do **Painel** (total, pendentes, concluídas, atrasadas) ficam em `GET /tasks/resumo`,
que não precisa de pandas.

---

## Integração com o front-end

O front-end React (`todo-list-main-completo-uc-01`) ainda usa dados simulados em
`localStorage`. Para ligá-lo a esta API, só o **interior** dos arquivos de `src/services/`
precisa mudar (`fetch()` no lugar de `readCollection`/`writeCollection`), mantendo as mesmas
funções:

| Função do front | Chamada na API | Observação |
|---|---|---|
| `usuarioService.criar(dados)` | `POST /usuarios` | Erro 409 já vem com a mensagem que o front exibe |
| `usuarioService.verificarCredenciais(email, senha)` | `POST /usuarios/login` | 401 → devolver `null`; 200 → guardar o `accessToken` |
| `usuarioService.buscarPorId(id)` | `GET /usuarios/me` | Usado ao abrir o app, para validar a sessão salva |
| `taskService.listarPorUsuario(usuarioId)` | `GET /tasks?limit=1000` | O usuário vem do token; não precisa mais do id |
| `taskService.criar(dados)` | `POST /tasks` | O `usuarioId` do corpo é ignorado |
| `taskService.atualizar(id, patch)` | `PATCH /tasks/{id}` | Mesmo formato de patch parcial |
| `taskService.remover(id)` | `DELETE /tasks/{id}` | — |
| contas da `DashboardPage` | `GET /tasks/resumo` | Opcional: hoje o front calcula sozinho |
| contas da `AnalyticsPage` | `GET /tasks/analytics` | Mesmos nomes de campo que a página já usa |

A outra mudança está na sessão: `authStorage.js` passa a guardar o **token**, e toda chamada
envia `Authorization: Bearer <token>`. Uma resposta **401** em qualquer rota significa "sessão
encerrada": o front deve apagar o token e ir para o login.

---

## Estrutura do projeto

```
dia-14/
├── app/
│   ├── main.py                 # cria a aplicação: CORS, rotas e tradução de erros em HTTP
│   ├── api/                    # camada HTTP
│   │   ├── dependencies.py     #   monta os objetos injetados e identifica o usuário logado
│   │   └── routers/
│   │       ├── usuarios.py     #   cadastro, login e /usuarios/me
│   │       └── tasks.py        #   CRUD de /tasks, /tasks/resumo e /tasks/analytics
│   ├── core/                   # usado por todas as camadas
│   │   ├── config.py           #   configuração imutável, lida do .env
│   │   ├── security.py         #   HashDeSenha/HashBcrypt e TokenJWT
│   │   ├── exceptions.py       #   hierarquia de exceções de domínio
│   │   └── datas.py            #   agora_utc()
│   ├── db/
│   │   └── database.py         # engine, sessão, Base e criar_tabelas()
│   ├── models/                 # entidades: dados + regras de negócio
│   │   ├── enums.py            #   StatusTarefa, PrioridadeTarefa, CampoOrdenacao, Ordem
│   │   ├── usuario.py
│   │   └── tarefa.py
│   ├── schemas/                # contrato JSON (entrada e saída)
│   │   ├── base.py             #   camelCase automático e datas em UTC
│   │   ├── usuario.py          #   cadastro, login e sessão
│   │   ├── tarefa.py           #   tarefa e resumo
│   │   └── analytics.py        #   análises da página Analytics
│   ├── repositories/           # acesso ao banco
│   │   ├── base.py             #   RepositorioBase: buscar, salvar, remover
│   │   ├── usuario.py
│   │   └── tarefa.py           #   filtros, ordenação e paginação
│   └── services/               # regras de negócio e orquestração
│       ├── usuario.py          #   cadastro, login e token
│       ├── tarefa.py           #   CRUD com checagem de dono e resumo
│       └── analytics.py        #   análises com pandas
├── tests/
│   ├── conftest.py           # SQLite em memória, hash instantâneo, usuários logados
│   ├── test_dominio.py       # regras de negócio, sem banco e sem HTTP
│   ├── test_api.py           # endpoints, permissões e contrato JSON
│   ├── test_seguranca.py     # bcrypt real, tokens e configuração
│   └── test_analytics.py     # análises com pandas, com datas fixas
├── scripts/
│   └── cliente_teste.py      # script da Aula 21 (consome a API, aplica algoritmos)
├── pytest.ini
├── .env.example              # modelo de configuração (versionado)
├── requirements.txt
├── README.md
└── COMMIT.md                 # o commit do Dia 14, documentado
```

---

## Testes

```bash
python -m pytest
```

São **101 testes automatizados**:

| Arquivo | O que verifica | Precisa de banco? |
|---|---|---|
| `tests/test_dominio.py` | As regras de negócio direto nos objetos | Não |
| `tests/test_api.py` | Os endpoints, a proteção por token, o isolamento entre usuários e o contrato JSON | SQLite em memória |
| `tests/test_seguranca.py` | O bcrypt de verdade, os tokens (expirado, adulterado, sem assinatura) e a configuração | Não |
| `tests/test_analytics.py` | Cada métrica do pandas, conferida com contas feitas à mão sobre datas fixas | SQLite em memória |

---

## Limitações conhecidas

- **Sem migrações (Alembic).** As tabelas são criadas por `create_all` ao subir. Ele cria o que
  falta, mas **não altera** tabelas existentes: mudanças de coluna exigem recriar o banco de
  desenvolvimento. Próximo passo natural: adotar o Alembic.
- **Sem refresh token.** Quando o token vence, a pessoa entra de novo.
- **Sem recuperação de senha** (envio de e-mail). O front-end simula essa tela.
- **"Atrasada" e "concluídas por dia" usam a data do servidor.** Com o servidor em UTC, perto
  da meia-noite o resultado pode divergir do horário do Brasil.

---

## Como o projeto foi construído

Em 14 dias, numa construção **vertical**: cada dia entregou uma funcionalidade, atravessando
todas as camadas, e terminou com a API no ar e os testes verdes. Cada pasta é o projeto
completo como estava ao fim daquele dia, e cada dia é um commit deste repositório.

| Dia | Funcionalidade | Rota | Testes | Pasta |
|---|---|---|---|---|
| 1 | Consultar se a API está no ar | `GET /` | 2 | [`dia-01/`](../dia-01/) |
| 2 | Criar uma conta | `POST /usuarios` | 12 | [`dia-02/`](../dia-02/) |
| 3 | Cadastro com e-mail único e erros em português | `POST /usuarios` (409 e 422) | 18 | [`dia-03/`](../dia-03/) |
| 4 | Entrar no sistema (login) | `POST /usuarios/login` | 30 | [`dia-04/`](../dia-04/) |
| 5 | Ver o meu perfil, autenticado pelo token | `GET /usuarios/me` | 37 | [`dia-05/`](../dia-05/) |
| 6 | Criar uma tarefa | `POST /tasks` | 50 | [`dia-06/`](../dia-06/) |
| 7 | Listar as minhas tarefas | `GET /tasks` | 52 | [`dia-07/`](../dia-07/) |
| 8 | Consultar, editar e excluir uma tarefa | `GET`, `PATCH`, `DELETE /tasks/{tarefa_id}` | 59 | [`dia-08/`](../dia-08/) |
| 9 | Concluir e reabrir uma tarefa (RN-03) | `PATCH` com `status` | 69 | [`dia-09/`](../dia-09/) |
| 10 | Filtrar e buscar tarefas | `GET /tasks?status=&prioridade=&prazoAte=&busca=` | 73 | [`dia-10/`](../dia-10/) |
| 11 | Ordenar e paginar a lista (e CORS) | `GET /tasks?ordenarPor=&ordem=&limit=&offset=` | 80 | [`dia-11/`](../dia-11/) |
| 12 | Ver os números do Painel | `GET /tasks/resumo` | 86 | [`dia-12/`](../dia-12/) |
| 13 | Ver as análises da página Analytics (pandas) | `GET /tasks/analytics` | 95 | [`dia-13/`](../dia-13/) |
| 14 | Ver insights de produtividade e entregar | `GET /tasks/analytics` (+3 métricas) | 101 | [`dia-14/`](../dia-14/) |

A versão `1.0.0` desta pasta é a primeira completa desta construção. O código é o mesmo do
projeto [`todo-list-backend`](../../todo-list-backend/) — só o número da versão difere: lá ele
carrega o histórico das versões anteriores do projeto (`3.2.0`).

---

## Documentação

- **Documentação viva (OpenAPI):** `/docs` e `/redoc`, com a aplicação em execução.
- **[Passo a passo de construção](../../todo-list-backend/docs/passo-a-passo-construcao.md):** como construir este
  servidor do zero, arquivo por arquivo, com cada conceito explicado e uma verificação ao fim de
  cada passo.
- **[Roteiro de construção em 14 dias](../../todo-list-backend/docs/roteiro-de-construcao-14-dias.md):**
  o plano de cada dia — funcionalidade, critérios de pronto, armadilhas e exercício.
- **[Manual técnico](../../todo-list-backend/docs/manual_tecnico.md):** manual da versão anterior (com MySQL e
  sem login) — útil como referência de método; o contrato e a instalação válidos são os deste
  README.
