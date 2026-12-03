"""Grafo com LISTA de adjacência.

Cada vértice u tem dois dicionários:
- _out[u] = {v: peso, ...}  -> arestas que SAEM de u (sucessores);
- _in[u]  = {x: peso, ...}  -> arestas que CHEGAM em u (predecessores).

Guardar também o _in deixa o grau de entrada e a lista de predecessores
rápidos (O(1) e O(grau)), o que ajuda muito nos algoritmos da Etapa 2.
O custo é manter os dois dicionários sempre iguais (feito em todo
add/remove/setEdgeWeight).
"""

from __future__ import annotations

from .abstract_graph import DEFAULT_EDGE_WEIGHT, AbstractGraph


class AdjacencyListGraph(AbstractGraph):

    def __init__(self, numVertices: int):
        super().__init__(numVertices)
        self._out: list[dict[int, float]] = [{} for _ in range(numVertices)]
        self._in: list[dict[int, float]] = [{} for _ in range(numVertices)]

    def hasEdge(self, u: int, v: int) -> bool:
        self._validateVertex(u)
        self._validateVertex(v)
        return v in self._out[u]

    def addEdge(self, u: int, v: int) -> None:
        self._validateNewEdge(u, v)
        if v not in self._out[u]:  # idempotente: só cria se não existir
            self._out[u][v] = DEFAULT_EDGE_WEIGHT
            self._in[v][u] = DEFAULT_EDGE_WEIGHT
            self._edgeCount += 1

    def removeEdge(self, u: int, v: int) -> None:
        self._requireEdge(u, v)
        del self._out[u][v]
        del self._in[v][u]
        self._edgeCount -= 1

    def getVertexInDegree(self, u: int) -> int:
        self._validateVertex(u)
        return len(self._in[u])

    def getVertexOutDegree(self, u: int) -> int:
        self._validateVertex(u)
        return len(self._out[u])

    def setEdgeWeight(self, u: int, v: int, w: float) -> None:
        self._requireEdge(u, v)
        self._out[u][v] = float(w)
        self._in[v][u] = float(w)

    def getEdgeWeight(self, u: int, v: int) -> float:
        self._requireEdge(u, v)
        return self._out[u][v]

    def getSuccessors(self, u: int) -> list[int]:
        self._validateVertex(u)
        return sorted(self._out[u])

    def getPredecessors(self, u: int) -> list[int]:
        self._validateVertex(u)
        return sorted(self._in[u])
