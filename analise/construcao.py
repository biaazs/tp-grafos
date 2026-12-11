"""Modelagem: transforma o dataset coletado nos grafos da Etapa 2.

REGRAS (decisões documentadas no relatório e no README)
------------------------------------------------------
Vértice: um usuário humano do GitHub.
Aresta (u, v): u realizou uma ação dirigida a um item (issue/PR) criado por v.

Tipo de interação                                   Rede            Peso
Comentário de u em issue/PR de v (conversa ou        discussões       2
  comentário em linha de código)
u fecha issue aberta por v                           gerenciamento    3
u revisa/aprova PR aberto por v                      revisão          4
u faz merge de PR aberto por v                       revisão          5

- Pesos se ACUMULAM: 3 comentários de u em itens de v -> peso 6.
- Grafo consolidado: soma das três redes no mesmo par ordenado (u, v).
- Abertura de issue/PR não tem "alvo": ela define o v das interações acima
  e é registrada como PESO DO VÉRTICE (nº de issues + PRs abertos).
- Interações consigo mesmo (u == v) são descartadas (o grafo é simples).
- Bots (type == "Bot" ou login terminado em "[bot]") são descartados, tanto
  como autores das ações quanto como autores dos itens. Além disso, contas
  automatizadas que o GitHub registra como usuário comum foram identificadas
  manualmente (lista CONTAS_AUTOMATIZADAS) e também são descartadas.
- Contas excluídas ("ghost") são descartadas: não dá para saber se várias
  ações de "ghost" são da mesma pessoa.
- Contagem dupla: cada evento tem id único na API (comentário, revisão) ou é
  único por item (fechamento, merge); duplicatas foram removidas na coleta.
  Uma revisão e os comentários em linha que a acompanham são eventos
  diferentes na API e contam separadamente (uma vez cada).
- Eventos com vários participantes (ex.: discussão com 5 pessoas): cada
  comentário gera aresta só para o AUTOR DO ITEM, não para todos os
  participantes. Isso evita criar ligações que não aconteceram de fato.
- Índices: todos os usuários que participam de pelo menos uma interação
  (entre pessoas distintas) recebem um índice global 0..n-1, o MESMO nos
  quatro grafos, para permitir comparação e integração.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field

from grafos import AbstractGraph, AdjacencyListGraph

GHOST = "ghost"

# Contas automatizadas registradas como "User" (não marcadas como bot pela API).
# meeseeksmachine: robô do MeeseeksDev usado pelo matplotlib; abriu 163 PRs no
# período, todos com título "Backport PR #... on branch v3.x.x".
CONTAS_AUTOMATIZADAS = {"meeseeksmachine"}

PESOS = {
    "comentario": 2.0,
    "fechamento": 3.0,
    "revisao": 4.0,
    "merge": 5.0,
}

REDE_DO_TIPO = {
    "comentario": "discussoes",
    "fechamento": "gerenciamento",
    "revisao": "revisao",
    "merge": "revisao",
}

NOMES_REDES = {
    "discussoes": "Rede de discussões",
    "gerenciamento": "Rede de gerenciamento de issues",
    "revisao": "Rede de revisão e integração",
    "consolidado": "Grafo consolidado",
}


@dataclass
class Interacao:
    origem: str
    destino: str
    tipo: str  # chave de PESOS


@dataclass
class Modelo:
    """Resultado da modelagem: usuários, índices, interações e grafos."""
    usuarios: list[str]                       # índice -> login
    indice: dict[str, int]                    # login -> índice
    interacoes: list[Interacao]
    itens_abertos: dict[str, int]             # login -> nº de issues/PRs abertos
    grafos: dict[str, AbstractGraph] = field(default_factory=dict)
    contagens: dict[str, dict[tuple[int, int], int]] = field(default_factory=dict)
    descartes: dict[str, int] = field(default_factory=dict)


def carregar_dataset(caminho: str) -> dict:
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _eh_bot(login: str | None, is_bot: bool) -> bool:
    return is_bot or (login in CONTAS_AUTOMATIZADAS)


def _valido(login: str | None, is_bot: bool) -> bool:
    return bool(login) and login != GHOST and not _eh_bot(login, is_bot)


def extrair_interacoes(dataset: dict) -> tuple[list[Interacao], dict[str, int], dict[str, int]]:
    """Aplica as regras de modelagem e devolve (interações, itens abertos
    por usuário, contadores de descartes)."""
    itens = {i["number"]: i for i in dataset["items"]}
    interacoes: list[Interacao] = []
    descartes = defaultdict(int)
    abertos = defaultdict(int)

    def registrar(origem, origem_bot, item, tipo):
        destino, destino_bot = item["author"], item["author_is_bot"]
        if _eh_bot(origem, origem_bot) or _eh_bot(destino, destino_bot):
            descartes["bot"] += 1
        elif not _valido(origem, False) or not _valido(destino, False):
            descartes["conta_excluida"] += 1
        elif origem == destino:
            descartes["consigo_mesmo"] += 1
        else:
            interacoes.append(Interacao(origem, destino, tipo))

    for item in itens.values():
        if _valido(item["author"], item["author_is_bot"]):
            abertos[item["author"]] += 1

    for c in dataset["comments"]:
        item = itens.get(c["item_number"])
        if item:
            registrar(c["author"], c["author_is_bot"], item, "comentario")

    for item in itens.values():
        if not item["is_pr"] and item["state"] == "closed" and item["closed_by"]:
            registrar(item["closed_by"], item["closed_by_is_bot"], item, "fechamento")
        if item["is_pr"] and item["merged"] and item["merged_by"]:
            registrar(item["merged_by"], item["merged_by_is_bot"], item, "merge")

    for r in dataset["reviews"]:
        item = itens.get(r["pr_number"])
        if item:
            registrar(r["author"], r["author_is_bot"], item, "revisao")

    return interacoes, dict(abertos), dict(descartes)


def construir_modelo(dataset: dict, GraphClass=AdjacencyListGraph,
                     ponderado: bool = True) -> Modelo:
    """Monta os quatro grafos usando a biblioteca da Etapa 1.

    ponderado=False cria as mesmas arestas com peso 1 (usado para medir o
    efeito da ponderação nos algoritmos)."""
    interacoes, abertos, descartes = extrair_interacoes(dataset)

    # índice global: ordem alfabética (case-insensitive) => reprodutível
    logins = sorted({x for i in interacoes for x in (i.origem, i.destino)}, key=str.lower)
    indice = {login: k for k, login in enumerate(logins)}
    modelo = Modelo(logins, indice, interacoes, abertos, descartes=descartes)

    for nome in NOMES_REDES:
        g = GraphClass(len(logins))
        for k, login in enumerate(logins):
            g.setVertexLabel(k, login)
            g.setVertexWeight(k, float(abertos.get(login, 0)))
        modelo.grafos[nome] = g
        modelo.contagens[nome] = defaultdict(int)

    for it in interacoes:
        u, v = indice[it.origem], indice[it.destino]
        peso = PESOS[it.tipo] if ponderado else 1.0
        for nome in (REDE_DO_TIPO[it.tipo], "consolidado"):
            g = modelo.grafos[nome]
            if g.hasEdge(u, v):
                if ponderado:
                    g.setEdgeWeight(u, v, g.getEdgeWeight(u, v) + peso)
            else:
                g.addEdge(u, v)  # peso inicial da biblioteca = 1.0
                g.setEdgeWeight(u, v, peso)
            modelo.contagens[nome][(u, v)] += 1

    return modelo
