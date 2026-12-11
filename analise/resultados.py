"""Calcula todas as métricas e salva tabelas, resumo e exportações do Gephi.

Usado tanto pela aplicação de terminal (app.py) quanto por
gerar_resultados.py (que também desenha as figuras do relatório).
"""

from __future__ import annotations

import csv
import json
import os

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
from analise.construcao import NOMES_REDES, Modelo, construir_modelo

PASTA_RESULTADOS = "resultados"
PASTA_EXPORTS = "exports"


def metricas_rede(g) -> dict:
    """Métricas estruturais básicas de um grafo (só vértices ativos)."""
    n = g.getVertexCount()
    ativos = [v for v in range(n)
              if g.getVertexInDegree(v) + g.getVertexOutDegree(v) > 0]
    na = len(ativos)
    comps = [c for c in componentes_fracas(g) if len(c) > 1]
    m = g.getEdgeCount()
    return {
        "vertices_ativos": na,
        "arestas": m,
        "peso_total": sum(w for _, _, w in g.getEdges()),
        "densidade": m / (na * (na - 1)) if na > 1 else 0.0,
        "componentes": len(comps),
        "maior_componente": len(comps[0]) if comps else 0,
        "reciprocidade": reciprocidade(g),
        "conexo": g.isConnected(),
    }


def calcular(modelo: Modelo, modelo_sem_peso: Modelo) -> dict:
    """Roda os dois algoritmos (com e sem peso) em todas as redes."""
    res = {}
    for nome, g in modelo.grafos.items():
        gs = modelo_sem_peso.grafos[nome]
        res[nome] = {
            "metricas": metricas_rede(g),
            "pagerank": pagerank(g),
            "pagerank_sem_peso": pagerank(gs, ponderado=False),
            "pagerank_reverso": pagerank(transposto(g)),
            "betweenness": betweenness(g),
            "betweenness_sem_peso": betweenness(gs, ponderado=False),
            "forca_saida": forca_saida(g),
            "forca_entrada": forca_entrada(g),
        }
    return res


def _posicoes(valores):
    ordem = top_k(valores, len(valores))
    pos = [0] * len(valores)
    for p, i in enumerate(ordem, 1):
        pos[i] = p
    return pos


def resumo(modelo: Modelo, res: dict) -> dict:
    """Correlações e comparações usadas na discussão do relatório."""
    saida = {"usuarios": len(modelo.usuarios), "interacoes": len(modelo.interacoes),
             "descartes": modelo.descartes, "redes": {}}
    tipos = {}
    for it in modelo.interacoes:
        tipos[it.tipo] = tipos.get(it.tipo, 0) + 1
    saida["interacoes_por_tipo"] = tipos
    for nome, r in res.items():
        g = modelo.grafos[nome]
        ativos = [v for v in range(g.getVertexCount())
                  if g.getVertexInDegree(v) + g.getVertexOutDegree(v) > 0]

        def sp(a, b):
            return spearman([r[a][i] for i in ativos], [r[b][i] for i in ativos])

        volume = [r["forca_saida"][i] + r["forca_entrada"][i] for i in range(len(r["pagerank"]))]
        r["volume"] = volume
        t = lambda k: set(top_k(r[k], 10))
        saida["redes"][nome] = {
            **r["metricas"],
            "spearman_pagerank_x_forca_entrada": sp("pagerank", "forca_entrada"),
            "spearman_pagerank_x_forca_saida": sp("pagerank", "forca_saida"),
            "spearman_pagerank_reverso_x_forca_saida": sp("pagerank_reverso", "forca_saida"),
            "spearman_betweenness_x_volume": sp("betweenness", "volume"),
            "spearman_pagerank_com_x_sem_peso": sp("pagerank", "pagerank_sem_peso"),
            "spearman_betweenness_com_x_sem_peso": sp("betweenness", "betweenness_sem_peso"),
            "top10_pagerank_comum_com_sem_peso": len(t("pagerank") & t("pagerank_sem_peso")),
            "top10_betweenness_comum_com_sem_peso": len(t("betweenness") & t("betweenness_sem_peso")),
            "top10_volume_comum_betweenness": len(t("volume") & t("betweenness")),
            "vertices_com_betweenness_positiva": sum(1 for x in r["betweenness"] if x > 0),
            "top10_pagerank": [modelo.usuarios[i] for i in top_k(r["pagerank"])],
            "top10_pagerank_reverso": [modelo.usuarios[i] for i in top_k(r["pagerank_reverso"])],
            "top10_betweenness": [modelo.usuarios[i] for i in top_k(r["betweenness"])
                                  if r["betweenness"][i] > 0],
            "usuarios_sem_saida": sum(1 for i in ativos if g.getVertexOutDegree(i) == 0),
            "fracao_forca_saida_top3": (sum(sorted(r["forca_saida"], reverse=True)[:3])
                                        / max(sum(r["forca_saida"]), 1e-12)),
            "top10_volume": [modelo.usuarios[i] for i in top_k(volume)],
        }
    # sobreposição do top-10 de PageRank entre as redes específicas
    tops = {k: set(saida["redes"][k]["top10_pagerank_reverso"])
            for k in ("discussoes", "gerenciamento", "revisao")}
    saida["jaccard_top10_pagerank_reverso"] = {
        f"{a}-{b}": len(tops[a] & tops[b]) / len(tops[a] | tops[b])
        for a, b in (("discussoes", "gerenciamento"), ("discussoes", "revisao"),
                     ("gerenciamento", "revisao"))
    }
    return saida


def salvar(modelo: Modelo, res: dict, resumo_dict: dict,
           pasta: str = PASTA_RESULTADOS, pasta_exports: str = PASTA_EXPORTS) -> list[str]:
    """Grava CSVs de ranking, resumo JSON e os quatro GEXF. Devolve os arquivos."""
    os.makedirs(pasta, exist_ok=True)
    os.makedirs(pasta_exports, exist_ok=True)
    arquivos = []

    with open(os.path.join(pasta, "resumo.json"), "w", encoding="utf-8") as f:
        json.dump(resumo_dict, f, ensure_ascii=False, indent=2)
    arquivos.append(os.path.join(pasta, "resumo.json"))

    for nome, r in res.items():
        g = modelo.grafos[nome]
        pos = {k: _posicoes(r[k]) for k in ("pagerank", "pagerank_reverso", "betweenness")}
        caminho = os.path.join(pasta, f"ranking_{nome}.csv")
        with open(caminho, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["login", "itens_abertos", "grau_entrada", "grau_saida",
                        "forca_entrada", "forca_saida", "pagerank", "pos_pagerank",
                        "pagerank_reverso", "pos_pagerank_reverso", "betweenness",
                        "pos_betweenness", "pagerank_sem_peso", "betweenness_sem_peso"])
            for v in top_k(r["pagerank_reverso"], g.getVertexCount()):
                if g.getVertexInDegree(v) + g.getVertexOutDegree(v) == 0:
                    continue
                w.writerow([modelo.usuarios[v], int(g.getVertexWeight(v)),
                            g.getVertexInDegree(v), g.getVertexOutDegree(v),
                            r["forca_entrada"][v], r["forca_saida"][v],
                            f"{r['pagerank'][v]:.6f}", pos["pagerank"][v],
                            f"{r['pagerank_reverso'][v]:.6f}", pos["pagerank_reverso"][v],
                            f"{r['betweenness'][v]:.6f}", pos["betweenness"][v],
                            f"{r['pagerank_sem_peso'][v]:.6f}",
                            f"{r['betweenness_sem_peso'][v]:.6f}"])
        arquivos.append(caminho)

        gexf = os.path.join(pasta_exports, f"{nome}.gexf")
        g.exportToGEPHI(gexf, {
            "pagerank": r["pagerank"],
            "pagerank_reverso": r["pagerank_reverso"],
            "betweenness": r["betweenness"],
        })
        arquivos.append(gexf)
    return arquivos


def executar_tudo(dataset: dict):
    modelo = construir_modelo(dataset)
    modelo_sem_peso = construir_modelo(dataset, ponderado=False)
    res = calcular(modelo, modelo_sem_peso)
    rs = resumo(modelo, res)
    return modelo, res, rs


__all__ = ["executar_tudo", "calcular", "resumo", "salvar", "metricas_rede", "NOMES_REDES"]
