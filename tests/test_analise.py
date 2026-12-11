"""Testes da modelagem (construção dos grafos) e dos algoritmos.

Os valores esperados dos algoritmos foram calculados à mão em grafos
pequenos (ver comentários em cada teste).
"""

import os
import unittest

from analise.algoritmos import (
    betweenness,
    componentes_fracas,
    forca_entrada,
    forca_saida,
    pagerank,
    reciprocidade,
    spearman,
    top_k,
    transposto,
)
from analise.construcao import (
    PESOS,
    carregar_dataset,
    construir_modelo,
    extrair_interacoes,
)
from grafos import AdjacencyListGraph, AdjacencyMatrixGraph


def item(n, autor, is_pr=False, state="open", closed_by=None, merged_by=None, bot=False):
    return {
        "number": n, "is_pr": is_pr, "author": autor, "author_is_bot": bot,
        "state": state, "closed_by": closed_by, "closed_by_is_bot": False,
        "merged": merged_by is not None, "merged_by": merged_by, "merged_by_is_bot": False,
    }


def comentario(i, autor, n, bot=False):
    return {"id": i, "kind": "issue_comment", "item_number": n, "author": autor,
            "author_is_bot": bot}


def revisao(i, autor, n):
    return {"id": i, "pr_number": n, "author": autor, "author_is_bot": False,
            "state": "APPROVED"}


DATASET = {
    "items": [
        item(1, "ana", state="closed", closed_by="bia"),       # bia fecha issue de ana
        item(2, "carlos", is_pr=True, state="closed", merged_by="bia"),  # bia faz merge
        item(3, "dependabot[bot]", is_pr=True, bot=True),
        item(4, "ana", state="closed", closed_by="ana"),       # fechou a própria: descarta
    ],
    "comments": [
        comentario(10, "bia", 1),          # bia -> ana (2)
        comentario(11, "bia", 1),          # bia -> ana (+2 = 4)
        comentario(12, "ana", 1),          # ana na própria issue: descarta
        comentario(13, "carlos", 3),       # item de bot: descarta
        comentario(14, "github-actions[bot]", 2, bot=True),  # bot: descarta
        comentario(15, "ghost", 2),        # conta excluída: descarta
        comentario(16, "ana", 2),          # ana -> carlos (2)
    ],
    "reviews": [revisao(20, "bia", 2)],    # bia -> carlos (4)
}


class TestModelagem(unittest.TestCase):

    def test_interacoes_e_descartes(self):
        inter, abertos, desc = extrair_interacoes(DATASET)
        tipos = sorted((i.origem, i.destino, i.tipo) for i in inter)
        self.assertEqual(tipos, [
            ("ana", "carlos", "comentario"),
            ("bia", "ana", "comentario"), ("bia", "ana", "comentario"),
            ("bia", "ana", "fechamento"),
            ("bia", "carlos", "merge"), ("bia", "carlos", "revisao"),
        ])
        self.assertEqual(desc, {"consigo_mesmo": 2, "bot": 2, "conta_excluida": 1})
        self.assertEqual(abertos, {"ana": 2, "carlos": 1})  # bot não conta

    def test_conta_automatizada(self):
        ds = {"items": [item(1, "meeseeksmachine", is_pr=True, state="closed", merged_by="bia")],
              "comments": [comentario(1, "bia", 1)], "reviews": [revisao(2, "bia", 1)]}
        inter, abertos, desc = extrair_interacoes(ds)
        self.assertEqual(inter, [])
        self.assertEqual(abertos, {})
        self.assertEqual(desc["bot"], 3)

    def test_grafos_e_pesos(self):
        m = construir_modelo(DATASET)
        self.assertEqual(m.usuarios, ["ana", "bia", "carlos"])
        a, b, c = 0, 1, 2
        disc, ger, rev, cons = (m.grafos[k] for k in
                                ("discussoes", "gerenciamento", "revisao", "consolidado"))
        # mesmo conjunto de vértices (índices consistentes) nos 4 grafos
        for g in (disc, ger, rev, cons):
            self.assertEqual(g.getVertexCount(), 3)
            self.assertEqual(g.getVertexLabel(b), "bia")
        self.assertEqual(disc.getEdgeWeight(b, a), 2 * PESOS["comentario"])
        self.assertEqual(disc.getEdgeWeight(a, c), PESOS["comentario"])
        self.assertEqual(ger.getEdgeWeight(b, a), PESOS["fechamento"])
        self.assertEqual(ger.getEdgeCount(), 1)
        self.assertEqual(rev.getEdgeWeight(b, c), PESOS["revisao"] + PESOS["merge"])
        # consolidado = soma das redes
        self.assertEqual(cons.getEdgeWeight(b, a), 4 + 3)
        self.assertEqual(cons.getEdgeWeight(b, c), 9)
        self.assertEqual(cons.getEdgeCount(), 3)
        self.assertEqual(m.contagens["consolidado"][(b, a)], 3)  # 2 comentários + 1 fechamento
        # peso do vértice = issues/PRs abertos
        self.assertEqual(cons.getVertexWeight(a), 2.0)
        self.assertEqual(cons.getVertexWeight(b), 0.0)

    def test_nao_ponderado(self):
        m = construir_modelo(DATASET, ponderado=False)
        self.assertEqual(m.grafos["consolidado"].getEdgeWeight(1, 0), 1.0)
        self.assertEqual(m.grafos["consolidado"].getEdgeCount(), 3)

    def test_matriz_igual_lista_no_dataset_real(self):
        caminho = os.path.join("data", "dataset.json")
        if not os.path.exists(caminho):
            self.skipTest("data/dataset.json não encontrado")
        ds = carregar_dataset(caminho)
        ml = construir_modelo(ds, AdjacencyListGraph)
        mm = construir_modelo(ds, AdjacencyMatrixGraph)
        for nome in ml.grafos:
            gl, gm = ml.grafos[nome], mm.grafos[nome]
            self.assertEqual(gl.getEdges(), gm.getEdges())
            pl, pm = pagerank(gl), pagerank(gm)
            self.assertTrue(all(abs(x - y) < 1e-12 for x, y in zip(pl, pm)))


def grafo(n, arestas):
    g = AdjacencyListGraph(n)
    for a in arestas:
        u, v = a[0], a[1]
        g.addEdge(u, v)
        if len(a) == 3:
            g.setEdgeWeight(u, v, a[2])
    return g


class TestPageRank(unittest.TestCase):

    def test_ciclo_uniforme(self):
        pr = pagerank(grafo(3, [(0, 1), (1, 2), (2, 0)]))
        for x in pr:
            self.assertAlmostEqual(x, 1 / 3, places=9)

    def test_soma_um_e_estrela(self):
        pr = pagerank(grafo(5, [(1, 0), (2, 0), (3, 0), (4, 0)]))
        self.assertAlmostEqual(sum(pr), 1.0, places=9)
        self.assertEqual(top_k(pr, 1), [0])

    def test_dangling_calculado_a_mao(self):
        # 0 -> 1, vértice 1 sem saída. Resolvendo o sistema com d = 0.85:
        # PR0 = 0.075 + 0.425*PR1 e PR0 + PR1 = 1  =>  PR0 = 0.5/1.425
        pr = pagerank(grafo(2, [(0, 1)]))
        self.assertAlmostEqual(pr[0], 0.5 / 1.425, places=9)
        self.assertAlmostEqual(pr[1], 1 - 0.5 / 1.425, places=9)

    def test_peso_muda_resultado(self):
        g = grafo(3, [(0, 1, 3.0), (0, 2, 1.0), (1, 0), (2, 0)])
        pond, sem = pagerank(g), pagerank(g, ponderado=False)
        self.assertGreater(pond[1], pond[2])        # 1 recebe mais peso de 0
        self.assertAlmostEqual(sem[1], sem[2], places=9)

    def test_sem_arestas(self):
        pr = pagerank(AdjacencyListGraph(4))
        for x in pr:
            self.assertAlmostEqual(x, 0.25, places=9)


class TestBetweenness(unittest.TestCase):

    def test_caminho(self):
        # 0 -> 1 -> 2 -> 3. Vértice 1 está nos caminhos 0->2 e 0->3 (2);
        # vértice 2 está em 0->3 e 1->3 (2). Normalizado: /(3*2).
        g = grafo(4, [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(betweenness(g, normalizado=False), [0, 2, 2, 0])
        self.assertAlmostEqual(betweenness(g)[1], 2 / 6)

    def test_dois_caminhos_iguais(self):
        # losango 0->1->3 e 0->2->3: cada um intermedeia metade
        g = grafo(4, [(0, 1), (0, 2), (1, 3), (2, 3)])
        self.assertEqual(betweenness(g, normalizado=False), [0, 0.5, 0.5, 0])

    def test_peso_muda_caminho(self):
        # Sem peso, 0->2 direto é mais curto (1 passo) e 1 não intermedeia.
        # Com peso, 0->1 e 1->2 são fortes (custo 1/4 + 1/4 = 0.5) e o
        # direto é fraco (custo 1/1 = 1): o caminho mínimo passa por 1.
        g = grafo(3, [(0, 1, 4.0), (1, 2, 4.0), (0, 2, 1.0)])
        self.assertEqual(betweenness(g, ponderado=False, normalizado=False)[1], 0)
        self.assertEqual(betweenness(g, ponderado=True, normalizado=False)[1], 1)

    def test_estrela_bidirecional(self):
        # centro 0 ligado a 1,2,3 nos dois sentidos: 0 intermedeia todos os
        # 3*2 = 6 pares ordenados de folhas => normalizado = 6/(3*2) = 1
        g = grafo(4, [(0, i) for i in (1, 2, 3)] + [(i, 0) for i in (1, 2, 3)])
        self.assertAlmostEqual(betweenness(g)[0], 1.0)


class TestAuxiliares(unittest.TestCase):

    def test_forcas(self):
        g = grafo(3, [(0, 1, 2.0), (0, 2, 3.0), (2, 1, 4.0)])
        self.assertEqual(forca_saida(g), [5.0, 0.0, 4.0])
        self.assertEqual(forca_entrada(g), [0.0, 6.0, 3.0])

    def test_componentes(self):
        g = grafo(6, [(0, 1), (2, 1), (3, 4)])
        self.assertEqual([len(c) for c in componentes_fracas(g)], [3, 2, 1])

    def test_reciprocidade(self):
        self.assertEqual(reciprocidade(grafo(3, [(0, 1), (1, 0), (1, 2)])), 2 / 3)

    def test_transposto(self):
        g = grafo(3, [(0, 1, 2.0), (1, 2, 5.0)])
        t = transposto(g)
        self.assertEqual(sorted(t.getEdges()), [(1, 0, 2.0), (2, 1, 5.0)])
        self.assertIsInstance(t, AdjacencyListGraph)

    def test_spearman(self):
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertAlmostEqual(spearman([1, 2, 2, 3], [1, 2, 2, 3]), 1.0)


if __name__ == "__main__":
    unittest.main()
