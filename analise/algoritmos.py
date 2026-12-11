"""Algoritmos da literatura implementados sobre a biblioteca da Etapa 1.

Só usam a API pública do grafo (getVertexCount, getSuccessors,
getPredecessors, getEdgeWeight, getVertexOutDegree...). Nenhuma biblioteca
pronta de grafos é usada.

1. PageRank (Brin e Page, 1998; Page et al., 1999)
2. Centralidade de intermediação / betweenness (Freeman, 1977), calculada
   com o algoritmo de Brandes (2001)

Funções auxiliares: força (soma de pesos) e componentes fracamente conexas.
"""

from __future__ import annotations

import heapq
from collections import deque

from grafos import AbstractGraph


# ----------------------------------------------------------------------
# 1. PageRank
# ----------------------------------------------------------------------
def pagerank(g: AbstractGraph, d: float = 0.85, ponderado: bool = True,
             tol: float = 1e-10, max_iter: int = 1000) -> list[float]:
    """PageRank pelo método das potências.

    Ideia: um "navegador aleatório" anda pelo grafo. Em cada passo, com
    probabilidade d ele segue uma aresta que sai do vértice atual e, com
    probabilidade 1-d, pula para um vértice qualquer. O PageRank de v é a
    fração do tempo que ele passa em v no longo prazo.

        PR(v) = (1-d)/n + d * [ soma sobre u->v de PR(u) * w(u,v)/S(u)
                               + soma sobre u sem saída de PR(u)/n ]

    onde S(u) é a soma dos pesos que saem de u (ponderado) ou o grau de
    saída de u (não ponderado). Vértices sem arestas de saída ("dangling")
    distribuem seu valor igualmente entre todos (Langville e Meyer, 2006).

    Neste trabalho, a aresta u->v significa "u interagiu com o trabalho de v".
    Então PageRank alto = receber atenção de quem também recebe atenção.
    Retorna uma lista que soma 1.
    """
    n = g.getVertexCount()
    sucessores = [g.getSuccessors(u) for u in range(n)]
    pesos = [
        [g.getEdgeWeight(u, v) if ponderado else 1.0 for v in sucessores[u]]
        for u in range(n)
    ]
    saida = [sum(p) for p in pesos]

    pr = [1.0 / n] * n
    for _ in range(max_iter):
        massa_dangling = sum(pr[u] for u in range(n) if saida[u] == 0)
        base = (1.0 - d) / n + d * massa_dangling / n
        novo = [base] * n
        for u in range(n):
            if saida[u] > 0:
                fator = d * pr[u] / saida[u]
                for v, w in zip(sucessores[u], pesos[u]):
                    novo[v] += fator * w
        diferenca = sum(abs(a - b) for a, b in zip(novo, pr))
        pr = novo
        if diferenca < tol:
            break
    return pr


# ----------------------------------------------------------------------
# 2. Intermediação (betweenness) – algoritmo de Brandes
# ----------------------------------------------------------------------
def betweenness(g: AbstractGraph, ponderado: bool = True,
                normalizado: bool = True) -> list[float]:
    """Centralidade de intermediação: para cada vértice v, soma, sobre
    todos os pares (s, t), a fração dos caminhos mínimos de s até t que
    passam por v.

        CB(v) = soma_{s != v != t} sigma_st(v) / sigma_st

    Algoritmo de Brandes (2001), O(n*m) sem pesos e O(n*m + n^2 log n) com
    pesos:
      1. Para cada origem s, faz uma busca (BFS sem pesos, Dijkstra com
         pesos) contando quantos caminhos mínimos (sigma) chegam a cada
         vértice e quais são os predecessores nesses caminhos.
      2. Percorre os vértices do mais distante ao mais próximo acumulando
         a "dependência" delta(v) = soma sobre w sucessor de v no caminho
         de sigma(v)/sigma(w) * (1 + delta(w)).

    Distância com pesos: o peso da aresta mede FORÇA da interação, mas o
    caminho mínimo precisa de CUSTO. Usamos custo = 1/peso, de modo que
    interações mais fortes deixam os usuários "mais próximos" (Newman,
    2001; Opsahl et al., 2010).

    Normalização (grafo direcionado): divide por (n-1)(n-2).
    """
    n = g.getVertexCount()
    sucessores = [g.getSuccessors(u) for u in range(n)]
    custos = [
        [1.0 / g.getEdgeWeight(u, v) if ponderado else 1.0 for v in sucessores[u]]
        for u in range(n)
    ]
    cb = [0.0] * n

    for s in range(n):
        if not sucessores[s]:
            continue  # s não alcança ninguém: não contribui
        pilha = []                       # vértices em ordem de distância
        preds = [[] for _ in range(n)]   # predecessores em caminhos mínimos
        sigma = [0.0] * n
        sigma[s] = 1.0
        dist = [None] * n
        dist[s] = 0.0

        if ponderado:
            heap = [(0.0, s, s)]
            visitado = [False] * n
            while heap:
                dv, pred, v = heapq.heappop(heap)
                if visitado[v]:
                    continue
                visitado[v] = True
                pilha.append(v)
                for w, c in zip(sucessores[v], custos[v]):
                    nd = dv + c
                    if dist[w] is None or nd < dist[w] - 1e-12:
                        dist[w] = nd
                        sigma[w] = sigma[v]
                        preds[w] = [v]
                        heapq.heappush(heap, (nd, v, w))
                    elif abs(nd - dist[w]) <= 1e-12 and not visitado[w]:
                        sigma[w] += sigma[v]
                        preds[w].append(v)
        else:
            fila = deque([s])
            while fila:
                v = fila.popleft()
                pilha.append(v)
                for w in sucessores[v]:
                    if dist[w] is None:
                        dist[w] = dist[v] + 1
                        fila.append(w)
                    if dist[w] == dist[v] + 1:
                        sigma[w] += sigma[v]
                        preds[w].append(v)

        delta = [0.0] * n
        while pilha:
            w = pilha.pop()
            for v in preds[w]:
                delta[v] += sigma[v] / sigma[w] * (1.0 + delta[w])
            if w != s:
                cb[w] += delta[w]

    if normalizado and n > 2:
        escala = 1.0 / ((n - 1) * (n - 2))
        cb = [x * escala for x in cb]
    return cb


# ----------------------------------------------------------------------
# Auxiliares
# ----------------------------------------------------------------------
def transposto(g: AbstractGraph) -> AbstractGraph:
    """Grafo com todas as arestas invertidas (mesmos pesos), criado com a
    mesma classe da biblioteca. PageRank no transposto ("PageRank reverso",
    Bar-Yossef e Mashiach, 2008) valoriza quem AGE sobre o trabalho de
    usuários importantes, em vez de quem RECEBE atenção."""
    t = type(g)(g.getVertexCount())
    for v in range(g.getVertexCount()):
        t.setVertexLabel(v, g.getVertexLabel(v))
        t.setVertexWeight(v, g.getVertexWeight(v))
    for u, v, w in g.getEdges():
        t.addEdge(v, u)
        t.setEdgeWeight(v, u, w)
    return t


def forca_saida(g: AbstractGraph) -> list[float]:
    """Soma dos pesos das arestas que saem de cada vértice (volume de ações)."""
    return [sum(g.getEdgeWeight(u, v) for v in g.getSuccessors(u))
            for u in range(g.getVertexCount())]


def forca_entrada(g: AbstractGraph) -> list[float]:
    """Soma dos pesos das arestas que chegam em cada vértice (atenção recebida)."""
    return [sum(g.getEdgeWeight(x, u) for x in g.getPredecessors(u))
            for u in range(g.getVertexCount())]


def componentes_fracas(g: AbstractGraph) -> list[list[int]]:
    """Componentes fracamente conexas (BFS ignorando a direção), da maior
    para a menor."""
    n = g.getVertexCount()
    rotulo = [-1] * n
    comps = []
    for inicio in range(n):
        if rotulo[inicio] != -1:
            continue
        comp, fila = [], deque([inicio])
        rotulo[inicio] = len(comps)
        while fila:
            u = fila.popleft()
            comp.append(u)
            for v in g.getSuccessors(u) + g.getPredecessors(u):
                if rotulo[v] == -1:
                    rotulo[v] = len(comps)
                    fila.append(v)
        comps.append(comp)
    return sorted(comps, key=len, reverse=True)


def reciprocidade(g: AbstractGraph) -> float:
    """Fração das arestas (u,v) para as quais (v,u) também existe."""
    m = g.getEdgeCount()
    if m == 0:
        return 0.0
    rec = sum(1 for u in range(g.getVertexCount()) for v in g.getSuccessors(u)
              if g.hasEdge(v, u))
    return rec / m


def spearman(x: list[float], y: list[float]) -> float:
    """Correlação de postos de Spearman (com empates resolvidos pela média
    dos postos) = correlação de Pearson entre os postos."""
    def postos(vals):
        ordem = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(ordem):
            j = i
            while j + 1 < len(ordem) and vals[ordem[j + 1]] == vals[ordem[i]]:
                j += 1
            media = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[ordem[k]] = media
            i = j + 1
        return r

    rx, ry = postos(x), postos(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx) ** 0.5
    vy = sum((b - my) ** 2 for b in ry) ** 0.5
    return cov / (vx * vy) if vx and vy else 0.0


def top_k(valores: list[float], k: int = 10) -> list[int]:
    """Índices dos k maiores valores (empate desfeito pelo índice)."""
    return sorted(range(len(valores)), key=lambda i: (-valores[i], i))[:k]
