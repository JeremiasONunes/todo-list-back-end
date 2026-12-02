"""Consome a Todo List API e aplica sobre a resposta os algoritmos da Aula 21.

A API exige login: o script entra com o e-mail e a senha abaixo (cadastre esse
usuário antes, pelo /docs) e usa o token recebido para buscar as tarefas.
"""

import time
from datetime import date

import requests

BASE_URL = "http://localhost:8000"
EMAIL = "ana@exemplo.com"
SENHA = "senha123"


def entrar(email: str, senha: str) -> str:
    """Faz login e devolve o token de acesso.

    Raises:
        requests.HTTPError: Se o login falhar (401 = e-mail ou senha incorretos).
    """
    resposta = requests.post(
        f"{BASE_URL}/usuarios/login",
        json={"email": email, "senha": senha},
        timeout=10,
    )
    resposta.raise_for_status()
    return resposta.json()["accessToken"]


def buscar_tarefas(token: str) -> list[dict]:
    """Busca TODAS as tarefas do usuário dono do token.

    Raises:
        requests.HTTPError: Se a API responder com erro.
    """
    resposta = requests.get(
        f"{BASE_URL}/tasks",
        params={"limit": 1000},
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )
    resposta.raise_for_status()
    return resposta.json()


def insertion_sort(tarefas: list[dict], campo: str) -> list[dict]:
    """Ordena a lista pelo campo informado — Insertion Sort, Aula 21."""
    lista = tarefas.copy()
    for i in range(1, len(lista)):
        atual = lista[i]
        j = i - 1
        while j >= 0 and str(lista[j][campo]) > str(atual[campo]):
            lista[j + 1] = lista[j]
            j -= 1
        lista[j + 1] = atual
    return lista


def busca_binaria(tarefas_ordenadas: list[dict], id_procurado: int) -> int:
    """Busca uma tarefa por id em lista ordenada. Retorna o índice ou -1."""
    inicio, fim = 0, len(tarefas_ordenadas) - 1
    while inicio <= fim:
        meio = (inicio + fim) // 2
        if tarefas_ordenadas[meio]["id"] == id_procurado:
            return meio
        if tarefas_ordenadas[meio]["id"] < id_procurado:
            inicio = meio + 1
        else:
            fim = meio - 1
    return -1


def contar_concluidas(tarefas: list[dict]) -> int:
    """Conta recursivamente quantas tarefas estão concluídas."""
    if not tarefas:
        return 0
    primeira = 1 if tarefas[0]["status"] == "concluida" else 0
    return primeira + contar_concluidas(tarefas[1:])


if __name__ == "__main__":
    tarefas = buscar_tarefas(entrar(EMAIL, SENHA))
    print(f"{len(tarefas)} tarefas recebidas da API.\n")

    inicio = time.perf_counter()
    por_titulo = insertion_sort(tarefas, "titulo")
    tempo_manual = time.perf_counter() - inicio

    inicio = time.perf_counter()
    por_titulo_python = sorted(tarefas, key=lambda t: t["titulo"])
    tempo_sorted = time.perf_counter() - inicio

    print(f"Insertion Sort manual: {tempo_manual:.6f}s")
    print(f"sorted() do Python:    {tempo_sorted:.6f}s\n")

    por_id = sorted(tarefas, key=lambda t: t["id"])
    indice = busca_binaria(por_id, id_procurado=7)
    print(f"Busca binária pelo id 7: índice {indice}\n")

    print(f"Concluídas (recursivo): {contar_concluidas(tarefas)}")

    # Tarefas atrasadas: prazo vencido e ainda não concluídas
    hoje = date.today().isoformat()
    atrasadas = []
    for t in tarefas:
        if t["prazo"] and t["prazo"] < hoje and t["status"] != "concluida":
            atrasadas.append(t)
    print(f"Atrasadas: {len(atrasadas)}")
    for t in atrasadas:
        print(f"  - [{t['prioridade']:>7}] {t['titulo']} (venceu em {t['prazo']})")
