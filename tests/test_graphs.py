"""Testes unitários da biblioteca (Etapa 1).

Rodar a partir da pasta do projeto:
    python -m unittest discover -s tests -v

Os testes de comportamento estão na classe GraphContract e rodam DUAS
vezes: uma para a matriz e outra para a lista. No fim há um teste de
equivalência que aplica as mesmas operações aleatórias nas duas
representações e confere se os resultados são idênticos.
"""

import os
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET

from grafos import (
    DEFAULT_EDGE_WEIGHT,
    DEFAULT_VERTEX_WEIGHT,
    AdjacencyListGraph,
    AdjacencyMatrixGraph,
    EdgeNotFoundError,
    GraphError,
    InvalidVertexError,
    SelfLoopError,
)


class GraphContract:
    """Testes que valem para qualquer representação."""

    GraphClass = None  # definido nas subclasses

    def novo(self, n=4):
        return self.GraphClass(n)

    # ---------------- construção ----------------
    def test_grafo_novo(self):
        g = self.novo(5)
        self.assertEqual(g.getVertexCount(), 5)
        self.assertEqual(g.getEdgeCount(), 0)
        self.assertTrue(g.isEmptyGraph())

    def test_construtor_invalido(self):
        with self.assertRaises(ValueError):
            self.GraphClass(0)
        with self.assertRaises(ValueError):
            self.GraphClass(-3)
        with self.assertRaises(TypeError):
            self.GraphClass(2.5)

    # ---------------- arestas ----------------
    def test_add_e_has_edge(self):
        g = self.novo()
        g.addEdge(0, 1)
        self.assertTrue(g.hasEdge(0, 1))
        self.assertFalse(g.hasEdge(1, 0))  # é direcionado
        self.assertEqual(g.getEdgeCount(), 1)

    def test_add_edge_idempotente(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.setEdgeWeight(0, 1, 7.0)
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeCount(), 1)
        self.assertEqual(g.getEdgeWeight(0, 1), 7.0)  # peso não é resetado

    def test_laco_proibido(self):
        g = self.novo()
        with self.assertRaises(SelfLoopError):
            g.addEdge(2, 2)
        self.assertEqual(g.getEdgeCount(), 0)

    def test_remove_edge(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.addEdge(1, 2)
        g.removeEdge(0, 1)
        self.assertFalse(g.hasEdge(0, 1))
        self.assertEqual(g.getEdgeCount(), 1)

    def test_remove_aresta_inexistente(self):
        g = self.novo()
        with self.assertRaises(EdgeNotFoundError):
            g.removeEdge(0, 1)

    def test_indices_invalidos(self):
        g = self.novo(3)
        for chamada in (
            lambda: g.addEdge(0, 3),
            lambda: g.addEdge(-1, 0),
            lambda: g.hasEdge(5, 0),
            lambda: g.getVertexInDegree(3),
            lambda: g.getVertexOutDegree(-1),
            lambda: g.setVertexWeight(9, 1.0),
            lambda: g.getVertexWeight(3),
            lambda: g.isIncident(0, 1, 7),
            lambda: g.addEdge("0", 1),
        ):
            with self.assertRaises(InvalidVertexError):
                chamada()

    def test_excecoes_herdam_de_grapherror(self):
        g = self.novo()
        with self.assertRaises(GraphError):
            g.addEdge(1, 1)
        with self.assertRaises(GraphError):
            g.getEdgeWeight(0, 1)

    # ---------------- relações ----------------
    def test_sucessor_predecessor(self):
        g = self.novo()
        g.addEdge(0, 1)
        self.assertTrue(g.isSuccessor(0, 1))
        self.assertTrue(g.isPredecessor(0, 1))
        self.assertFalse(g.isSuccessor(1, 0))
        self.assertFalse(g.isPredecessor(1, 0))
        self.assertEqual(g.getSuccessors(0), [1])
        self.assertEqual(g.getPredecessors(1), [0])

    def test_divergente(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.addEdge(0, 2)
        g.addEdge(3, 2)
        self.assertTrue(g.isDivergent(0, 1, 0, 2))
        self.assertFalse(g.isDivergent(0, 1, 3, 2))  # origens diferentes
        self.assertFalse(g.isDivergent(0, 1, 0, 3))  # (0,3) não existe
        self.assertFalse(g.isDivergent(0, 1, 0, 1))  # mesma aresta

    def test_convergente(self):
        g = self.novo()
        g.addEdge(0, 2)
        g.addEdge(1, 2)
        g.addEdge(1, 3)
        self.assertTrue(g.isConvergent(0, 2, 1, 2))
        self.assertFalse(g.isConvergent(0, 2, 1, 3))  # destinos diferentes
        self.assertFalse(g.isConvergent(0, 2, 3, 2))  # (3,2) não existe
        self.assertFalse(g.isConvergent(0, 2, 0, 2))  # mesma aresta

    def test_incidente(self):
        g = self.novo()
        g.addEdge(0, 1)
        self.assertTrue(g.isIncident(0, 1, 0))
        self.assertTrue(g.isIncident(0, 1, 1))
        self.assertFalse(g.isIncident(0, 1, 2))
        self.assertFalse(g.isIncident(1, 0, 0))  # aresta (1,0) não existe

    # ---------------- graus ----------------
    def test_graus(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.addEdge(0, 2)
        g.addEdge(3, 0)
        self.assertEqual(g.getVertexOutDegree(0), 2)
        self.assertEqual(g.getVertexInDegree(0), 1)
        self.assertEqual(g.getVertexInDegree(1), 1)
        self.assertEqual(g.getVertexOutDegree(1), 0)
        g.removeEdge(0, 1)
        self.assertEqual(g.getVertexOutDegree(0), 1)
        self.assertEqual(g.getVertexInDegree(1), 0)

    # ---------------- pesos ----------------
    def test_peso_vertice(self):
        g = self.novo()
        self.assertEqual(g.getVertexWeight(0), DEFAULT_VERTEX_WEIGHT)
        g.setVertexWeight(0, 3.5)
        self.assertEqual(g.getVertexWeight(0), 3.5)

    def test_peso_aresta(self):
        g = self.novo()
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeWeight(0, 1), DEFAULT_EDGE_WEIGHT)
        g.setEdgeWeight(0, 1, 4.25)
        self.assertEqual(g.getEdgeWeight(0, 1), 4.25)

    def test_peso_aresta_inexistente(self):
        g = self.novo()
        with self.assertRaises(EdgeNotFoundError):
            g.getEdgeWeight(0, 1)
        with self.assertRaises(EdgeNotFoundError):
            g.setEdgeWeight(0, 1, 2.0)

    def test_peso_some_ao_remover(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.setEdgeWeight(0, 1, 9.0)
        g.removeEdge(0, 1)
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeWeight(0, 1), DEFAULT_EDGE_WEIGHT)

    # ---------------- propriedades ----------------
    def test_um_vertice(self):
        g = self.GraphClass(1)
        self.assertTrue(g.isConnected())
        self.assertTrue(g.isEmptyGraph())
        self.assertTrue(g.isCompleteGraph())

    def test_conectividade_fraca(self):
        g = self.novo(4)
        self.assertFalse(g.isConnected())
        g.addEdge(0, 1)
        g.addEdge(2, 1)  # 2 só alcança 1, mas sem direção 0-1-2 estão ligados
        self.assertFalse(g.isConnected())  # 3 ainda isolado
        g.addEdge(3, 2)
        self.assertTrue(g.isConnected())
        g.removeEdge(3, 2)
        self.assertFalse(g.isConnected())

    def test_grafo_completo(self):
        n = 4
        g = self.novo(n)
        for u in range(n):
            for v in range(n):
                if u != v:
                    g.addEdge(u, v)
        self.assertTrue(g.isCompleteGraph())
        self.assertEqual(g.getEdgeCount(), n * (n - 1))
        g.removeEdge(2, 1)  # falta só uma direção de um par
        self.assertFalse(g.isCompleteGraph())

    def test_vazio_depois_de_remover_tudo(self):
        g = self.novo()
        g.addEdge(0, 1)
        g.addEdge(1, 0)
        self.assertFalse(g.isEmptyGraph())
        g.removeEdge(0, 1)
        g.removeEdge(1, 0)
        self.assertTrue(g.isEmptyGraph())

    # ---------------- exportação ----------------
    def test_export_gexf(self):
        g = self.novo(3)
        g.setVertexLabel(0, "ana & <bia>")
        g.setVertexWeight(1, 2.0)
        g.addEdge(0, 1)
        g.addEdge(1, 2)
        g.setEdgeWeight(1, 2, 5.0)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "g.gexf")
            g.exportToGEPHI(caminho)
            raiz = ET.parse(caminho).getroot()  # falha se o XML for inválido
        ns = {"g": "http://gexf.net/1.3"}
        grafo = raiz.find("g:graph", ns)
        self.assertEqual(grafo.get("defaultedgetype"), "directed")
        nos = grafo.findall("g:nodes/g:node", ns)
        self.assertEqual(len(nos), 3)
        self.assertEqual(nos[0].get("label"), "ana & <bia>")
        arestas = {
            (e.get("source"), e.get("target")): float(e.get("weight"))
            for e in grafo.findall("g:edges/g:edge", ns)
        }
        self.assertEqual(arestas, {("0", "1"): 1.0, ("1", "2"): 5.0})

    def test_export_com_atributos(self):
        g = self.novo(2)
        g.addEdge(0, 1)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "g.gexf")
            g.exportToGEPHI(caminho, {"pagerank": [0.25, 0.75]})
            with open(caminho, encoding="utf-8") as f:
                texto = f.read()
            ET.parse(caminho)
        self.assertIn('title="pagerank"', texto)
        self.assertIn('<attvalue for="1" value="0.75"/>', texto)
        with self.assertRaises(ValueError):
            g.exportToGEPHI(os.path.join(tempfile.gettempdir(), "x.gexf"), {"x": [1.0]})


class TestAdjacencyMatrixGraph(GraphContract, unittest.TestCase):
    GraphClass = AdjacencyMatrixGraph


class TestAdjacencyListGraph(GraphContract, unittest.TestCase):
    GraphClass = AdjacencyListGraph


class TestEquivalencia(unittest.TestCase):
    """Aplica as mesmas 2000 operações aleatórias nas duas representações
    e confere, a cada passo, que os resultados são iguais."""

    def test_operacoes_aleatorias(self):
        rng = random.Random(42)
        n = 8
        m, l = AdjacencyMatrixGraph(n), AdjacencyListGraph(n)
        for _ in range(2000):
            u, v = rng.randrange(n), rng.randrange(n)
            op = rng.choice(["add", "remove", "peso"])
            resultados = []
            for g in (m, l):
                try:
                    if op == "add":
                        g.addEdge(u, v)
                    elif op == "remove":
                        g.removeEdge(u, v)
                    else:
                        g.setEdgeWeight(u, v, u * 10 + v)
                    resultados.append("ok")
                except GraphError as e:
                    resultados.append(type(e).__name__)
            self.assertEqual(resultados[0], resultados[1])
            self.assertEqual(m.getEdgeCount(), l.getEdgeCount())
            self.assertEqual(m.isConnected(), l.isConnected())
            self.assertEqual(m.isCompleteGraph(), l.isCompleteGraph())
            self.assertEqual(m.isEmptyGraph(), l.isEmptyGraph())
        for x in range(n):
            self.assertEqual(m.getVertexInDegree(x), l.getVertexInDegree(x))
            self.assertEqual(m.getVertexOutDegree(x), l.getVertexOutDegree(x))
            self.assertEqual(m.getSuccessors(x), l.getSuccessors(x))
            self.assertEqual(m.getPredecessors(x), l.getPredecessors(x))
        self.assertEqual(m.getEdges(), l.getEdges())


if __name__ == "__main__":
    unittest.main()
