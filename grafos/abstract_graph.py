"""Classe abstrata com a API comum dos grafos simples e direcionados.

Tudo que NÃO depende de como as arestas são guardadas fica aqui:
- número de vértices, pesos e rótulos dos vértices;
- validação de índices;
- contador de arestas;
- sucessor/predecessor, divergência, convergência, incidência;
- conectividade fraca, grafo vazio, grafo completo;
- exportação para o Gephi (GEXF).

As classes concretas só precisam implementar o que depende da
representação (matriz ou lista): inserir/remover/consultar arestas,
graus, pesos de arestas e listar sucessores/predecessores.

Valores iniciais (decisão documentada):
- peso de vértice: 0.0
- peso de aresta: 1.0 (atribuído quando a aresta é criada)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from xml.sax.saxutils import escape

from .exceptions import EdgeNotFoundError, InvalidVertexError, SelfLoopError

DEFAULT_VERTEX_WEIGHT = 0.0
DEFAULT_EDGE_WEIGHT = 1.0


class AbstractGraph(ABC):
    """API comum para grafos simples e direcionados."""

    def __init__(self, numVertices: int):
        if not isinstance(numVertices, int) or isinstance(numVertices, bool):
            raise TypeError("numVertices deve ser um inteiro")
        if numVertices <= 0:
            raise ValueError("numVertices deve ser maior que zero")
        self._numVertices = numVertices
        self._edgeCount = 0
        self._vertexWeights = [DEFAULT_VERTEX_WEIGHT] * numVertices
        # Rótulos são um extra (não exigido): servem para guardar o login
        # do usuário do GitHub e aparecer com nome no Gephi.
        self._vertexLabels = [str(i) for i in range(numVertices)]

    # ------------------------------------------------------------------
    # Validação (método auxiliar compartilhado)
    # ------------------------------------------------------------------
    def _validateVertex(self, v: int) -> None:
        if not isinstance(v, int) or isinstance(v, bool):
            raise InvalidVertexError(f"Vértice {v!r} não é um inteiro")
        if v < 0 or v >= self._numVertices:
            raise InvalidVertexError(
                f"Vértice {v} fora do intervalo 0..{self._numVertices - 1}"
            )

    def _validateNewEdge(self, u: int, v: int) -> None:
        self._validateVertex(u)
        self._validateVertex(v)
        if u == v:
            raise SelfLoopError(f"Laço ({u}, {u}) não é permitido em grafo simples")

    def _requireEdge(self, u: int, v: int) -> None:
        if not self.hasEdge(u, v):
            raise EdgeNotFoundError(f"A aresta ({u}, {v}) não existe")

    # ------------------------------------------------------------------
    # Contagens
    # ------------------------------------------------------------------
    def getVertexCount(self) -> int:
        return self._numVertices

    def getEdgeCount(self) -> int:
        return self._edgeCount

    # ------------------------------------------------------------------
    # Métodos abstratos (dependem da representação)
    # ------------------------------------------------------------------
    @abstractmethod
    def hasEdge(self, u: int, v: int) -> bool: ...

    @abstractmethod
    def addEdge(self, u: int, v: int) -> None: ...

    @abstractmethod
    def removeEdge(self, u: int, v: int) -> None: ...

    @abstractmethod
    def getVertexInDegree(self, u: int) -> int: ...

    @abstractmethod
    def getVertexOutDegree(self, u: int) -> int: ...

    @abstractmethod
    def setEdgeWeight(self, u: int, v: int, w: float) -> None: ...

    @abstractmethod
    def getEdgeWeight(self, u: int, v: int) -> float: ...

    @abstractmethod
    def getSuccessors(self, u: int) -> list[int]:
        """Lista dos vértices v tais que existe a aresta (u, v)."""

    @abstractmethod
    def getPredecessors(self, u: int) -> list[int]:
        """Lista dos vértices x tais que existe a aresta (x, u)."""

    # ------------------------------------------------------------------
    # Relações entre vértices e arestas
    # ------------------------------------------------------------------
    def isSuccessor(self, u: int, v: int) -> bool:
        """True se v é sucessor de u, ou seja, se existe a aresta (u, v)."""
        return self.hasEdge(u, v)

    def isPredecessor(self, u: int, v: int) -> bool:
        """True se u é predecessor de v, ou seja, se existe a aresta (u, v)."""
        return self.hasEdge(u, v)

    def isDivergent(self, u1: int, v1: int, u2: int, v2: int) -> bool:
        """True se (u1,v1) e (u2,v2) são duas arestas DIFERENTES, existentes
        e com a MESMA ORIGEM (u1 == u2). Se alguma não existir, retorna False."""
        for x in (u1, v1, u2, v2):
            self._validateVertex(x)
        if (u1, v1) == (u2, v2):
            return False
        return u1 == u2 and self.hasEdge(u1, v1) and self.hasEdge(u2, v2)

    def isConvergent(self, u1: int, v1: int, u2: int, v2: int) -> bool:
        """True se (u1,v1) e (u2,v2) são duas arestas DIFERENTES, existentes
        e com o MESMO DESTINO (v1 == v2). Se alguma não existir, retorna False."""
        for x in (u1, v1, u2, v2):
            self._validateVertex(x)
        if (u1, v1) == (u2, v2):
            return False
        return v1 == v2 and self.hasEdge(u1, v1) and self.hasEdge(u2, v2)

    def isIncident(self, u: int, v: int, x: int) -> bool:
        """True se a aresta (u, v) existe e x é uma de suas extremidades."""
        self._validateVertex(x)
        return self.hasEdge(u, v) and (x == u or x == v)

    # ------------------------------------------------------------------
    # Pesos dos vértices
    # ------------------------------------------------------------------
    def setVertexWeight(self, v: int, w: float) -> None:
        self._validateVertex(v)
        self._vertexWeights[v] = float(w)

    def getVertexWeight(self, v: int) -> float:
        self._validateVertex(v)
        return self._vertexWeights[v]

    # Extras (fora da API obrigatória): rótulo do vértice
    def setVertexLabel(self, v: int, label: str) -> None:
        self._validateVertex(v)
        self._vertexLabels[v] = str(label)

    def getVertexLabel(self, v: int) -> str:
        self._validateVertex(v)
        return self._vertexLabels[v]

    def getEdges(self) -> list[tuple[int, int, float]]:
        """Lista de todas as arestas como (origem, destino, peso)."""
        return [
            (u, v, self.getEdgeWeight(u, v))
            for u in range(self._numVertices)
            for v in self.getSuccessors(u)
        ]

    # ------------------------------------------------------------------
    # Propriedades do grafo
    # ------------------------------------------------------------------
    def isConnected(self) -> bool:
        """Conectividade FRACA: ignora a direção das arestas.
        Faz uma busca em largura (BFS) a partir do vértice 0, andando tanto
        para sucessores quanto para predecessores. Se alcançar todos os
        vértices, o grafo é fracamente conexo."""
        visitados = [False] * self._numVertices
        fila = deque([0])
        visitados[0] = True
        alcancados = 1
        while fila:
            atual = fila.popleft()
            for vizinho in self.getSuccessors(atual) + self.getPredecessors(atual):
                if not visitados[vizinho]:
                    visitados[vizinho] = True
                    alcancados += 1
                    fila.append(vizinho)
        return alcancados == self._numVertices

    def isEmptyGraph(self) -> bool:
        """True se o grafo não tem nenhuma aresta."""
        return self._edgeCount == 0

    def isCompleteGraph(self) -> bool:
        """True se existe (u,v) e (v,u) para todo par de vértices distintos.
        Como o grafo é simples, isso equivale a ter n*(n-1) arestas."""
        n = self._numVertices
        return self._edgeCount == n * (n - 1)

    # ------------------------------------------------------------------
    # Exportação
    # ------------------------------------------------------------------
    def exportToGEPHI(self, path: str, atributos: dict | None = None) -> None:
        """Exporta o grafo em GEXF 1.3 (formato nativo do Gephi), mantendo
        direção das arestas, peso das arestas, peso e rótulo dos vértices.

        atributos (opcional, extra): {"nome": [valor por vértice]} para
        exportar métricas (ex.: PageRank) como colunas dos nós no Gephi."""
        atributos = atributos or {}
        for nome, valores in atributos.items():
            if len(valores) != self._numVertices:
                raise ValueError(f"Atributo {nome!r} deve ter um valor por vértice")
        linhas = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<gexf xmlns="http://gexf.net/1.3" version="1.3">',
            '  <graph mode="static" defaultedgetype="directed">',
            '    <attributes class="node">',
            '      <attribute id="0" title="weight" type="double"/>',
        ]
        for k, nome in enumerate(atributos, start=1):
            linhas.append(f'      <attribute id="{k}" title="{escape(nome)}" type="double"/>')
        linhas += ["    </attributes>", "    <nodes>"]
        for v in range(self._numVertices):
            rotulo = escape(self._vertexLabels[v], {'"': "&quot;"})
            linhas.append(f'      <node id="{v}" label="{rotulo}">')
            valores = f'<attvalue for="0" value="{self._vertexWeights[v]}"/>'
            for k, lista in enumerate(atributos.values(), start=1):
                valores += f'<attvalue for="{k}" value="{float(lista[v])}"/>'
            linhas.append(f"        <attvalues>{valores}</attvalues>")
            linhas.append("      </node>")
        linhas.append("    </nodes>")
        linhas.append("    <edges>")
        for i, (u, v, w) in enumerate(self.getEdges()):
            linhas.append(
                f'      <edge id="{i}" source="{u}" target="{v}" weight="{w}"/>'
            )
        linhas += ["    </edges>", "  </graph>", "</gexf>"]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n")

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(vertices={self._numVertices}, "
            f"arestas={self._edgeCount})"
        )
