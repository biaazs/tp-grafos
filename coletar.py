"""Coleta de dados do GitHub (Etapa 2).

Uso (na pasta do projeto, com o token salvo em token.txt):
    py coletar.py
ou, para outro repositório/período:
    py coletar.py --repo dono/nome --inicio 2026-06-01 --fim 2026-11-30

Resultado:
    data/dataset.json  -> dados já organizados (usados para montar os grafos)
    data/raw/          -> respostas brutas da API (cache; permite retomar)

ESCOPO (decisão documentada): são analisadas as issues e PRs CRIADAS no
período, e todas as interações (comentários, revisões, fechamento, merge)
feitas nesses itens até a data final.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone

from coleta.github_client import GitHubClient, ler_token
from coleta.parser import (
    aplicar_detalhe_issue,
    aplicar_detalhe_pr,
    deduplicar,
    no_periodo,
    parse_comentario,
    parse_item,
    parse_review,
)

REPO_PADRAO = "matplotlib/matplotlib"
INICIO_PADRAO = "2026-06-01"
FIM_PADRAO = "2026-11-30"
SAIDA = os.path.join("data", "dataset.json")


def progresso(i: int, total: int, texto: str) -> None:
    if i == 1 or i == total or i % 25 == 0:
        print(f"  {texto}: {i}/{total}")


def coletar(cliente: GitHubClient, repo: str, inicio: str, fim: str) -> dict:
    ini_iso = f"{inicio}T00:00:00Z"
    fim_iso = f"{fim}T23:59:59Z"
    base = f"/repos/{repo}"
    t0 = time.time()

    # 1. Issues e PRs (a rota /issues devolve os dois)
    print("[1/5] Listando issues e pull requests...")
    brutos = cliente.get_paginado(
        f"{base}/issues?state=all&since={ini_iso}&per_page=100&sort=created&direction=asc"
    )
    itens = {}
    for raw in brutos:
        if no_periodo(raw.get("created_at"), ini_iso, fim_iso):
            item = parse_item(raw)
            itens[item["number"]] = item
    issues = [i for i in itens.values() if not i["is_pr"]]
    prs = [i for i in itens.values() if i["is_pr"]]
    print(f"  {len(issues)} issues e {len(prs)} PRs criados no período")

    # 2. Quem fechou cada issue fechada
    fechadas = [i for i in issues if i["state"] == "closed"]
    print(f"[2/5] Buscando quem fechou {len(fechadas)} issues...")
    for k, item in enumerate(fechadas, 1):
        aplicar_detalhe_issue(item, cliente.get(f"{base}/issues/{item['number']}"))
        progresso(k, len(fechadas), "issues")

    # 3. Revisões de todos os PRs + merge dos PRs fechados
    print(f"[3/5] Buscando revisões e merges de {len(prs)} PRs...")
    reviews = []
    for k, pr in enumerate(prs, 1):
        for raw in cliente.get_paginado(f"{base}/pulls/{pr['number']}/reviews?per_page=100"):
            r = parse_review(raw, pr["number"])
            if r and r["submitted_at"] <= fim_iso:
                reviews.append(r)
        if pr["state"] == "closed":
            aplicar_detalhe_pr(pr, cliente.get(f"{base}/pulls/{pr['number']}"))
            if pr["merged_at"] and pr["merged_at"] > fim_iso:
                pr["merged"], pr["merged_by"] = False, None  # merge fora do período
        progresso(k, len(prs), "PRs")

    # 4. Comentários de conversa em issues e PRs (rota do repositório inteiro)
    print("[4/5] Buscando comentários em issues e PRs...")
    comentarios = []
    for raw in cliente.get_paginado(f"{base}/issues/comments?since={ini_iso}&per_page=100"):
        c = parse_comentario(raw, "issue_comment")
        if c and c["item_number"] in itens and no_periodo(c["created_at"], ini_iso, fim_iso):
            comentarios.append(c)

    # 5. Comentários de revisão em linhas de código dos PRs
    print("[5/5] Buscando comentários de revisão de código...")
    for raw in cliente.get_paginado(f"{base}/pulls/comments?since={ini_iso}&per_page=100"):
        c = parse_comentario(raw, "review_comment")
        if c and c["item_number"] in itens and no_periodo(c["created_at"], ini_iso, fim_iso):
            comentarios.append(c)

    dataset = {
        "repo": repo,
        "inicio": inicio,
        "fim": fim,
        "coletado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": sorted(itens.values(), key=lambda x: x["number"]),
        "comments": deduplicar(comentarios),
        "reviews": deduplicar(reviews),
    }
    minutos = (time.time() - t0) / 60
    print(f"\nPronto em {minutos:.1f} min ({cliente.requisicoes_feitas} requisições novas).")
    return dataset


def main() -> None:
    ap = argparse.ArgumentParser(description="Coleta interações de um repositório do GitHub")
    ap.add_argument("--repo", default=REPO_PADRAO)
    ap.add_argument("--inicio", default=INICIO_PADRAO, help="AAAA-MM-DD")
    ap.add_argument("--fim", default=FIM_PADRAO, help="AAAA-MM-DD")
    args = ap.parse_args()

    print(f"Repositório: {args.repo} | Período: {args.inicio} a {args.fim}\n")
    cliente = GitHubClient(ler_token())
    dataset = coletar(cliente, args.repo, args.inicio, args.fim)

    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=1)

    usuarios = {i["author"] for i in dataset["items"]}
    usuarios |= {c["author"] for c in dataset["comments"]}
    usuarios |= {r["author"] for r in dataset["reviews"]}
    print(f"Itens: {len(dataset['items'])} | Comentários: {len(dataset['comments'])} | "
          f"Revisões: {len(dataset['reviews'])} | Usuários distintos: {len(usuarios)}")
    print(f"Dados salvos em {SAIDA}")


if __name__ == "__main__":
    main()
