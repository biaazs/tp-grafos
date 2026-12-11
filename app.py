"""Aplicação de demonstração da Etapa 2 (terminal).

Permite: carregar os dados coletados, construir os grafos, ver número de
vértices e arestas, executar os dois métodos (PageRank e intermediação),
consultar resultados por usuário e exportar os grafos para o Gephi.

Uso:  python app.py
"""

from __future__ import annotations

import os

from analise.algoritmos import top_k
from analise.construcao import NOMES_REDES, carregar_dataset
from analise.resultados import executar_tudo, salvar

CAMINHO_DADOS = os.path.join("data", "dataset.json")

MENU = """
================ Rede de colaboração no GitHub ================
 1. Carregar dados e construir os grafos
 2. Mostrar número de vértices e arestas de cada grafo
 3. Ranking por PageRank (quem recebe atenção de usuários importantes)
 4. Ranking por PageRank reverso (quem age sobre trabalho importante)
 5. Ranking por intermediação (quem conecta outros usuários)
 6. Comparar resultados com e sem ponderação
 7. Consultar um usuário
 8. Exportar grafos (Gephi) e tabelas de resultados
 0. Sair
================================================================"""


def escolher_rede() -> str:
    chaves = list(NOMES_REDES)
    for k, chave in enumerate(chaves, 1):
        print(f"  {k}. {NOMES_REDES[chave]}")
    op = input("Rede [4 = consolidado]: ").strip() or "4"
    try:
        return chaves[int(op) - 1]
    except (ValueError, IndexError):
        print("Opção inválida; usando o consolidado.")
        return "consolidado"


def mostrar_ranking(modelo, res, chave: str, titulo: str) -> None:
    rede = escolher_rede()
    valores = res[rede][chave]
    k = input("Quantos usuários mostrar? [10]: ").strip()
    k = int(k) if k.isdigit() else 10
    print(f"\n{titulo} – {NOMES_REDES[rede]}")
    print(f"{'#':>3}  {'usuário':22s} {'valor':>10s}  {'ações':>7s} {'recebido':>8s}")
    for pos, v in enumerate(top_k(valores, k), 1):
        if valores[v] == 0:
            print("    (demais usuários têm valor 0)")
            break
        print(f"{pos:>3}  {modelo.usuarios[v]:22s} {valores[v]:10.5f}  "
              f"{res[rede]['forca_saida'][v]:7.0f} {res[rede]['forca_entrada'][v]:8.0f}")


def main() -> None:
    modelo = res = rs = None
    while True:
        print(MENU)
        op = input("Escolha uma opção: ").strip()
        if op == "0":
            break
        if op != "1" and modelo is None:
            print("Primeiro carregue os dados (opção 1).")
            continue
        if op == "1":
            caminho = input(f"Arquivo de dados [{CAMINHO_DADOS}]: ").strip() or CAMINHO_DADOS
            if not os.path.exists(caminho):
                print("Arquivo não encontrado. Rode antes: python coletar.py")
                continue
            print("Construindo grafos e executando os algoritmos...")
            modelo, res, rs = executar_tudo(carregar_dataset(caminho))
            print(f"OK: {len(modelo.usuarios)} usuários, {len(modelo.interacoes)} interações "
                  f"válidas. Descartadas: {modelo.descartes}")
        elif op == "2":
            for nome, g in modelo.grafos.items():
                m = rs["redes"][nome]
                print(f"{NOMES_REDES[nome]:34s} vértices: {g.getVertexCount():4d} "
                      f"(ativos: {m['vertices_ativos']:3d})  arestas: {g.getEdgeCount():4d}  "
                      f"peso total: {m['peso_total']:7.0f}  componentes: {m['componentes']}")
        elif op == "3":
            mostrar_ranking(modelo, res, "pagerank", "PageRank")
        elif op == "4":
            mostrar_ranking(modelo, res, "pagerank_reverso", "PageRank reverso")
        elif op == "5":
            mostrar_ranking(modelo, res, "betweenness", "Intermediação")
        elif op == "6":
            for nome in NOMES_REDES:
                r = rs["redes"][nome]
                print(f"{NOMES_REDES[nome]:34s} Spearman com×sem peso: PageRank "
                      f"{r['spearman_pagerank_com_x_sem_peso']:.3f}, intermediação "
                      f"{r['spearman_betweenness_com_x_sem_peso']:.3f} | top-10 em comum: "
                      f"{r['top10_pagerank_comum_com_sem_peso']}/10 e "
                      f"{r['top10_betweenness_comum_com_sem_peso']}/10")
        elif op == "7":
            login = input("Login do usuário: ").strip()
            achados = [u for u in modelo.usuarios if u.lower() == login.lower()]
            if not achados:
                print("Usuário não encontrado (ou é bot/conta automatizada).")
                continue
            v = modelo.indice[achados[0]]
            print(f"\n{achados[0]} (índice {v}) – issues/PRs abertos: "
                  f"{modelo.grafos['consolidado'].getVertexWeight(v):.0f}")
            for nome in NOMES_REDES:
                r = res[nome]
                pos = lambda k: top_k(r[k], len(r[k])).index(v) + 1
                print(f"  {NOMES_REDES[nome]:34s} PageRank {r['pagerank'][v]:.5f} (#{pos('pagerank')})"
                      f" | reverso {r['pagerank_reverso'][v]:.5f} (#{pos('pagerank_reverso')})"
                      f" | intermediação {r['betweenness'][v]:.5f}")
        elif op == "8":
            for arq in salvar(modelo, res, rs):
                print("  salvo:", arq)
        else:
            print("Opção inválida.")


if __name__ == "__main__":
    main()
