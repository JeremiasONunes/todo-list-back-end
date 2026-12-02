# Commit do Dia 14

```
Dia 14 — Acrescenta insights de produtividade e entrega o projeto
```

| Item | Valor |
|---|---|
| Funcionalidade | Ver insights de produtividade — e entregar o projeto |
| Rotas novas | nenhuma — o `GET /tasks/analytics` ganhou 3 métricas |
| Testes | 6 novos — **101** no total |
| Bibliotecas novas | `requests` (usada pelo script cliente) |

---

## O que foi feito

**A funcionalidade:** três análises novas no `GET /tasks/analytics`, que o front-end ainda não
mostra e que ficam naturais com pandas:

| Campo | Pergunta que responde | Recurso do pandas |
|---|---|---|
| `tempoMedioConclusaoDias` | Quantos dias, em média, levo da criação à conclusão? | subtração de colunas de datas e `.mean()` |
| `concluidasPorDiaDaSemana` | Em que dias da semana eu mais concluo? | `.dt.dayofweek` + `value_counts` + `reindex` |
| `percentualNoPrazo` | Das concluídas que tinham prazo, quantas % terminei no prazo? | filtro `notna()` e média de True/False |

Quando não há dados — nada concluído, ou nenhuma concluída com prazo —, a resposta é `null`,
e não um erro de divisão por zero.

**A entrega:** o script cliente, o README completo e o checklist de entrega conferido item a
item.

**O resultado:** esta pasta é **igual ao projeto [`todo-list-backend`](../../todo-list-backend/)**
— todo o código, os testes, o script e a configuração. A única diferença é o número da versão no
`main.py`: aqui `1.0.0`, a primeira versão completa desta construção; lá `3.2.0`, que carrega o
histórico das versões anteriores do projeto.

## Arquivos

| Arquivo | Situação | O que mudou |
|---|---|---|
| `app/services/analytics.py` | alterado | `_tempo_medio_conclusao`, `_por_dia_da_semana` e `_percentual_no_prazo`; a tabela ganha as colunas `prazo` e `criado_em`; `DIAS_DA_SEMANA` |
| `app/schemas/analytics.py` | alterado | Os três campos novos no `AnalyticsOut`, com a descrição de cada um no `/docs` |
| `app/api/routers/tasks.py` | alterado | A docstring do `GET /tasks/analytics` cita as sete métricas |
| `app/models/__init__.py` | alterado | A docstring final do pacote |
| `app/main.py` | alterado | Versão `1.0.0` |
| `scripts/cliente_teste.py` | novo | Um cliente Python (`requests`): faz login, busca as tarefas e aplica os algoritmos da Aula 21 (Insertion Sort, busca binária, contagem recursiva) |
| `tests/test_analytics.py` | alterado | +6 testes: tempo médio, dia da semana, percentual no prazo, concluída no próprio dia do prazo, só pendentes sem média nem percentual, e o contrato completo da rota em camelCase. O teste do usuário sem tarefas recupera as três verificações das métricas de hoje |
| `requirements.txt` | alterado | `requests` |
| `pytest.ini` | alterado | Os filtros de aviso completos, com a justificativa de cada um |
| `.env.example` | alterado | O cabeçalho final |
| `README.md` | alterado | O README de entrega: arquitetura, instalação, os dois caminhos de banco, autenticação, endpoints, contrato, análises, integração com o front, testes, limitações e a tabela dos 14 dias |

Com isso, **todos os arquivos** de `app/`, `tests/` e `scripts/` são iguais aos do projeto final
— exceto a versão no `main.py`.

## Decisões do dia

- **`null` em vez de erro quando não há dados.** Sem tarefas concluídas, não existe tempo
  médio; sem concluídas com prazo, não existe percentual. A API responde `null`, e o front-end
  decide o que mostrar.
- **"No prazo" inclui o próprio dia do prazo.** Concluir no dia em que vence é cumprir o prazo
  — há um teste só para esse limite.
- **O dia da semana olha todo o histórico.** Ao contrário de `concluidasPorDia`, que respeita a
  janela de `dias`, o padrão semanal só aparece com o histórico inteiro.
- **Datas fixas nos testes, ao meio-dia em UTC.** Um teste com "hoje" de verdade mudaria de
  resultado conforme o dia; e meia-noite em UTC é o dia anterior no Brasil. O meio-dia em UTC cai
  no mesmo dia em qualquer fuso de −11h a +11h.
- **Versão `1.0.0`.** Os dias foram de `0.1.0` a `0.13.0`; a entrega é a primeira versão
  completa.

## Como foi verificado

```bash
python -m pytest -q                 # 101 passed
python scripts/cliente_teste.py     # com a API no ar na porta 8000
```

Com a API no ar (SQLite do `.env` padrão):

| Situação | Resultado |
|---|---|
| Usuário sem tarefas | `tempoMedioConclusaoDias: null`, `percentualNoPrazo: null`, os sete dias da semana com 0 |
| 5 tarefas, 3 concluídas agora — uma com prazo hoje, uma com prazo ontem, uma sem prazo | `tempoMedioConclusaoDias: 0.0`; os 3 no dia da semana de hoje; `percentualNoPrazo: 50` (com prazo: a de hoje no prazo, a de ontem fora) |
| `scripts/cliente_teste.py` | login, 5 tarefas recebidas, Insertion Sort × `sorted()`, busca binária, 3 concluídas (recursivo) e 1 atrasada listada |

**Checklist de entrega**, conferido com a API no ar:

- [x] `/docs` lista os 10 endpoints
- [x] As tabelas `usuarios` e `tarefas` são criadas no banco do `.env`
- [x] `python -m pytest` → **101 passed**, sem banco nenhum configurado
- [x] `import pandas` só em `app/services/analytics.py`
- [x] Nenhum `import fastapi` em `models/`, `services/` e `repositories/`
- [x] Sem token, `/tasks` responde 401; com o token de outro usuário, a tarefa responde 403
- [x] `tarefa.status = ...` levanta `AttributeError`
- [x] Editar o título de uma tarefa concluída preserva `concluidoEm`
- [x] Nenhuma resposta da API contém `senha` ou `senhaHash`
- [x] Erros 422 trazem `detail` em português
- [x] Nenhum `.env` no git, e um commit por dia — este é o 14º
- [x] README com pré-requisitos, instalação, autenticação, endpoints e limitações conhecidas

E a comparação arquivo por arquivo com o `todo-list-backend`: todo o código, os testes, o
script, o `pytest.ini`, o `requirements.txt` e o `.env.example` iguais — só a linha da versão no
`main.py` difere.

## Fim da construção

| Dia | Funcionalidade | Testes |
|---|---|---|
| 1 | Consultar se a API está no ar | 2 |
| 2 | Criar uma conta | 12 |
| 3 | Cadastro com e-mail único e erros em português | 18 |
| 4 | Entrar no sistema (login) | 30 |
| 5 | Ver o meu perfil, autenticado pelo token | 37 |
| 6 | Criar uma tarefa | 50 |
| 7 | Listar as minhas tarefas | 52 |
| 8 | Consultar, editar e excluir uma tarefa | 59 |
| 9 | Concluir e reabrir uma tarefa (RN-03) | 69 |
| 10 | Filtrar e buscar tarefas | 73 |
| 11 | Ordenar e paginar a lista (e CORS) | 80 |
| 12 | Ver os números do Painel | 86 |
| 13 | Ver as análises da página Analytics (pandas) | 95 |
| 14 | Ver insights de produtividade — e entregar | **101** |

Próximo passo natural, fora destes 14 dias: integrar o front-end React a esta API — o README
traz a tabela "função do front → endpoint".
