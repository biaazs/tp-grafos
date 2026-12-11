# Trabalho Prático – Teoria de Grafos e Computabilidade (PUC Minas, 2026/2)

**Aluna:** Beatriz Azevedo dos Santos (trabalho individual)  
**Professor:** Gabriel Fonseca

Biblioteca própria de grafos simples e direcionados (**Etapa 1**) e análise da
rede de colaboração do repositório **matplotlib/matplotlib** no GitHub, de
01/06/2026 a 30/11/2026 (**Etapa 2**), com **PageRank** e **centralidade de
intermediação (Brandes)** implementados do zero.

> Nenhuma biblioteca pronta de grafos (NetworkX, JGraphT etc.) é usada. Todos os
> grafos da Etapa 2 são instâncias das classes da Etapa 1, e os algoritmos usam
> apenas a API da biblioteca. `matplotlib` e `numpy` servem **somente** para
> desenhar as figuras do relatório.

---

## 1. Instalação

- Python 3.9 ou superior.
- Biblioteca, testes, coleta e aplicação de terminal: **nenhuma dependência externa**.
- Apenas para gerar as figuras (`gerar_resultados.py`):
  ```
  pip install -r requirements.txt
  ```

No Windows, se `python` não for reconhecido, use `py` no lugar.

## 2. Estrutura

```
grafos/                      # ETAPA 1 – biblioteca
  abstract_graph.py          # AbstractGraph: API comum e código compartilhado
  adjacency_matrix_graph.py  # AdjacencyMatrixGraph (matriz de adjacência)
  adjacency_list_graph.py    # AdjacencyListGraph (dicionários de adjacência)
  exceptions.py              # GraphError, InvalidVertexError, SelfLoopError, EdgeNotFoundError
demo_etapa1.py               # demonstração de toda a API nas duas representações

coleta/                      # ETAPA 2 – coleta
  github_client.py           # API REST: token, paginação, limites, erros, cache
  parser.py                  # transforma respostas da API em registros
coletar.py                   # script de coleta -> data/dataset.json

analise/                     # ETAPA 2 – modelagem e algoritmos
  construcao.py              # regras de modelagem e construção dos 4 grafos
  algoritmos.py              # PageRank, intermediação (Brandes) e métricas auxiliares
  resultados.py              # cálculo das métricas, tabelas e exportação
app.py                       # aplicação de demonstração (menu no terminal)
gerar_resultados.py          # gera todos os resultados e figuras de uma vez

tests/                       # 79 testes unitários
  test_graphs.py             # biblioteca (as duas representações + equivalência)
  test_coleta.py             # interpretação/transformação dos dados da API
  test_analise.py            # modelagem e algoritmos (casos calculados à mão)

data/dataset.json            # dados coletados (permite reproduzir sem nova coleta)
resultados/                  # resumo.json e ranking_<rede>.csv
exports/                     # grafos em GEXF para o Gephi
relatorio/                   # relatório em LaTeX (modelo SBC), figuras e PDF
```

## 3. Como executar

Todos os comandos são rodados na pasta do projeto.

### Etapa 1
```
python demo_etapa1.py                    # demonstração (gera exports/demo_*.gexf)
python -m unittest discover -s tests -v  # todos os testes (79)
```

### Etapa 2 – reprodução SEM nova coleta (recomendado)
Os dados já estão em `data/dataset.json`.
```
python app.py               # menu interativo
python gerar_resultados.py  # gera resultados/, exports/ e relatorio/figuras/
```

Menu do `app.py`: (1) carregar dados e construir os grafos; (2) número de
vértices e arestas; (3) ranking por PageRank; (4) ranking por PageRank reverso;
(5) ranking por intermediação; (6) comparação com/sem pesos; (7) consulta de um
usuário; (8) exportação para o Gephi.

### Etapa 2 – nova coleta (opcional)
1. Crie um token em github.com/settings/tokens (classic, sem nenhuma permissão marcada).
2. Salve o token em um arquivo `token.txt` na pasta do projeto (ele **não** vai para o GitHub).
3. Rode `python coletar.py` (padrão: `matplotlib/matplotlib`, 2026-06-01 a 2026-11-30).
   Outro repositório/período: `python coletar.py --repo dono/nome --inicio AAAA-MM-DD --fim AAAA-MM-DD`.

As respostas da API ficam em cache em `data/raw/`: se a coleta for interrompida,
basta rodar de novo que ela continua de onde parou. A coleta original levou cerca
de 15 minutos (1.463 requisições).

### Abrir no Gephi
`File > Open` em `exports/consolidado.gexf` (ou discussoes, gerenciamento,
revisao). Os nós trazem `weight` (issues/PRs abertos), `pagerank`,
`pagerank_reverso` e `betweenness`, que podem ser usados em
`Appearance > Nodes > Size/Color > Ranking`.

## 4. Decisões de implementação – Etapa 1
- **Peso inicial:** vértice `0.0`; aresta `1.0` (atribuído na criação).
- **`addEdge` idempotente:** se a aresta existe, nada muda (nem o peso).
- **Exceções** (todas herdam de `GraphError`): laço → `SelfLoopError`; índice
  inválido ou não inteiro → `InvalidVertexError`; operação sobre aresta
  inexistente (`removeEdge`, `getEdgeWeight`, `setEdgeWeight`) → `EdgeNotFoundError`.
- **`isDivergent` / `isConvergent`:** `True` só para duas arestas *diferentes* e
  *existentes* com mesma origem / mesmo destino; se alguma não existir, `False`.
- **`isIncident(u,v,x)`:** `True` se `(u,v)` existe e `x` é `u` ou `v`.
- **`isConnected`:** conectividade fraca (BFS ignorando a direção).
- **`isCompleteGraph`:** equivale a `n·(n−1)` arestas (grafo simples). Grafo de 1
  vértice é considerado completo e conexo.
- **Exportação:** GEXF 1.3 (formato nativo do Gephi), com direção, pesos de
  arestas e vértices, rótulos e atributos extras opcionais.
- **Matriz:** célula `None` = sem aresta; número = peso.
- **Lista:** dicionários de sucessores e de predecessores `{vizinho: peso}`.
- **Extras:** `getSuccessors`, `getPredecessors`, `getEdges`, `setVertexLabel`/`getVertexLabel`.
- Nomes dos métodos em camelCase, exatamente como no enunciado.

## 5. Decisões de modelagem – Etapa 2
**Vértice:** usuário humano. **Aresta (u, v):** u agiu sobre um item criado por v.

| Interação | Aresta | Peso | Rede |
|---|---|---|---|
| Comentário (conversa ou linha de código) | comentarista → autor do item | 2 | Discussões |
| Fechar issue de outro usuário | quem fechou → autor da issue | 3 | Gerenciamento |
| Revisão/aprovação de PR | revisor → autor do PR | 4 | Revisão |
| Merge de PR de outro usuário | quem integrou → autor do PR | 5 | Revisão |

- Pesos **acumulam** no mesmo par ordenado; o **consolidado** soma as três redes.
- **Abertura** de issues/PRs vira **peso do vértice** (nº de itens abertos).
- **Escopo:** issues e PRs criados no período e todas as interações neles até 30/11/2026.
- **Consigo mesmo:** descartado (1.298 casos).
- **Bots:** `type == "Bot"` ou login terminado em `[bot]`, além da lista manual
  `CONTAS_AUTOMATIZADAS` (`meeseeksmachine`, robô de backport). 596 interações descartadas.
- **Contas excluídas (`ghost`):** descartadas (nenhuma no período).
- **Vários participantes:** cada comentário liga o autor do comentário só ao autor do item.
- **Contagem dupla:** comentários e revisões deduplicados pelo id da API.
- **Índices:** os 313 usuários recebem o mesmo índice (ordem alfabética) nos quatro grafos.

## 6. Algoritmos
- **PageRank** (Brin e Page, 1998): método das potências, d = 0,85, ponderado
  por `w(u,v)/força_de_saída(u)`, com tratamento de vértices sem saída. Também é
  calculado no grafo **transposto** (PageRank reverso).
- **Intermediação** (Freeman, 1977) pelo **algoritmo de Brandes** (2001): BFS sem
  pesos; Dijkstra com custo `1/peso` na versão ponderada; normalização por (n−1)(n−2).
- Validados com casos calculados à mão (`tests/test_analise.py`).

## 7. Relatório
`relatorio/relatorio.tex` usa o modelo oficial da SBC (`sbc-template.sty` e
`sbc.bst`, disponíveis no template do Overleaf indicado no enunciado). Compilar:
`pdflatex relatorio`, `bibtex relatorio`, `pdflatex relatorio` (duas vezes).
