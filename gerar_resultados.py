"""Gera TODOS os resultados da Etapa 2 de uma vez:
- resultados/resumo.json e resultados/ranking_<rede>.csv
- exports/<rede>.gexf (com PageRank e intermediação como atributos dos nós)
- relatorio/figuras/*.pdf (figuras do relatório)

Uso:  python gerar_resultados.py
Requer: matplotlib e numpy (APENAS para desenhar as figuras; os grafos e os
algoritmos usam somente a biblioteca própria).
"""

from __future__ import annotations

import math
import os
import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from analise.algoritmos import componentes_fracas, top_k  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter  # noqa: E402
from analise.construcao import NOMES_REDES, carregar_dataset  # noqa: E402
from analise.resultados import executar_tudo, salvar  # noqa: E402

PASTA_FIG = os.path.join("relatorio", "figuras")
AZUL, LARANJA, CINZA, TINTA, TINTA2 = "#257de0", "#f47230", "#b5b5b5", "#191919", "#666666"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 9, "axes.titlesize": 10,
    "axes.edgecolor": TINTA2, "axes.labelcolor": TINTA, "xtick.color": TINTA2,
    "ytick.color": TINTA2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
    "savefig.bbox": "tight", "savefig.dpi": 200,
})


# ----------------------------------------------------------------------
# Layout de força (Fruchterman e Reingold, 1991) – só para DESENHAR
# ----------------------------------------------------------------------
def layout_forcas(n, arestas, iteracoes=400, semente=7):
    rng = np.random.default_rng(semente)
    pos = rng.uniform(-1, 1, (n, 2))
    if n == 1:
        return pos
    k = 1.6 * math.sqrt(4.0 / n)
    temp = 0.3
    a = np.array([(u, v) for u, v, _ in arestas], dtype=int).reshape(-1, 2)
    for _ in range(iteracoes):
        delta = pos[:, None, :] - pos[None, :, :]
        dist = np.linalg.norm(delta, axis=2) + 1e-9
        rep = (k * k / dist ** 2)[:, :, None] * delta
        desloc = rep.sum(axis=1)
        if len(a):
            d = pos[a[:, 0]] - pos[a[:, 1]]
            dl = np.linalg.norm(d, axis=1)[:, None] + 1e-9
            atr = d * dl / k
            np.add.at(desloc, a[:, 0], -atr)
            np.add.at(desloc, a[:, 1], atr)
        desloc -= 0.01 * pos  # gravidade leve: mantém o desenho centrado
        tam = np.linalg.norm(desloc, axis=1)[:, None] + 1e-9
        pos += desloc / tam * np.minimum(tam, temp)
        temp *= 0.99
    return pos


def fig_redes(modelo, res):
    fig, eixos = plt.subplots(2, 2, figsize=(7.2, 7.0))
    nucleo = set(top_k(res["consolidado"]["pagerank_reverso"], 10))
    for ax, nome in zip(eixos.flat, NOMES_REDES):
        g = modelo.grafos[nome]
        n_ativos = sum(1 for v in range(g.getVertexCount())
                       if g.getVertexInDegree(v) + g.getVertexOutDegree(v) > 0)
        ativos = sorted(componentes_fracas(g)[0])  # maior componente
        idx = {v: i for i, v in enumerate(ativos)}
        arestas = [(idx[u], idx[v], w) for u, v, w in g.getEdges() if u in idx]
        pos = layout_forcas(len(ativos), arestas)
        wmax = max(w for *_, w in arestas)
        for u, v, w in arestas:
            ax.plot(*zip(pos[u], pos[v]), color="#cfcfcf",
                    lw=0.3 + 1.4 * math.sqrt(w / wmax), zorder=1)
        pr = np.array([res[nome]["pagerank_reverso"][v] for v in ativos])
        tam = 6 + 260 * pr / pr.max()
        cores = [AZUL if v in nucleo else CINZA for v in ativos]
        ax.scatter(pos[:, 0], pos[:, 1], s=tam, c=cores, edgecolors="white",
                   linewidths=0.5, zorder=2)
        centro = pos.mean(axis=0)
        for v in top_k(res[nome]["pagerank_reverso"], 3):
            if v in idx:
                x, y = pos[idx[v]]
                dx, dy = x - centro[0], y - centro[1]
                nrm = math.hypot(dx, dy) + 1e-9
                ax.annotate(modelo.usuarios[v], (x, y), fontsize=7, color=TINTA,
                            xytext=(28 * dx / nrm, 28 * dy / nrm), textcoords="offset points",
                            ha="center", va="center", zorder=3,
                            arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.5),
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        ax.set_title(f"{NOMES_REDES[nome]}\n{n_ativos} vértices ativos, {g.getEdgeCount()} arestas"
                     f"\n(desenho: maior componente, {len(ativos)} vértices)", fontsize=8.5)
        ax.set_axis_off()
    fig.text(0.5, 0.01, "Azul: 10 maiores PageRank reverso no consolidado (núcleo). "
             "Tamanho: PageRank reverso na própria rede. Espessura: peso da aresta.",
             ha="center", fontsize=7.5, color=TINTA2)
    fig.savefig(os.path.join(PASTA_FIG, "redes.pdf"))
    plt.close(fig)


def _rotular(ax, xs, ys, nomes, indices, empilhar=False, lado=False):
    """Rótulos seletivos. empilhar=True: pontos muito próximos (canto
    superior direito) recebem rótulos em coluna à esquerda, com linha guia."""
    indices = list(indices)
    for k, i in enumerate(indices):
        if empilhar:
            ax.annotate(nomes[i], (xs[i], ys[i]), fontsize=6.5, color=TINTA,
                        xytext=(-55, -8 - 11 * k), textcoords="offset points",
                        ha="right", va="center",
                        arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.4))
        elif lado:
            ax.annotate(nomes[i], (xs[i], ys[i]), fontsize=6.5, color=TINTA,
                        xytext=(5, -9), textcoords="offset points")
        else:
            ax.annotate(nomes[i], (xs[i], ys[i]), fontsize=6.5, color=TINTA,
                        xytext=(3, 2), textcoords="offset points")


def _fmt(v, _pos=None):
    if v >= 1:
        return f"{v:g}"
    if v < 1e-3:
        mant, exp = f"{v:.0e}".split("e")
        mant = "" if mant == "1" else rf"{mant}\times"
        return rf"${mant}10^{{{int(exp)}}}$"
    return f"{v:g}".replace(".", ",")


def _eixos_log(ax, subs=(1.0, 2.0, 5.0)):
    ax.set_xscale("log"); ax.set_yscale("log")
    for eixo in (ax.xaxis, ax.yaxis):
        eixo.set_major_locator(LogLocator(base=10, subs=subs))
        eixo.set_major_formatter(FuncFormatter(_fmt))
        eixo.set_minor_formatter(NullFormatter())


def fig_volume_estrutura(modelo, res):
    r = res["consolidado"]
    g = modelo.grafos["consolidado"]
    ativos = [v for v in range(g.getVertexCount())
              if g.getVertexInDegree(v) + g.getVertexOutDegree(v) > 0]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.7))

    x = np.array(r["forca_entrada"]); y = np.array(r["pagerank"])
    sel = [v for v in ativos if x[v] > 0]
    a1.scatter(x[sel], y[sel], s=10, color=AZUL, edgecolors="white", linewidths=0.4)
    _eixos_log(a1)
    a1.set_xlabel("Força de entrada (atenção recebida)")
    a1.set_ylabel("PageRank")
    a1.set_title("(a) PageRank × força de entrada")
    _rotular(a1, x, y, modelo.usuarios, top_k(r["pagerank"], 3), empilhar=True)
    _rotular(a1, x, y, modelo.usuarios, top_k(r["pagerank"], 5)[3:], lado=True)

    vol = np.array(r["volume"]); b = np.array(r["betweenness"])
    pos = [v for v in ativos if b[v] > 0]
    zero = [v for v in ativos if b[v] == 0]
    a2.scatter(vol[pos], b[pos], s=14, color=LARANJA, edgecolors="white",
               linewidths=0.4, label=f"{len(pos)} usuários com intermediação > 0")
    a2.scatter([], [], s=0, label=f"({len(zero)} com intermediação = 0 não aparecem)")
    _eixos_log(a2, subs=(1.0,))
    a2.set_xlabel("Volume (força de entrada + saída)")
    a2.set_ylabel("Intermediação (normalizada)")
    a2.set_title("(b) Intermediação × volume")
    a2.legend(fontsize=7, frameon=False, loc="lower right", handletextpad=0.3)
    _rotular(a2, vol, b, modelo.usuarios, top_k(r["betweenness"], 3), empilhar=True)
    destaques = [modelo.usuarios.index(x) for x in ("ianthomas23", "ayshih")
                 if x in modelo.usuarios]
    _rotular(a2, vol, b, modelo.usuarios, destaques, lado=True)
    fig.tight_layout()
    fig.savefig(os.path.join(PASTA_FIG, "volume_estrutura.pdf"))
    plt.close(fig)


def fig_peso(modelo, res):
    r = res["consolidado"]
    g = modelo.grafos["consolidado"]
    ativos = [v for v in range(g.getVertexCount())
              if g.getVertexInDegree(v) + g.getVertexOutDegree(v) > 0]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.7))
    for ax, chave, titulo, subs in ((a1, "pagerank", "(a) PageRank", (1.0, 2.0, 5.0)),
                                    (a2, "betweenness", "(b) Intermediação", (1.0,))):
        x = np.array(r[f"{chave}_sem_peso"]); y = np.array(r[chave])
        sel = [v for v in ativos if x[v] > 0 and y[v] > 0]
        ax.scatter(x[sel], y[sel], s=10, color=AZUL, edgecolors="white", linewidths=0.4)
        lo, hi = min(x[sel].min(), y[sel].min()), max(x[sel].max(), y[sel].max())
        ax.plot([lo, hi], [lo, hi], color=TINTA2, lw=0.8, ls="--")
        _eixos_log(ax, subs)
        ax.set_xlabel("Sem peso"); ax.set_ylabel("Com peso")
        ax.set_title(titulo)
        _rotular(ax, x, y, modelo.usuarios, top_k(r[chave], 3), empilhar=True)
    fig.text(0.5, -0.02, "Linha tracejada: valores iguais nas duas versões.",
             ha="center", fontsize=7.5, color=TINTA2)
    fig.tight_layout()
    fig.savefig(os.path.join(PASTA_FIG, "efeito_peso.pdf"))
    plt.close(fig)


def main():
    random.seed(0)
    os.makedirs(PASTA_FIG, exist_ok=True)
    print("Carregando dados e construindo os grafos...")
    modelo, res, rs = executar_tudo(carregar_dataset(os.path.join("data", "dataset.json")))
    for arq in salvar(modelo, res, rs):
        print("  salvo:", arq)
    print("Desenhando figuras...")
    fig_redes(modelo, res)
    fig_volume_estrutura(modelo, res)
    fig_peso(modelo, res)
    print(f"  figuras em {PASTA_FIG}")


if __name__ == "__main__":
    main()
