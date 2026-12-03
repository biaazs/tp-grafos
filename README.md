# Trabalho Prático – Teoria de Grafos e Computabilidade (PUC Minas, 2026/2)

**Aluna:** Beatriz Azevedo dos Santos
**Professor:** Gabriel Fonseca

Biblioteca própria de grafos simples e direcionados (Etapa 1) e análise da
rede de colaboração de um repositório do GitHub (Etapa 2).
Nenhuma biblioteca pronta de grafos (NetworkX etc.) é usada.

## Requisitos
- Python 3.9 ou superior
- Etapa 1 não precisa instalar nada (só biblioteca padrão)

## Estrutura
```
grafos/
  exceptions.py              # exceções da biblioteca
  abstract_graph.py          # AbstractGraph: API comum e código compartilhado
  adjacency_matrix_graph.py  # AdjacencyMatrixGraph: matriz de adjacência
  adjacency_list_graph.py    # AdjacencyListGraph: lista (dicionários) de adjacência
tests/
  test_graphs.py             # testes unitários
demo_etapa1.py               # demonstração de toda a API
exports/                     # arquivos .gexf gerados para o Gephi
```

## Como executar (Etapa 1)
Na pasta do projeto:
```
python demo_etapa1.py
python -m unittest discover -s tests -v
```
A demonstração gera os arquivos `exports/demo_*.gexf`, que podem ser abertos no Gephi.

## Decisões de implementação
- **Peso inicial dos vértices:** `0.0`. **Peso inicial das arestas:** `1.0` (dado quando a aresta é criada).
- **`addEdge` idempotente:** se a aresta já existe, nada muda (nem o peso).
- **Laços** `(u,u)` lançam `SelfLoopError`.
- **Índices inválidos** (fora de `0..n-1` ou não inteiros) lançam `InvalidVertexError`.
- **Operações sobre aresta inexistente** (`removeEdge`, `getEdgeWeight`, `setEdgeWeight`) lançam `EdgeNotFoundError`.
- Todas as exceções herdam de `GraphError`.
- **`isDivergent` / `isConvergent`:** retornam `True` só para duas arestas *diferentes* e *existentes* com mesma origem / mesmo destino; se alguma não existir, retornam `False`.
- **`isIncident(u,v,x)`:** `True` se a aresta `(u,v)` existe e `x` é `u` ou `v`.
- **`isConnected`:** conectividade fraca, por busca em largura (BFS) ignorando a direção.
- **`isCompleteGraph`:** como o grafo é simples, equivale a ter `n·(n−1)` arestas. Grafo de 1 vértice é considerado completo e conexo.
- **Exportação:** formato GEXF 1.3 (nativo do Gephi), com arestas direcionadas, peso das arestas e peso/rótulo dos vértices.
- **Matriz:** célula `None` = sem aresta; número = peso da aresta.
- **Lista:** cada vértice guarda um dicionário de sucessores e um de predecessores (`{vizinho: peso}`), o que deixa grau de entrada e predecessores rápidos.
- **Extras (fora da API obrigatória):** `getSuccessors`, `getPredecessors`, `getEdges`, `setVertexLabel`/`getVertexLabel` (usados na Etapa 2).
- Os nomes dos métodos seguem exatamente o enunciado (camelCase), como pedido.
