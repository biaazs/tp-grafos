"""Programa de demonstração da Etapa 1.

Mostra TODAS as operações da API nas DUAS representações.
Rodar a partir da pasta do projeto:
    python demo_etapa1.py
"""

import os

from grafos import AdjacencyListGraph, AdjacencyMatrixGraph, GraphError

PASTA_SAIDA = "exports"


def titulo(texto):
    print("\n" + "=" * 60)
    print(texto)
    print("=" * 60)


def demonstrar(GraphClass):
    titulo(f"Demonstração: {GraphClass.__name__}")

    # 1. Criação
    g = GraphClass(5)
    print(f"Grafo criado com {g.getVertexCount()} vértices (0 a 4)")
    print(f"Arestas: {g.getEdgeCount()} | vazio? {g.isEmptyGraph()}")

    # 2. Inserção de arestas
    for u, v in [(0, 1), (0, 2), (1, 2), (3, 2), (2, 4)]:
        g.addEdge(u, v)
        print(f"addEdge({u}, {v})")
    g.addEdge(0, 1)
    print(f"addEdge(0, 1) de novo -> continua com {g.getEdgeCount()} arestas (idempotente)")

    # 3. Consultas
    print(f"\nhasEdge(0, 1) = {g.hasEdge(0, 1)} | hasEdge(1, 0) = {g.hasEdge(1, 0)}")
    print(f"isSuccessor(0, 1) = {g.isSuccessor(0, 1)}   (1 é sucessor de 0?)")
    print(f"isPredecessor(0, 1) = {g.isPredecessor(0, 1)} (0 é predecessor de 1?)")
    print(f"isDivergent(0,1, 0,2) = {g.isDivergent(0, 1, 0, 2)}  (mesma origem 0)")
    print(f"isConvergent(1,2, 3,2) = {g.isConvergent(1, 2, 3, 2)} (mesmo destino 2)")
    print(f"isIncident(2, 4, 4) = {g.isIncident(2, 4, 4)} | isIncident(2, 4, 0) = {g.isIncident(2, 4, 0)}")

    # 4. Graus
    print()
    for v in range(g.getVertexCount()):
        print(f"Vértice {v}: grau de entrada = {g.getVertexInDegree(v)}, "
              f"grau de saída = {g.getVertexOutDegree(v)}")

    # 5. Pesos
    g.setVertexWeight(0, 10.0)
    g.setEdgeWeight(0, 1, 2.5)
    print(f"\nPeso do vértice 0 = {g.getVertexWeight(0)} | vértice 1 (padrão) = {g.getVertexWeight(1)}")
    print(f"Peso da aresta (0,1) = {g.getEdgeWeight(0, 1)} | (0,2) (padrão) = {g.getEdgeWeight(0, 2)}")

    # 6. Propriedades
    print(f"\nConexo (fraco)? {g.isConnected()} | vazio? {g.isEmptyGraph()} | completo? {g.isCompleteGraph()}")

    # 7. Remoção
    g.removeEdge(2, 4)
    print(f"removeEdge(2, 4) -> arestas = {g.getEdgeCount()} | conexo? {g.isConnected()} (vértice 4 isolado)")

    # 8. Exceções
    print("\nTratamento de erros:")
    for descricao, acao in [
        ("addEdge(1, 1) - laço", lambda: g.addEdge(1, 1)),
        ("addEdge(0, 9) - vértice inválido", lambda: g.addEdge(0, 9)),
        ("getEdgeWeight(4, 0) - aresta inexistente", lambda: g.getEdgeWeight(4, 0)),
        ("removeEdge(4, 0) - aresta inexistente", lambda: g.removeEdge(4, 0)),
    ]:
        try:
            acao()
        except GraphError as e:
            print(f"  {descricao}: {type(e).__name__} -> {e}")

    # 9. Grafo completo
    k = GraphClass(3)
    for u in range(3):
        for v in range(3):
            if u != v:
                k.addEdge(u, v)
    print(f"\nGrafo com 3 vértices e todas as 6 arestas: completo? {k.isCompleteGraph()}")

    # 10. Exportação
    os.makedirs(PASTA_SAIDA, exist_ok=True)
    caminho = os.path.join(PASTA_SAIDA, f"demo_{GraphClass.__name__}.gexf")
    g.exportToGEPHI(caminho)
    print(f"Exportado para o Gephi: {caminho}")


if __name__ == "__main__":
    demonstrar(AdjacencyMatrixGraph)
    demonstrar(AdjacencyListGraph)
