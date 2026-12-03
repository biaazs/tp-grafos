"""Grafo com MATRIZ de adjacência.

A matriz tem tamanho n x n. A célula [u][v] guarda:
- None  -> não existe aresta de u para v;
- float -> existe a aresta (u, v) e esse número é o peso dela.

Assim a própria matriz guarda os pesos, como o enunciado pede.
Consultar uma aresta é O(1); calcular grau ou listar vizinhos é O(n).
"""

from __future__ import annotations

from .abstract_graph import DEFAULT_EDGE_WEIGHT, AbstractGraph


class AdjacencyMatrixGraph(AbstractGraph):

    def __init__(self, numVertices: int):
        super().__init__(numVertices)
        self._matrix: list[list[float | None]] = [
            [None] * numVertices for _ in range(numVertices)
        ]

    def hasEdge(self, u: int, v: int) -> bool:
        self._validateVertex(u)
        self._validateVertex(v)
        return self._matrix[u][v] is not None

    def addEdge(self, u: int, v: int) -> None:
        self._validateNewEdge(u, v)
        if self._matrix[u][v] is None:  # idempotente: só cria se não existir
            self._matrix[u][v] = DEFAULT_EDGE_WEIGHT
            self._edgeCount += 1

    def removeEdge(self, u: int, v: int) -> None:
        self._requireEdge(u, v)
        self._matrix[u][v] = None
        self._edgeCount -= 1

    def getVertexInDegree(self, u: int) -> int:
        self._validateVertex(u)
        # conta quantas linhas têm algo na coluna u
        return sum(1 for x in range(self._numVertices) if self._matrix[x][u] is not None)

    def getVertexOutDegree(self, u: int) -> int:
        self._validateVertex(u)
        # conta quantas células preenchidas existem na linha u
        return sum(1 for peso in self._matrix[u] if peso is not None)

    def setEdgeWeight(self, u: int, v: int, w: float) -> None:
        self._requireEdge(u, v)
        self._matrix[u][v] = float(w)

    def getEdgeWeight(self, u: int, v: int) -> float:
        self._requireEdge(u, v)
        return self._matrix[u][v]

    def getSuccessors(self, u: int) -> list[int]:
        self._validateVertex(u)
        return [v for v, peso in enumerate(self._matrix[u]) if peso is not None]

    def getPredecessors(self, u: int) -> list[int]:
        self._validateVertex(u)
        return [x for x in range(self._numVertices) if self._matrix[x][u] is not None]
