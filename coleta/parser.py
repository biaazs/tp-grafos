"""Transforma as respostas brutas da API do GitHub em registros simples.

São funções "puras" (não acessam a internet), por isso dá para testá-las
com dados de exemplo em tests/test_coleta.py.

Tratamento de casos especiais (documentado):
- Conta excluída: a API devolve user = null -> login "ghost" (é o nome que
  o próprio GitHub usa para contas apagadas).
- Bots: marcados com is_bot = True quando type == "Bot" ou o login termina
  em "[bot]". Eles são guardados aqui e removidos na montagem dos grafos.
"""

from __future__ import annotations

GHOST = "ghost"


def parse_usuario(user: dict | None) -> tuple[str, bool]:
    """Devolve (login, is_bot)."""
    if not user or not user.get("login"):
        return GHOST, False
    login = user["login"]
    is_bot = user.get("type") == "Bot" or login.lower().endswith("[bot]")
    return login, is_bot


def no_periodo(data_iso: str | None, inicio: str, fim: str) -> bool:
    """Compara datas ISO 8601 em UTC (ex.: 2026-06-01T00:00:00Z) como texto.
    Funciona porque o formato do GitHub é sempre o mesmo e ordenável."""
    return bool(data_iso) and inicio <= data_iso <= fim


def numero_do_item(issue_url: str | None) -> int | None:
    """'https://api.github.com/repos/o/r/issues/123' -> 123
    (também funciona para .../pulls/123)."""
    if not issue_url:
        return None
    try:
        return int(issue_url.rstrip("/").rsplit("/", 1)[1])
    except (ValueError, IndexError):
        return None


def parse_item(raw: dict) -> dict:
    """Item da listagem /issues (pode ser issue ou pull request)."""
    autor, autor_bot = parse_usuario(raw.get("user"))
    return {
        "number": raw["number"],
        "is_pr": raw.get("pull_request") is not None,
        "title": raw.get("title", ""),
        "author": autor,
        "author_is_bot": autor_bot,
        "created_at": raw.get("created_at"),
        "state": raw.get("state"),
        "closed_at": raw.get("closed_at"),
        "closed_by": None,          # preenchido depois (issues fechadas)
        "closed_by_is_bot": False,
        "merged": False,            # preenchido depois (PRs fechados)
        "merged_by": None,
        "merged_by_is_bot": False,
        "merged_at": None,
    }


def aplicar_detalhe_issue(item: dict, detalhe: dict | None) -> None:
    """Completa quem fechou a issue (campo closed_by do GET /issues/{n})."""
    if detalhe and detalhe.get("closed_by") is not None:
        item["closed_by"], item["closed_by_is_bot"] = parse_usuario(detalhe["closed_by"])
    elif detalhe and item["state"] == "closed":
        item["closed_by"] = GHOST  # fechada, mas a conta não existe mais


def aplicar_detalhe_pr(item: dict, detalhe: dict | None) -> None:
    """Completa merge do PR (campos merged, merged_by, merged_at do GET /pulls/{n})."""
    if not detalhe:
        return
    item["merged"] = bool(detalhe.get("merged"))
    item["merged_at"] = detalhe.get("merged_at")
    if item["merged"]:
        item["merged_by"], item["merged_by_is_bot"] = parse_usuario(detalhe.get("merged_by"))


def parse_comentario(raw: dict, tipo: str) -> dict | None:
    """Comentário de conversa (issue/PR) ou comentário de revisão em linha de código.
    tipo = 'issue_comment' ou 'review_comment'."""
    if tipo == "issue_comment":
        numero = numero_do_item(raw.get("issue_url"))
    else:
        numero = numero_do_item(raw.get("pull_request_url"))
    if numero is None:
        return None
    autor, bot = parse_usuario(raw.get("user"))
    return {
        "id": raw["id"],
        "kind": tipo,
        "item_number": numero,
        "author": autor,
        "author_is_bot": bot,
        "created_at": raw.get("created_at"),
    }


def parse_review(raw: dict, numero_pr: int) -> dict | None:
    """Revisão de PR. Estados: APPROVED, CHANGES_REQUESTED, COMMENTED, DISMISSED.
    PENDING (rascunho não enviado) é descartado."""
    estado = raw.get("state")
    if estado == "PENDING" or not raw.get("submitted_at"):
        return None
    autor, bot = parse_usuario(raw.get("user"))
    return {
        "id": raw["id"],
        "pr_number": numero_pr,
        "author": autor,
        "author_is_bot": bot,
        "state": estado,
        "submitted_at": raw.get("submitted_at"),
    }


def deduplicar(registros: list[dict]) -> list[dict]:
    """Remove registros repetidos pelo id (evita contagem dupla se uma
    página da API repetir itens)."""
    vistos, saida = set(), []
    for r in registros:
        chave = (r.get("kind"), r["id"]) if "kind" in r else r["id"]
        if chave not in vistos:
            vistos.add(chave)
            saida.append(r)
    return saida
